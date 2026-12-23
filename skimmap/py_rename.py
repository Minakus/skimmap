# Author: Minakus
"""Reasons why a renamed Python name may be more than a name, found in one version of one file."""
import ast

from .neutral import python_tree
from .pyfacts import DEFS, FUNCTIONS, PLAIN_BASES, odd_decorators, tail
from .py_uses import bound, built_on, docstrings, parents_of, passed_on, reads_names, stem_defines
from .world import FOUND_BY_NAME, has, words

LOOKUPS = {"locals", "vars", "globals", "eval", "exec", "getattr", "setattr", "hasattr", "delattr"}


def python_objection(file, side, name, files, cache, world):
    """Return (where the name is defined, first objection, is it used)."""
    key = (id(file), side)
    if key not in cache:
        tree = python_tree(file[side + "_text"])
        cache[key] = tree and (tree, parents_of(tree), docstrings(tree))
    if not cache[key]:
        return None, f"{file[side]} does not parse as Python", False
    tree, parents, docs = cache[key]
    where, used, why = None, False, None
    if side == "new" and name not in bound(tree) and any(isinstance(x, ast.Name) and x.id == name for x in ast.walk(tree)):
        why = f"{file[side]} uses it without defining or importing it"
    if any(isinstance(x, ast.alias) and x.name == "*" for x in ast.walk(tree)):
        why = why or f"{file[side]} uses `import *`, which can bring in the same name"
    for x in ast.walk(tree):
        above = parents.get(id(x))
        spot = f"{file[side]}:{getattr(x, 'lineno', 1)}"
        if isinstance(x, DEFS) and x.name == name:
            where = where or spot
            why = why or _definition(x, above, name)
            if not why and isinstance(above, ast.ClassDef) and built_on(above.name, files, side, world):
                why = f"{built_on(above.name, files, side, world)} builds another class on `{above.name}`, which may use the name too"
            if not why and reads_names(files, side):
                why = f"{reads_names(files, side)} reads `__name__`, so the name itself is data"
        elif isinstance(x, ast.arg) and x.arg == name:
            where = where or spot
            owner = parents.get(id(above))
            home = parents.get(id(owner))
            if odd_decorators(owner) or getattr(owner, "name", "").startswith("test") or getattr(home, "bases", None):
                why = why or f"it is a parameter that a framework may fill by name ({spot})"
            elif isinstance(owner, ast.Lambda) and isinstance(home, (ast.Call, ast.keyword)):
                taker = home.arg if isinstance(home, ast.keyword) else tail(home)
                if taker not in ("key", "sorted", "map", "filter", "reduce", "min", "max"):
                    why = why or f"it is a parameter of a lambda that is passed on, and may be read by name ({spot})"
            elif isinstance(owner, FUNCTIONS) and not why:
                taker = passed_on(owner, home, files, side, world)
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
            elif not isinstance(above, ast.ImportFrom) or not stem_defines(files, side, above.module or "", name):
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
        elif id(x) in docs and isinstance(x.value, str) and name in words(x.value) and has(world["text"](side), "__doc__"):
            why = why or f"it also appears in a text that is printed through `__doc__` ({spot})"
        if isinstance(x, ast.Name) and x.id in {"locals", "vars", "globals", "eval", "exec"}:
            why = why or f"{file[side]} looks names up with `{x.id}`"
    return where, why, used


def _definition(node, above, name):
    if FOUND_BY_NAME.match(name):
        return "test runners and frameworks find names like this by themselves"
    if odd_decorators(node):
        return f"its decorator `{odd_decorators(node)[0]}` may register it by name"
    bases = [tail(b) for b in getattr(node, "bases", ())]
    if isinstance(node, ast.ClassDef) and any(n.startswith("__") and not n.endswith("__") for x in ast.walk(node)
                                              for n in (getattr(x, "attr", None), getattr(x, "id", None), getattr(x, "name", None)) if n):
        return "names with two leading underscores inside it contain the class name"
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
            if base and (alias.asname or alias.name) == base and stem_defines(files, side, alias.name, name):
                return None
    return f"it is used as an attribute of something else ({spot})"
