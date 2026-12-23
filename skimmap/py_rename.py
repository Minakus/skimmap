# Author: Minakus
"""Reasons why a renamed Python name may be more than a name, found in one version of one file."""
import ast
import posixpath

from .neutral import python_tree
from .pyfacts import DEFS, FUNCTIONS, PLAIN_BASES, odd_decorators, tail
from .world import words

LOOKUPS = {"locals", "vars", "globals", "eval", "exec", "getattr", "setattr", "hasattr", "delattr"}


def _parents(tree):
    return {id(kid): node for node in ast.walk(tree) for kid in ast.iter_child_nodes(node)}


def _docstrings(tree):
    bodies = [x.body for x in ast.walk(tree) if isinstance(x, (ast.Module, *DEFS)) and x.body]
    return {id(b[0].value) for b in bodies if isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant)}


def _stem_defines(files, side, module, name):
    """Does a file of this diff, reachable as `module`, define the name?"""
    for f in files:
        path = f[side] or ""
        if path.endswith(".py") and posixpath.basename(path[:-3].removesuffix("/__init__")) == module.split(".")[-1]:
            tree = python_tree(f[side + "_text"] or [])
            if tree and any(getattr(x, "name", None) == name or name in [getattr(t, "id", None) for t in getattr(x, "targets", [])]
                            for x in tree.body):
                return True
    return False


def _passed_on(owner, above, files, side, world):
    """Is a function handed to someone who could read its parameter names, as in Depends(current)?"""
    name = above.name if owner.name == "__init__" and isinstance(above, ast.ClassDef) else owner.name
    texts = [(f[side], "\n".join(f[side + "_text"] or ())) for f in files if f[side]]
    texts += [(p, world["look"](p)) for p in sorted(world["ask"]({name}).get(name, ()))] if world["known"] else []
    for path, text in texts:
        if name not in words(text) or path.endswith((".md", ".rst")):
            continue
        tree = python_tree(text.split("\n")) if path.endswith((".py", ".pyi")) else None
        if tree is None:
            return path
        called = {id(x.func) for x in ast.walk(tree) if isinstance(x, ast.Call)}
        if any(tail(x) == name and id(x) not in called for x in ast.walk(tree) if isinstance(x, (ast.Name, ast.Attribute))):
            return path
    return None


def _reads_names(files, side):
    """A file of this diff that turns functions or classes back into their names."""
    for f in files:
        if f[side] and f[side].endswith(".py") and {"__name__", "__qualname__"} & words("\n".join(f[side + "_text"] or ())):
            tree = python_tree(f[side + "_text"])
            if tree is None or any(isinstance(x, ast.Attribute) and x.attr in ("__name__", "__qualname__") for x in ast.walk(tree)):
                return f[side]
    return None


def python_objection(file, side, name, files, cache, world):
    """Return (where the name is defined, first objection, is it used)."""
    key = (id(file), side)
    if key not in cache:
        tree = python_tree(file[side + "_text"])
        cache[key] = tree and (tree, _parents(tree), _docstrings(tree))
    if not cache[key]:
        return None, f"{file[side]} does not parse as Python", False
    tree, parents, docs = cache[key]
    where, used, why = None, False, None
    for x in ast.walk(tree):
        above = parents.get(id(x))
        spot = f"{file[side]}:{getattr(x, 'lineno', 1)}"
        if isinstance(x, DEFS) and x.name == name:
            where = where or spot
            why = why or _definition(x, above, name)
            if not why and _reads_names(files, side):
                why = f"{_reads_names(files, side)} reads `__name__`, so the name itself is data"
        elif isinstance(x, ast.arg) and x.arg == name:
            where = where or spot
            owner = parents.get(id(above))
            if odd_decorators(owner) or getattr(owner, "name", "").startswith("test"):
                why = why or f"it is a parameter that a framework may fill by name ({spot})"
            elif isinstance(owner, FUNCTIONS) and not why:
                taker = _passed_on(owner, parents.get(id(owner)), files, side, world)
                why = taker and f"`{owner.name}` is passed on in {taker}, where someone may read its parameter names"
        elif isinstance(x, ast.Name) and x.id == name:
            if isinstance(x.ctx, ast.Store):
                where = where or spot
                if isinstance(parents.get(id(above)), ast.ClassDef) or isinstance(above, ast.ClassDef):
                    why = why or f"it is a class field, which may be read by name ({spot})"
            else:
                used = True
                if tail(above) in LOOKUPS and isinstance(above, ast.Call):
                    why = why or f"it is passed to `{tail(above)}` ({spot})"
        elif isinstance(x, ast.keyword) and x.arg == name:
            why = why or f"it is a keyword argument, which may become data ({spot})"
        elif isinstance(x, ast.Attribute) and x.attr == name:
            used = True
            why = why or _attribute(x, file, side, name, files, parents, tree)
        elif isinstance(x, ast.alias) and name in (x.name.split(".") + [x.asname]):
            used = True
            if x.asname == name:
                where = where or spot
            elif not isinstance(above, ast.ImportFrom) or not _stem_defines(files, side, above.module or "", name):
                why = why or f"it is imported from code outside this diff ({spot})"
        elif isinstance(x, ast.ImportFrom) and name in (x.module or "").split("."):
            why = why or f"it is a module name ({spot})"
        elif isinstance(x, ast.Constant) and id(x) not in docs and isinstance(x.value, (str, bytes)):
            text = x.value if isinstance(x.value, str) else x.value.decode("latin-1")
            if name in text and name in words(text):
                why = why or f"it also appears inside a string ({spot})"
        elif isinstance(x, (ast.MatchAs, ast.MatchStar, ast.MatchMapping, ast.MatchClass)) if hasattr(ast, "MatchAs") else False:
            if name in (getattr(x, "name", None), getattr(x, "rest", None), *getattr(x, "kwd_attrs", ())):
                why = why or f"it is part of a match pattern ({spot})"
        if isinstance(x, ast.Name) and x.id in {"locals", "vars", "globals", "eval", "exec"}:
            why = why or f"{file[side]} looks names up with `{x.id}`"
    return where, why, used


def _definition(node, above, name):
    if odd_decorators(node):
        return f"its decorator `{odd_decorators(node)[0]}` may register it by name"
    bases = [tail(b) for b in getattr(node, "bases", ())]
    if isinstance(node, ast.ClassDef) and node.decorator_list:
        return f"its decorator `{tail(node.decorator_list[0])}` may print the class name"
    if isinstance(node, ast.ClassDef) and not (set(bases) <= PLAIN_BASES and not node.keywords):
        return f"its base class `{bases[0] if bases else '?'}` may use the class name"
    if isinstance(above, ast.ClassDef) and (above.bases or above.keywords):
        return f"`{above.name}` has a base class that may call this method by name"
    if isinstance(above, ast.ClassDef) and not (isinstance(node, FUNCTIONS) and name.startswith("_")):
        return f"it is a public part of `{above.name}`, which other code may call by name"
    return None


def _attribute(node, file, side, name, files, parents, tree):
    """Only self.name in the class that defines it, or module.name from this diff, is safe."""
    spot = f"{file[side]}:{node.lineno}"
    base = getattr(node.value, "id", None)
    if base in ("self", "cls"):
        home = node
        while home is not None and not isinstance(home, ast.ClassDef):
            home = parents.get(id(home))
        if home is not None and any(isinstance(x, FUNCTIONS) and x.name == name for x in home.body):
            return None
        return f"it is an attribute, which may be read by name ({spot})"
    for x in ast.walk(tree):
        for alias in x.names if isinstance(x, (ast.Import, ast.ImportFrom)) else ():
            if base and (alias.asname or alias.name) == base and _stem_defines(files, side, alias.name, name):
                return None
    return f"it is used as an attribute of something else ({spot})"
