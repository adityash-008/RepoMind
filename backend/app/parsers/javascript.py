from .common import HTTP_METHODS, fact, field, literal, reference, text

FUNCTIONS = {"function_declaration", "generator_function_declaration"}
FUNCTION_VALUES = {"arrow_function", "function_expression", "generator_function"}
CLASSES = {"class_declaration", "abstract_class_declaration"}


def required_module(node):
    if node is None or node.type != "call_expression" or reference(field(node, "function")) != "require":
        return None
    args = field(node, "arguments")
    return literal(args.named_children[0]) if args and args.named_child_count == 1 else None


def exported_names(node):
    declaration = field(node, "declaration")
    if any(child.type == "default" for child in node.children):
        yield "default"
    elif declaration:
        name = reference(field(declaration, "name"))
        if name:
            yield name
        for child in declaration.named_children:
            if child.type == "variable_declarator" and (name := reference(field(child, "name"))):
                yield name
    else:
        for child in node.named_children:
            if child.type == "export_clause":
                for item in child.named_children:
                    name = text(field(item, "alias")) or text(field(item, "name"))
                    if name:
                        yield name
            elif child.type == "namespace_export":
                yield text(child.named_children[-1])
        if any(child.type == "*" for child in node.children):
            yield "*"


class JavaScript:
    def __init__(self):
        self.factories = set()
        self.routers = set()

    def express_import(self, clause):
        for item in clause.named_children:
            if item.type == "identifier":
                name = text(item)
                self.factories.update({name, name + ".Router"})
            elif item.type == "namespace_import":
                self.factories.add(text(item.named_children[-1]) + ".Router")
            elif item.type == "named_imports":
                for spec in item.named_children:
                    if text(field(spec, "name")) == "Router":
                        self.factories.add(text(field(spec, "alias")) or "Router")

    def extract(self, node, scope, parent_kind):
        kind = node.type
        if kind in FUNCTIONS | CLASSES | {"method_definition"}:
            name = text(field(node, "name"))
            symbol = "class" if kind in CLASSES else "method" if kind == "method_definition" else "function"
            if name:
                yield fact(node, symbol, name, scope=scope)
        elif kind == "import_statement":
            module = literal(field(node, "source"))
            if module:
                yield fact(node, "import", module)
                if module == "express":
                    for child in node.named_children:
                        if child.type == "import_clause":
                            self.express_import(child)
        elif kind == "export_statement":
            module = literal(field(node, "source"))
            if module:
                yield fact(node, "import", module, form="re-export")
            for name in exported_names(node):
                yield fact(node, "export", name, module=module)
        elif kind == "variable_declarator":
            binding = field(node, "name")
            name = reference(binding)
            value = field(node, "value")
            if value is None:
                return
            if value.type in FUNCTION_VALUES and name:
                yield fact(node, "function", name, scope=scope)
            if scope or value.type != "call_expression":
                return
            callee = reference(field(value, "function"))
            if required_module(value) == "express":
                if name:
                    self.factories.update({name, name + ".Router"})
                elif binding.type == "object_pattern":
                    for prop in binding.named_children:
                        if text(prop) == "Router":
                            self.factories.add("Router")
                        elif text(field(prop, "key")) == "Router":
                            self.factories.add(text(field(prop, "value")))
            elif name and callee in self.factories:
                self.routers.add(name)
            elif name:
                fn = field(value, "function")
                if (fn and fn.type == "member_expression" and text(field(fn, "property")) == "Router"
                        and required_module(field(fn, "object")) == "express"):
                    self.routers.add(name)
        elif kind == "assignment_expression":
            target = reference(field(node, "left"))
            if target == "module.exports" or target.startswith(("module.exports.", "exports.")):
                yield fact(node, "export", target, value=reference(field(node, "right")))
            if not scope:
                self.routers.discard(target)
        elif kind == "new_expression":
            constructor = reference(field(node, "constructor"))
            if constructor:
                yield fact(node, "call", constructor, scope=scope, form="constructor")
        elif kind == "call_expression":
            target = reference(field(node, "function"))
            if target:
                yield fact(node, "call", target, scope=scope)
            module = required_module(node)
            if module:
                yield fact(node, "import", module, form="require")
            receiver, _, method = target.rpartition(".")
            if scope or receiver not in self.routers:
                return
            if node.parent.type != "expression_statement" or node.parent.parent.type != "program":
                return
            args = field(node, "arguments").named_children
            if method == "use":
                for arg in args:
                    if name := reference(arg):
                        yield fact(arg, "middleware", name, receiver=receiver)
            elif method in HTTP_METHODS | {"all"} and len(args) >= 2:
                path = literal(args[0])
                if path is not None:
                    yield fact(node, "route", method.upper() + " " + path, framework="Express",
                               receiver=receiver, handler=reference(args[-1]))
