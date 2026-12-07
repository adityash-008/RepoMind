"""Bounded ingestion of a default-branch snapshot, without a working tree."""
import json
import os
import re
import signal
import subprocess
import tempfile
import time
import tomllib
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Callable

from app.parsers.analysis import StaticAnalysis

MAX_FILES = 5000
MAX_BLOB = 512 * 1024
MAX_BYTES = 48 * 1024 * 1024
TIMEOUT = 90
GITHUB = re.compile(
    r"https://github\.com/([a-zA-Z0-9](?:[a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?)/"
    r"([a-zA-Z0-9_.-]{1,104})/?", re.ASCII
)
EXCLUDED = {
    "node_modules", "vendor", ".venv", "venv", "env", "dist", "build", "out",
    "target", "coverage", "__pycache__", ".next", ".git", ".aws", ".ssh",
    ".terraform", ".cache", ".pytest_cache", ".mypy_cache", "site-packages",
}
PRIVATE = {
    ".npmrc", ".pypirc", ".netrc", ".git-credentials", ".gitconfig",
    "id_rsa", "id_ed25519", "kubeconfig", "credentials", "credentials.json",
    "secrets.yml", "secrets.yaml", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
}
LANGUAGE = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
            ".mjs": "JavaScript", ".cjs": "JavaScript", ".ts": "TypeScript",
            ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
            ".go": "Go", ".rs": "Rust", ".java": "Java",
            ".c": "C", ".cpp": "C++", ".rb": "Ruby", ".css": "CSS", ".html": "HTML"}


class IngestionError(Exception):
    """A user-displayable ingestion failure."""


def normalize_url(value: str) -> str:
    match = GITHUB.fullmatch(value)
    if not match:
        raise ValueError("Enter an HTTPS GitHub owner/repository URL.")
    owner, name = match.groups()
    name = name.removesuffix(".git")
    if not name or name in {".", ".."} or name.lower().endswith(".git") or len(name) > 100:
        raise ValueError("Invalid GitHub repository name.")
    return f"https://github.com/{owner.lower()}/{name.lower()}"


def eligible(path: str) -> bool:
    parts = path.casefold().split("/")
    name = parts[-1]
    return (
        len(path) <= 1024 and len(parts) <= 40
        and not any(part in EXCLUDED | {"", ".", ".."} or part.startswith(".env")
                or part in PRIVATE for part in parts)
        and not any(ord(char) < 32 or char in "\\:" for char in path)
        and not name.endswith((".pem", ".key", ".p12", ".pfx", ".jks", ".keystore",
                               ".lock", ".map", ".min.js", ".min.css", ".pyc"))
        and not any(word in name for word in ("credential", "secret", "private_key"))
    )


def git(args: list[str], cwd: Path, deadline: float) -> bytes:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise IngestionError("Repository processing timed out.")
    env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT") if key in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="https",
               GIT_LFS_SKIP_SMUDGE="1", GIT_NO_REPLACE_OBJECTS="1")
    try:
        with tempfile.TemporaryFile() as output, subprocess.Popen(
            ["git", "-c", "http.followRedirects=false", "-c", "credential.helper=",
             "-c", "core.hooksPath=" + os.devnull, *args], cwd=cwd, env=env,
            stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL,
            start_new_session=os.name == "posix",
        ) as process:
            try:
                code = process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                raise
            if code:
                raise subprocess.CalledProcessError(code, args)
            if output.tell() > 4 * 1024 * 1024:
                raise IngestionError("Git listing exceeds the metadata limit.")
            output.seek(0)
            return output.read()
    except subprocess.TimeoutExpired:
        raise IngestionError("Repository processing timed out.") from None
    except (OSError, subprocess.CalledProcessError):
        raise IngestionError("Git could not read this public repository within the worker limits.") from None


def scan(repo: Path, deadline: float, progress: Callable[[int], None]) -> dict:
    commit = git(["rev-parse", "--verify", "HEAD^{commit}"], repo, deadline).decode().strip()
    tree = git(["ls-tree", "-rlz", "--full-tree", commit], repo, deadline)
    entries = tree.split(b"\0")[:-1]
    if len(entries) > MAX_FILES:
        raise IngestionError("Repository exceeds the tracked file limit.")
    files = []
    analysis = StaticAnalysis()
    languages: Counter[str] = Counter()
    frameworks: set[str] = set()
    directories: set[str] = set()
    processed_bytes = 0
    previous = -1
    for index, entry in enumerate(entries):
        percent = 20 + 75 * index // len(entries)
        if percent // 5 != previous:
            progress(percent)
            previous = percent // 5
        meta, raw_path = entry.split(b"\t", 1)
        mode, kind, oid, raw_size = meta.split()
        if mode not in {b"100644", b"100755"} or kind != b"blob":
            continue
        try:
            path = raw_path.decode("utf-8")
        except UnicodeDecodeError:
            continue
        size = int(raw_size)
        if not eligible(path) or size > MAX_BLOB:
            continue
        processed_bytes += size
        if processed_bytes > MAX_BYTES:
            raise IngestionError("Repository exceeds the scan byte limit.")
        content = git(["cat-file", "blob", oid.decode()], repo, deadline)
        if b"\0" in content or any(c < 9 or 13 < c < 32 for c in content):
            continue
        try:
            source = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            continue
        file = PurePosixPath(path)
        try:
            analysis.parse(path, content, deadline)
        except TimeoutError as exc:
            raise IngestionError("Repository processing timed out.") from exc
        language = LANGUAGE.get(file.suffix.lower())
        if language:
            languages[language] += 1
        directories.update(str(parent) for parent in file.parents if parent.parts)
        if file.name == "package.json":
            try:
                manifest = json.loads(source)
            except (ValueError, RecursionError):
                manifest = None
            if isinstance(manifest, dict):
                for field in ("dependencies", "devDependencies"):
                    deps = manifest.get(field)
                    if isinstance(deps, dict):
                        frameworks.update(set(deps) & {"react", "express", "next", "vue", "svelte"})
        if file.name == "requirements.txt":
            frameworks.update(re.findall(r"(?im)^\s*(fastapi|django|flask)\b", source.lower()))
        if file.name == "pyproject.toml":
            try:
                project = tomllib.loads(source).get("project", {})
                deps = project.get("dependencies", []) if isinstance(project, dict) else []
                if isinstance(deps, list):
                    for dep in deps:
                        if isinstance(dep, str) and (match := re.match(r"(?i)^(fastapi|django|flask)\b", dep)):
                            frameworks.add(match[1].lower())
            except (ValueError, RecursionError):
                pass
        files.append({"path": path, "bytes": size, "lines": len(source.splitlines()), "language": language})
    return {"commit_sha": commit, "files": files, "file_count": len(files),
            "static_analysis": analysis.finish({file["path"] for file in files}),
            "findings": analysis.items,
            "skipped_count": len(entries) - len(files), "directories": sorted(directories),
            "languages": dict(languages), "frameworks": sorted(frameworks),
            "lines": sum(file["lines"] for file in files)}


def ingest(url: str, progress: Callable[[int], None]) -> dict:
    url = normalize_url(url)
    started = time.monotonic()
    deadline = started + TIMEOUT
    with tempfile.TemporaryDirectory(prefix="repomind-") as tmp:
        root = Path(tmp)
        progress(5)
        git(["clone", "--bare", "--depth=1", "--single-branch", "--no-tags",
             "--no-recurse-submodules", "--template=", "--", url, "snapshot"], root, deadline)
        result = scan(root / "snapshot", deadline, progress)
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    return result
