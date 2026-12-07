import time
from pathlib import Path

import pytest

from app.parsers import analysis
from app.parsers.analysis import StaticAnalysis

FIXTURE = Path(__file__).parent / "fixtures" / "static"


def collect(sources):
    result = StaticAnalysis()
    for path, source in sources.items():
        result.parse(path, source, time.monotonic() + 10)
    return result, result.finish(set(sources))


def test_multilanguage_evidence():
    result, summary = collect({f.name: f.read_bytes() for f in sorted(FIXTURE.iterdir())})
    assert summary["parsed_files"] == 5
    assert summary["syntax_error_files"] == [] and not summary["truncated"]
    evidence = result.items
    symbols = {(f["path"], f["kind"], f["name"], f["start_line"], f["end_line"])
               for f in evidence if f["kind"] in {"function", "class", "method"}}
    assert symbols == {
        ("api.py", "class", "Reader", 7, 9), ("api.py", "method", "fetch", 8, 9),
        ("api.py", "function", "lookup", 12, 13), ("helpers.py", "function", "fetch_user", 1, 2),
        ("service.ts", "class", "Directory", 1, 5), ("service.ts", "method", "lookup", 2, 4),
        ("service.ts", "function", "lookup", 6, 6), ("view.tsx", "function", "View", 2, 4),
    }
    routes = [(f["path"], f["name"], f["handler"], f["start_line"])
              for f in evidence if f["kind"] == "route"]
    assert routes == [("api.py", "GET /users/{key}", "lookup", 11),
                      ("routes.js", "GET /users", "lookup", 6)]
    imports = [(f["path"], f["name"], f.get("target_path")) for f in evidence if f["kind"] == "import"]
    assert imports == [("api.py", "fastapi", None), ("api.py", ".helpers", "helpers.py"),
                       ("routes.js", "express", None), ("routes.js", "./service", "service.ts"),
                       ("view.tsx", "./service", "service.ts")]
    assert any(f["kind"] == "call" and f["name"] == "fetch_user" and f["scope"] == "Reader.fetch"
               and f["start_line"] == 9 for f in evidence)
    assert {f["name"] for f in evidence if f["kind"] == "export"} == {"lookup", "findUser", "Directory", "View"}
    assert [f["name"] for f in evidence if f["kind"] == "middleware"] == ["auth"]


def test_commonjs_and_unresolved_import():
    sources = {"nested/api.cjs": b"""const express = require('express');
const router = express.Router();
const data = require('../data');
router.post('/v1', save);
module.exports = router;
""", "data/index.js": b"require('./missing')"}
    result, _ = collect(sources)
    assert any(f.get("target_path") == "data/index.js" for f in result.items)
    assert any(f["name"] == "./missing" and "target_path" not in f for f in result.items)
    assert any(f["kind"] == "route" and f["name"] == "POST /v1" for f in result.items)
    assert any(f["kind"] == "export" and f["value"] == "router" for f in result.items)


def test_coverage_and_budget(monkeypatch):
    monkeypatch.setattr(analysis, "MAX_FINDINGS", 2)
    result, summary = collect({"bad.py": b"def broken(", "README.md": b"# demo",
                               "valid.py": b"first()\nsecond()\nthird()"})
    assert summary["syntax_error_files"] == ["bad.py"]
    assert summary["truncated"] and len(result.items) == 2
    assert summary["counts"] == {"call": 2}


def test_expired_deadline():
    with pytest.raises(TimeoutError):
        StaticAnalysis().parse("app.py", b"foo()", 0)


def test_python_monorepo_package_resolution():
    result, _ = collect({"backend/app/__init__.py": b"", "backend/app/storage.py": b"",
                         "backend/app/jobs.py": b"from app.storage import Analysis"})
    assert result.items[0]["target_path"] == "backend/app/storage.py"
