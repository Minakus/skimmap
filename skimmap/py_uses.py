# Author: Minakus
"""Small questions about Python files that the rename rule asks."""
import ast
import posixpath
from functools import lru_cache

from .neutral import python_tree
from .pyfacts import DEFS, tail
from .world import is_doc, is_page, words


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


def index(tree):
    """Map each name to the nodes it occurs in, in whatever role."""
    found = {}
    for x in ast.walk(tree):
        names = [getattr(x, k, None) for k in ("name", "id", "arg", "attr", "asname", "rest")] + list(getattr(x, "kwd_attrs", ()))
        if isinstance(x, (ast.alias, ast.ImportFrom)):
            names += (getattr(x, "name", None) or getattr(x, "module", None) or "").split(".")
        elif isinstance(x, ast.Constant) and isinstance(x.value, (str, bytes)):
            names += words(x.value if isinstance(x.value, str) else x.value.decode("latin-1"))
        for name in {n for n in names if n}:
            found.setdefault(name, []).append(x)
    return found


@lru_cache(maxsize=64)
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


def _mentioning(name, files, side, world):
    """Every file that mentions a name, inside and outside the diff, as (path, text)."""
    found = [(f[side], "\n".join(f[side + "_text"] or ())) for f in files if f[side]]
    found += [(p, world["look"](p)) for p in sorted(world["ask"]({name}).get(name, ()))]
    return [(p, t) for p, t in found if name in words(t) and not is_doc(p) and not is_page(t)]


def built_on(name, files, side, world):
    """A file with a class that has this class as a base."""
    for path, text in _mentioning(name, files, side, world):
        tree = python_tree(text.split("\n")) if path.endswith((".py", ".pyi")) else None
        if tree and any(isinstance(x, ast.ClassDef) and name in map(tail, x.bases) for x in ast.walk(tree)):
            return path
    return None


def passed_on(owner, above, files, side, world):
    """Is a function handed to someone who could read its parameter names, as in Depends(current)?"""
    name = above.name if owner.name == "__init__" and isinstance(above, ast.ClassDef) else owner.name
    for path, text in _mentioning(name, files, side, world):
        tree = python_tree(text.split("\n")) if path.endswith((".py", ".pyi")) else None
        if tree is None:
            return path
        calls = [x for x in ast.walk(tree) if isinstance(x, ast.Call)]
        called = {id(x.func) for x in calls}
        if "Depends" not in words(text):  # FastAPI builds the class named in an annotation
            notes = [n for x in ast.walk(tree) for n in (getattr(x, "annotation", None), getattr(x, "returns", None)) if n]
            called |= {id(y) for n in notes for y in ast.walk(n)}
        opened = any(k.arg is None and tail(x) == name for x in calls for k in x.keywords)
        if opened or any(tail(x) == name and id(x) not in called for x in ast.walk(tree) if isinstance(x, (ast.Name, ast.Attribute))):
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
