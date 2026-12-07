from collections.abc import Iterator

from tree_sitter import Node


def field(node: Node, name: str) -> Node | None:
    return node.child_by_field_name(name)


def text(node: Node | None) -> str:
    if node is None or node.end_byte - node.start_byte > 512:
        return ""
    return node.text.decode("utf-8")


def reference(node: Node | None) -> str:
    """Read a simple name or dotted reference without retaining arguments or source."""
    if node is None:
        return ""
    value = text(node)
    return value if value and all(
        part.replace("$", "_").isidentifier() for part in value.split(".")
    ) else ""


def literal(node: Node | None) -> str | None:
    if node is None or node.type != "string":
        return None
    value = text(node)
    if len(value) >= 2 and value[0] in {"'", '"'} and value[-1] == value[0]:
        if "\\" not in value and "\n" not in value and value[:3] not in {"'''", '"""'}:
            return value[1:-1]
    return None


def walk(root: Node) -> Iterator[Node]:
    """Preorder traversal with memory proportional to nesting depth."""
    cursor = root.walk()
    while True:
        if cursor.node.is_named:
            yield cursor.node
        if cursor.goto_first_child():
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return


def fact(node: Node, kind: str, name: str, **details) -> dict:
    return {"kind": kind, "name": name, "start_line": node.start_point.row + 1,
            "end_line": node.end_point.row + int(node.end_point.column > 0),
            **{key: value for key, value in details.items() if value}}


HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head", "trace"}
