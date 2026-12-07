import asyncio
import shutil
import subprocess
from uuid import uuid4

import httpx
import pytest
from kombu.exceptions import OperationalError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import ingestion, jobs, storage
from app.main import app
from app.storage import Analysis


@pytest.mark.parametrize("url", [
    "http://github.com/acme/repo", "https://github.com.example.org/acme/repo",
    "https://user@github.com/acme/repo", "https://github.com/acme/repo?token=x",
    "https://github.com/acme/..", "https://github.com/acme/%2f",
    "https://github.com/acme/repo/tree/main", "file:///tmp/repo",
    "https://github.com:443/acme/repo", "https://github.com/acme/repo#main",
])
def test_invalid_urls(url):
    with pytest.raises(ValueError):
        ingestion.normalize_url(url)


def test_canonical_url():
    assert ingestion.normalize_url("https://github.com/Acme/Tools.git/") == "https://github.com/acme/tools"


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    work = tmp_path / "fixture"
    work.mkdir()

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=work)

    git("init", "-q")
    for name, content in {
        "src/app.ts": b"export const version = 1\n",
        "package.json": b'{"dependencies":{"express":"5"}}',
        ".env.local": b"EXAMPLE=fixture", "vendor/tool.py": b"pass",
        "asset.bin": b"\x00\x01", "bundle.min.js": b"x",
        "requirements.txt": b"FastAPI==0.1\n",
    }.items():
        target = work / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    git("add", ".")
    # Insert a symlink entry directly in the index, including on Windows.
    blob = git("hash-object", "-w", "src/app.ts").decode().strip()
    git("update-index", "--add", "--cacheinfo", "120000," + blob + ",link")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
    sha = git("rev-parse", "HEAD").decode().strip()
    bare = tmp_path / "bare"
    git("clone", "-q", "--bare", str(work), str(bare))
    roots = []
    real_git = ingestion.git

    def fixture_git(args, cwd, deadline):
        if args[0] == "clone":
            roots.append(cwd)
            shutil.copytree(bare, cwd / "snapshot")
            return b""
        return real_git(args, cwd, deadline)

    monkeypatch.setattr(ingestion, "git", fixture_git)
    return sha, roots


@pytest.fixture
def db(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + (tmp_path / "state.db").as_posix())
    storage.Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(storage, "Session", factory)
    monkeypatch.setenv("BROKER_URL", "memory://")
    yield factory
    engine.dispose()


def request(method, path, **kwargs):
    async def send():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://test") as client:
            return await client.request(method, "/api/v1/repositories" + path, **kwargs)
    return asyncio.run(send())


def submit():
    return request("POST", "/analyze", json={"url": "https://github.com/Acme/Tools.git"})


def test_full_lifecycle(db, snapshot, monkeypatch):
    sha, roots = snapshot
    queued = []
    monkeypatch.setattr(jobs.run_analysis, "apply_async", lambda args, retry: queued.extend(args))
    response = submit()
    job = response.json()
    assert response.status_code == 202 and job["state"] == "queued"
    path = "/" + job["id"]
    assert queued == [job["id"]]
    assert request("GET", path + "/files").status_code == 409
    assert request("GET", path + "/findings").status_code == 409
    progress = []
    real_scan = ingestion.scan

    def observed_scan(repo, deadline, report):
        def observe(percent):
            report(percent)
            state = request("GET", path + "/status").json()
            assert state["state"] == "running"
            progress.append(state["progress"])
        return real_scan(repo, deadline, observe)

    monkeypatch.setattr(ingestion, "scan", observed_scan)
    jobs.run_analysis.run(job["id"])
    jobs.run_analysis.run(job["id"])  # Redelivery of a completed job is harmless.
    assert progress == sorted(progress) and len(progress) > 1
    result = request("GET", path).json()
    assert result["progress"] == 100 and result["state"] == "completed"
    assert result["url"] == "https://github.com/acme/tools"
    summary = result["summary"]
    assert summary["commit_sha"] == sha
    assert summary["skipped_count"] == 5 and summary["file_count"] == 3
    assert summary["languages"] == {"TypeScript": 1}
    assert summary["directories"] == ["src"]
    assert summary["frameworks"] == ["express", "fastapi"]
    assert summary["lines"] == 3
    assert summary["static_analysis"]["counts"] == {"export": 1}
    report = request("GET", path + "/findings?kind=export&path=src/app.ts&limit=1").json()
    assert report == {"commit_sha": sha, "total": 1, "items": [
        {"path": "src/app.ts", "kind": "export", "name": "version", "start_line": 1, "end_line": 1}
    ]}
    assert request("GET", path + "/findings?offset=1").json()["items"] == []
    assert request("GET", path + "/findings?kind=route").json()["total"] == 0
    assert request("GET", path + "/files?offset=2&limit=1").json()["items"][0]["path"] == "src/app.ts"
    assert request("GET", "").json()[0]["id"] == job["id"]
    assert '"state": "completed"' in request("GET", path + "/events").text
    assert len(roots) == 1 and not roots[0].exists()


@pytest.mark.parametrize("limit", ["MAX_FILES", "MAX_BYTES"])
def test_limit_failure_cleans_snapshot(db, snapshot, monkeypatch, limit):
    monkeypatch.setattr(ingestion, limit, 1)
    monkeypatch.setattr(jobs.run_analysis, "apply_async", lambda args, retry: None)
    job_id = submit().json()["id"]
    jobs.run_analysis.run(job_id)
    detail = request("GET", "/" + job_id).json()
    assert detail["state"] == "failed" and "limit" in detail["error"]
    assert detail["summary"] is None
    assert not snapshot[1][0].exists()


def test_queue_failure(db, monkeypatch):
    def offline(**kwargs):
        raise OperationalError()
    monkeypatch.setattr(jobs.run_analysis, "apply_async", offline)
    assert submit().status_code == 503
    with db() as session:
        assert session.scalar(select(Analysis)).state == "failed"


def test_inventory_only_analysis_remains_readable(db):
    with db.begin() as session:
        row = Analysis(url="https://github.com/acme/tools", state="completed", progress=100,
                       summary={"file_count": 0, "commit_sha": "a" * 40}, files=[])
        session.add(row)
        session.flush()
        path = "/" + row.id
    assert request("GET", path).status_code == 200
    assert request("GET", path + "/files").json()["total"] == 0
    assert request("GET", path + "/findings").status_code == 409


def test_api_validation(db):
    assert request("POST", "/analyze", json={"url": "file:///foo"}).status_code == 422
    assert request("GET", "/" + str(uuid4()) + "/events").status_code == 404
    assert request("GET", "?limit=0").status_code == 422


def test_health_only_mode(db, monkeypatch):
    monkeypatch.delenv("BROKER_URL")
    assert submit().status_code == 503


def test_clone_failure_cleans_partial_snapshot(monkeypatch):
    roots = []

    def fail_clone(args, cwd, deadline):
        assert args[0] == "clone"
        assert "--bare" in args and "--no-recurse-submodules" in args
        assert args[-2] == "https://github.com/acme/tools"
        roots.append(cwd)
        (cwd / "snapshot").mkdir()
        raise ingestion.IngestionError("Repository processing timed out.")

    monkeypatch.setattr(ingestion, "git", fail_clone)
    with pytest.raises(ingestion.IngestionError, match="timed out"):
        ingestion.ingest("https://github.com/Acme/Tools", lambda percent: None)
    assert not roots[0].exists()


@pytest.mark.parametrize("path", [
    "../src.py", "/etc/config", "src\\app.py", ".aws/config",
    "keys/service.pem", "credentials.json", "app/.env.production",
])
def test_unsafe_and_sensitive_paths(path):
    assert not ingestion.eligible(path)
