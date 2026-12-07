import posixpath
import time
from collections import Counter
from pathlib import PurePosixPath

import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Parser

from .common import walk
from .javascript import JavaScript
from .python import Python

PY = Language(tree_sitter_python.language())
JS = Language(tree_sitter_javascript.language())
TS = Language(tree_sitter_typescript.language_typescript())
TSX = Language(tree_sitter_typescript.language_tsx())
GRAMMARS = {".py": PY, ".js": JS, ".jsx": JS, ".mjs": JS, ".cjs": JS,
            ".ts": TS, ".tsx": TSX, ".mts": TS, ".cts": TS}
MAX_FINDINGS = 20_000


def resolve(item, paths):
    path = PurePosixPath(item["path"])
    name = item["name"]
    if path.suffix.lower() == ".py":
        dots = len(name) - len(name.lstrip("."))
        base = name[dots:].replace(".", "/")
        if dots:
            base = posixpath.normpath(posixpath.join(str(path.parent), "../" * (dots - 1), base))
        roots = [base]
        if not dots:
            package_root = path.parent
            while (package_root / "__init__.py").as_posix() in paths and package_root.parts:
                package_root = package_root.parent
            for parent in path.parents:
                if (parent / "pyproject.toml").as_posix() in paths:
                    roots.extend([(parent / base).as_posix(),
                                  (parent / "src" / base).as_posix()])
                    break
            if package_root != path.parent:
                roots.insert(0, (package_root / base).as_posix())
            roots.append("src/" + base)
        candidates = []
        for root in roots:
            member = item.get("member", "")
            if member.isidentifier():
                stem = posixpath.normpath(posixpath.join(root, member))
                candidates.extend([stem + ".py", stem + "/__init__.py"])
            candidates.extend([root + ".py", posixpath.normpath(root + "/__init__.py")])
    else:
        if not name.startswith(("./", "../")):
            return None
        base = posixpath.normpath(posixpath.join(str(path.parent), name))
        extensions = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
        candidates = [base]
        for stem in (base, base + "/index"):
            candidates.extend(stem + ext for ext in extensions)
        if base.endswith(".js"):
            candidates.extend([base[:-3] + ".ts", base[:-3] + ".tsx"])
    return next((candidate for candidate in candidates if candidate in paths), None)


class StaticAnalysis:
    def __init__(self):
        self.items = []
        self.parsed = 0
        self.syntax_errors = []
        self.truncated = False

    def parse(self, path: str, content: bytes, deadline: float):
        grammar = GRAMMARS.get(PurePosixPath(path).suffix.lower())
        if grammar is None or self.truncated:
            return
        tree = Parser(grammar).parse(content)
        if tree.root_node.has_error:
            self.syntax_errors.append(path)
            return
        self.parsed += 1
        extractor = Python() if grammar == PY else JavaScript()
        scopes = []
        for index, node in enumerate(walk(tree.root_node)):
            if index % 256 == 0 and time.monotonic() >= deadline:
                raise TimeoutError("Static analysis timed out.")
            while scopes and node.start_byte >= scopes[-1][0]:
                scopes.pop()
            scope, parent_kind = scopes[-1][1:] if scopes else ("", "")
            for item in extractor.extract(node, scope, parent_kind):
                if len(self.items) >= MAX_FINDINGS:
                    self.truncated = True
                    return
                item["path"] = path
                self.items.append(item)
                if item["kind"] in {"function", "method", "class"}:
                    qualified = (scope + "." if scope else "") + item["name"]
                    scopes.append((node.end_byte, qualified[-512:], item["kind"]))

    def finish(self, paths):
        for item in self.items:
            if item["kind"] == "import" and (target := resolve(item, paths)):
                item["target_path"] = target
        return {"parsed_files": self.parsed, "syntax_error_files": self.syntax_errors,
                "truncated": self.truncated, "counts": dict(Counter(i["kind"] for i in self.items))}
