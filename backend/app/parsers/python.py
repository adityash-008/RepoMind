from tree_sitter import Node

from .common import HTTP_METHODS, fact, field, literal, reference, text


def imports(node: Node):
    module = text(field(node, "module_name"))
    for item in node.children_by_field_name("name"):
        name = text(field(item, "name")) if item.type == "aliased_import" else text(item)
        alias = text(field(item, "alias")) or name
        yield module, name, alias
    if any(child.type == "wildcard_import" for child in node.named_children):
        yield module, "*", "*"


class Python:
    def __init__(self):
        self.constructors = set()
        self.routers = set()

    def extract(self, node, scope, parent_kind):
        kind = node.type
        top_level = node.parent is not None and node.parent.type == "module"
        if kind in {"import_from_statement", "import_statement"}:
            for module, name, alias in imports(node):
                if not name:
                    continue
                yield fact(node, "import", module or name, member=name if module else None, alias=alias)
                if top_level and module == "fastapi" and name in {"FastAPI", "APIRouter"}:
                    self.constructors.add(alias)
                if top_level and not module and name == "fastapi":
                    self.constructors.update({alias + ".FastAPI", alias + ".APIRouter"})
        elif kind == "assignment":
            value = field(node, "right")
            name = reference(field(node, "left"))
            if parent_kind == "class" and name == "__tablename__" and literal(value):
                yield fact(node, "database_model_candidate", scope, table=literal(value),
                           basis="class declares __tablename__")
            if scope or node.parent.parent.type != "module":
                return
            if name == "__all__" and value and value.type in {"list", "tuple"}:
                for child in value.named_children:
                    if exported := literal(child):
                        yield fact(child, "export", exported)
            if name:
                self.routers.discard(name)
                if value and value.type == "call" and reference(field(value, "function")) in self.constructors:
                    self.routers.add(name)
        elif kind in {"function_definition", "class_definition"}:
            symbol = "class" if kind == "class_definition" else (
                "method" if parent_kind == "class" else "function")
            name = text(field(node, "name"))
            if name:
                yield fact(node, symbol, name, scope=scope)
        elif kind == "call":
            target = reference(field(node, "function"))
            if target:
                yield fact(node, "call", target, scope=scope)
            receiver, _, method = target.rpartition(".")
            if receiver not in self.routers:
                return
            decorator = node.parent
            if decorator.type != "decorator" or scope:
                return
            definition = field(decorator.parent, "definition")
            if not definition or definition.type != "function_definition":
                return
            args = field(node, "arguments").named_children
            if method == "middleware":
                yield fact(node, "middleware", text(field(definition, "name")), receiver=receiver)
                return
            if method not in HTTP_METHODS:
                return
            path = literal(args[0]) if args else None
            for arg in args:
                if arg.type == "keyword_argument" and text(field(arg, "name")) == "path":
                    path = literal(field(arg, "value"))
            if path is not None:
                yield fact(node, "route", method.upper() + " " + path, framework="FastAPI",
                           handler=text(field(definition, "name")), receiver=receiver)
