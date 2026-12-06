"""Dependency-free route/HTTP method contract preflight for OperiLedger's literal URLconf.

Fail closed on unsupported routing syntax; the Django resolver test remains authoritative.
"""
import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "backend"
METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def module_tree(root, module):
    return ast.parse((root / (module.replace(".", "/") + ".py")).read_text(encoding="utf-8-sig"))


def view_methods(root, module, tree, view):
    if isinstance(view, ast.Attribute) and isinstance(view.value, ast.Name):
        alias = view.value.id
        for node in tree.body:
            if not isinstance(node, ast.ImportFrom):
                continue
            for imported in node.names:
                if (imported.asname or imported.name) == alias:
                    base = module.split(".")[:-node.level] if node.level else []
                    target = ".".join(base + ([node.module] if node.module else []) + [imported.name])
                    return view_methods(root, target, module_tree(root, target), ast.Name(id=view.attr))
    if isinstance(view, ast.Call) and isinstance(view.func, ast.Name):
        # Existing review_action factory returns one decorated handler.
        name = view.func.id
        definitions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
        if len(definitions) == 1:
            nested = [n for n in definitions[0].body if isinstance(n, ast.FunctionDef)]
            if len(nested) == 1:
                return decorated_methods(nested[0])
    if isinstance(view, ast.Name):
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == view.id:
                return decorated_methods(node)
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == view.id for t in node.targets):
                return view_methods(root, module, tree, node.value)
            if isinstance(node, ast.ImportFrom) and node.module:
                for imported in node.names:
                    if (imported.asname or imported.name) == view.id:
                        base = module.split(".")[:-node.level] if node.level else []
                        target = ".".join(base + [node.module])
                        return view_methods(root, target, module_tree(root, target), ast.Name(id=imported.name))
    raise ValueError(f"Unsupported view declaration in {module}: {ast.unparse(view)}")


def decorated_methods(node):
    for dec in node.decorator_list:
        if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name) and dec.func.id in {"api", "endpoint"}:
            args = [ast.literal_eval(x) for x in dec.args]
            values = args[0] if len(args) == 1 and isinstance(args[0], (list, tuple)) else args
            return {v.lower() for v in values}
    raise ValueError(f"No supported method decorator: {node.name}")


def routes(root, module="config.urls", prefix=""):
    tree = module_tree(root, module)
    declarations = [n.value for n in tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "urlpatterns" for t in n.targets)]
    if len(declarations) != 1 or not isinstance(declarations[0], (ast.List, ast.Tuple)):
        raise ValueError(f"Unsupported urlpatterns declaration: {module}")
    calls = list(declarations[0].elts)
    for node in tree.body:
        if isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id == "urlpatterns":
            if not isinstance(node.op, ast.Add) or not isinstance(node.value, (ast.List, ast.Tuple)):
                raise ValueError(f"Unsupported urlpatterns extension: {module}")
            calls.extend(node.value.elts)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            func = node.value.func
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "urlpatterns":
                if func.attr != "append" or len(node.value.args) != 1:
                    raise ValueError(f"Unsupported urlpatterns mutation: {module}")
                calls.append(node.value.args[0])
    result = {}
    for call in calls:
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
            raise ValueError(f"Unsupported route in {module}")
        raw = prefix + ast.literal_eval(call.args[0])
        view = call.args[1]
        if call.func.id == "re_path" and not raw.startswith("api/v1/"):
            continue  # public SPA shell, not a versioned API route
        if call.func.id != "path":
            raise ValueError(f"Unsupported API route: {raw}")
        if isinstance(view, ast.Call) and isinstance(view.func, ast.Name) and view.func.id == "include":
            found = routes(root, ast.literal_eval(view.args[0]), raw)
        elif raw.startswith("api/v1/"):
            normalized = re.sub(r"<\w+:(\w+)>", r"{\1}", raw.removeprefix("api/v1"))
            found = {normalized: view_methods(root, module, tree, view)}
        else:
            continue
        if result.keys() & found.keys():
            raise ValueError(f"Duplicate routes: {result.keys() & found.keys()}")
        result.update(found)
    return result


def differences(actual, spec):
    paths = spec["paths"]
    errors = [f"Undocumented API route: {p}" for p in sorted(actual.keys() - paths.keys())]
    errors += [f"Documented but unregistered API route: {p}" for p in sorted(paths.keys() - actual.keys())]
    for path in sorted(actual.keys() & paths.keys()):
        documented = paths[path].keys() & METHODS
        if actual[path] != documented:
            errors.append(f"{path}: runtime methods {sorted(actual[path])}, documented methods {sorted(documented)}")
        expected_params = set(re.findall(r"\{(\w+)\}", path))
        for method in sorted(documented):
            op = paths[path][method]
            params = [p for p in op.get("parameters", []) if p.get("in") == "path"]
            if {p["name"] for p in params} != expected_params or any(p.get("required") is not True for p in params):
                errors.append(f"{method.upper()} {path}: incorrect required path parameters")
            if not op.get("responses"):
                errors.append(f"{method.upper()} {path}: no responses documented")
    return errors


def main():
    actual = routes(ROOT)
    spec = json.loads((ROOT / "config/openapi.json").read_text(encoding="utf-8-sig"))
    errors = differences(actual, spec)
    if errors:
        raise SystemExit("API contract preflight failed:\n" + "\n".join(errors))
    print(f"API contract preflight passed: {len(actual)} routes and {sum(map(len, actual.values()))} HTTP operations.")


if __name__ == "__main__":
    main()
