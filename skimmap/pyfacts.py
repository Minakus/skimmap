# Author: Minakus
"""Facts about one version of a Python file: where names are bound, and how they are used."""
import ast
from functools import lru_cache

from .neutral import python_tree
from .world import words

SAFE_DECORATORS = {"staticmethod", "classmethod", "property", "dataclass", "abstractmethod", "lru_cache",
                   "cache", "cached_property", "wraps", "contextmanager", "overload", "final", "override"}
PLAIN_BASES = {"object", "ABC", "Exception", "ValueError", "TypeError", "RuntimeError", "KeyError",
               "LookupError", "OSError", "Protocol", "NamedTuple", "TypedDict", "Enum", "IntEnum", "StrEnum"}
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFS = (*FUNCTIONS, ast.ClassDef)
SCOPES = (*DEFS, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def string_lines(lines):
    """Numbers of the lines touched by a string that spans lines. None if the file does not parse."""
    tree = python_tree(lines)
    if tree is None:
        return None
    return {n for x in ast.walk(tree) if isinstance(x, (ast.Constant, ast.JoinedStr))
            and x.end_lineno > x.lineno for n in range(x.lineno, x.end_lineno + 1)}


def tail(node):
    """`a.b.c` or `c(...)` -> "c"."""
    node = node.func if isinstance(node, ast.Call) else node
    return getattr(node, "attr", getattr(node, "id", None))


def odd_decorators(node):
    return [tail(d) or "?" for d in getattr(node, "decorator_list", []) if tail(d) not in SAFE_DECORATORS]


def top(node):
    """First line of a definition, decorators included."""
    return min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])


@lru_cache(maxsize=65536)
def loads(node):
    """Names a piece of code reads, including names inside quoted annotations."""
    found = set()
    for x in ast.walk(node):
        if isinstance(x, ast.Name):
            found.add(x.id)
        elif isinstance(x, (ast.Global, ast.Nonlocal)):
            found.update(x.names)
        for note in (getattr(x, "annotation", None), getattr(x, "returns", None)):
            for text in ast.walk(note) if isinstance(note, ast.AST) else ():
                if isinstance(text, ast.Constant) and isinstance(text.value, str):
                    found |= words(text.value)
    return frozenset(found)


def reads(tree, name):
    """Names that a top-level definition reads."""
    return next((loads(x) for x in tree.body if isinstance(x, DEFS) and x.name == name), frozenset())


def locals_of(node):
    """Names that surely belong to the function itself."""
    if not isinstance(node, FUNCTIONS):
        return set()
    spec = node.args
    found = {a.arg for a in [*spec.posonlyargs, *spec.args, *spec.kwonlyargs, spec.vararg, spec.kwarg] if a}
    todo = list(node.body)
    shared = {n for x in ast.walk(node) if isinstance(x, (ast.Global, ast.Nonlocal)) for n in x.names}
    while todo:
        x = todo.pop()
        if isinstance(x, DEFS):
            found.add(x.name)
        elif isinstance(x, (ast.Import, ast.ImportFrom)):
            found.update((a.asname or a.name).split(".")[0] for a in x.names)
        elif isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
            found.add(x.id)
        if not isinstance(x, SCOPES):
            todo.extend(ast.iter_child_nodes(x))
    return found - shared


def eager(node):
    """What a definition runs at import time: decorators, defaults, annotations, bases, class body."""
    if isinstance(node, FUNCTIONS):
        spec = node.args
        notes = [a.annotation for a in ast.walk(spec) if isinstance(a, ast.arg)]
        return [x for x in [*node.decorator_list, *spec.defaults, *spec.kw_defaults, *notes, node.returns] if x]
    parts = [*node.decorator_list, *node.bases, *(k.value for k in node.keywords)]
    for item in node.body:
        parts += eager(item) if isinstance(item, DEFS) else [item]
    return parts


def defaults(node):
    """Values that are worked out once, when the definition runs."""
    if isinstance(node, FUNCTIONS):
        return [x for x in [*node.args.defaults, *node.args.kw_defaults] if x]
    parts = []
    for item in node.body:
        if isinstance(item, DEFS):
            parts += defaults(item)
        elif isinstance(item, ast.AnnAssign):
            parts += [item.value] if item.value else []
        else:
            parts.append(item)
    return parts


@lru_cache(maxsize=512)
def bindings(tree):
    """Top-level name -> list of statements that bind it. Nested or unclear ones are listed as None."""
    found = {}
    for item in tree.body:
        clear = isinstance(item, (*DEFS, ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign))
        for x in ([item] if isinstance(item, DEFS) else ast.walk(item)):
            names = []
            if isinstance(x, DEFS):
                names = [x.name]
            elif isinstance(x, (ast.Import, ast.ImportFrom)):
                names = [a.asname or a.name.split(".")[0] for a in x.names]
            elif isinstance(x, ast.Name) and not isinstance(x.ctx, ast.Load):
                names = [x.id]
            elif isinstance(x, ast.ExceptHandler) and x.name:
                names = [x.name]
            for name in names:
                found.setdefault(name, []).append(item if clear else None)
    for x in ast.walk(tree):
        if isinstance(x, ast.Global):  # some function rebinds it later
            for name in x.names:
                found.setdefault(name, []).append(None)
    return found
