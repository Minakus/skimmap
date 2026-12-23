# Author: Minakus
"""Small questions about Python files that the rename rule asks."""
import ast
import posixpath

from .neutral import python_tree
from .pyfacts import DEFS, tail
from .world import is_doc, words


def parents_of(tree):
    return {id(kid): node for node in ast.walk(tree) for kid in ast.iter_child_nodes(node)}


def docstrings(tree):
    bodies = [x.body for x in ast.walk(tree) if isinstance(x, (ast.Module, *DEFS)) and x.body]
    return {id(b[0].value) for b in bodies if isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant)}


def stem_defines(files, side, module, name):
    """Does a file of this diff, reachable as `module`, define the name?"""
    for f in files:
        path = f[side] or ""
        if path.endswith(".py") and posixpath.basename(path[:-3].removesuffix("/__init__")) == module.split(".")[-1]:
            tree = python_tree(f[side + "_text"] or [])
            if tree and any(getattr(x, "name", None) == name or name in [getattr(t, "id", None) for t in getattr(x, "targets", [])]
                            for x in tree.body):
                return True
    return False


def bound(tree):
    """Every name that something in the file defines, assigns or imports."""
    found = set()
    for x in ast.walk(tree):
        if isinstance(x, ast.alias):
            found.add((x.asname or x.name).split(".")[0])
        elif isinstance(x, ast.Name) and not isinstance(x.ctx, ast.Load):
            found.add(x.id)
        else:
            found.add(getattr(x, "name", None) if isinstance(x, (*DEFS, ast.ExceptHandler)) else getattr(x, "arg", None))
    return found


def passed_on(owner, above, files, side, world):
    """Is a function handed to someone who could read its parameter names, as in Depends(current)?"""
    name = above.name if owner.name == "__init__" and isinstance(above, ast.ClassDef) else owner.name
    texts = [(f[side], "\n".join(f[side + "_text"] or ())) for f in files if f[side]]
    texts += [(p, world["look"](p)) for p in sorted(world["ask"]({name}).get(name, ()))] if world["known"] else []
    for path, text in texts:
        if name not in words(text) or is_doc(path):
            continue
        tree = python_tree(text.split("\n")) if path.endswith((".py", ".pyi")) else None
        if tree is None:
            return path
        calls = [x for x in ast.walk(tree) if isinstance(x, ast.Call)]
        called = {id(x.func) for x in calls}
        if "Depends" not in words(text):  # FastAPI builds the class named in an annotation
            notes = [n for x in ast.walk(tree) for n in (getattr(x, "annotation", None), getattr(x, "returns", None)) if n]
            called |= {id(y) for n in notes for y in ast.walk(n)}
        if any(k.arg is None and tail(x) == name for x in calls for k in x.keywords) or any(tail(x) == name and id(x) not in called for x in ast.walk(tree) if isinstance(x, (ast.Name, ast.Attribute))):
            return path
    return None


def reads_names(files, side):
    """A file of this diff that turns functions or classes back into their names."""
    for f in files:
        if f[side] and f[side].endswith(".py") and {"__name__", "__qualname__"} & words("\n".join(f[side + "_text"] or ())):
            tree = python_tree(f[side + "_text"])
            if tree is None or any(isinstance(x, ast.Attribute) and x.attr in ("__name__", "__qualname__") for x in ast.walk(tree)):
                return f[side]
    return None
