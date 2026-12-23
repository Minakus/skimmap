# Author: Minakus
"""Is a moved Python definition still the same thing in its new place?

Identical text is not enough: a function that reads TIMEOUT behaves differently in a module where TIMEOUT
has another value. So every outside name it uses must lead to the same definition as before.
"""
import ast
import builtins
import posixpath

from .neutral import python_tree
from .pyfacts import DEFS, PLAIN_BASES, bindings, eager, loads, locals_of, odd_decorators, tail, top

MODULE_BOUND = {"__name__", "__file__", "__package__", "__doc__", "__spec__", "__path__", "globals", "locals",
                "vars", "eval", "exec", "dir", "__import__"}
EMPTY = ast.dump(ast.parse("def f(): pass").body[0].args)


def python_blocks(lines):
    """Top-level definitions as (name, first line, last line), with the comments right above them."""
    tree = python_tree(lines)
    found = []
    for node in tree.body if tree else ():
        if isinstance(node, DEFS):
            first = top(node)
            while first > 1 and lines[first - 2].startswith("#") and not lines[first - 2].startswith("#!"):
                first -= 1
            found.append((node.name, first, node.end_lineno))
    return found


def _module(path, item, alias):
    """Where an import leads, as a slash path without .py, plus the name taken from it."""
    if isinstance(item, ast.Import):
        return alias.name.replace(".", "/") if alias.asname else alias.name, None
    base = path
    for _ in range(item.level):
        base = posixpath.dirname(base)
    name = (item.module or "").replace(".", "/")
    return (posixpath.join(base, name) if item.level else name), alias.name


def _find(path, name, trees):
    """Follow a top-level name to ("def", path, node), ("constant", ...) or ("import", ...). None if unsure."""
    found = bindings(trees[path]).get(name, []) if trees[path] else []
    if len(found) != 1 or found[0] is None:
        return None
    item = found[0]
    if isinstance(item, DEFS):
        return ("def", path, item)
    if isinstance(item, (ast.Import, ast.ImportFrom)):
        alias = next(a for a in item.names if (a.asname or a.name.split(".")[0]) == name)
        module, wanted = _module(path, item, alias)
        for other in trees if wanted else ():  # follow the import into a file that this diff touches
            stem = other[:-3].removesuffix("/__init__")
            if stem == module or stem.endswith("/" + module):
                rest = {k: v for k, v in trees.items() if k != path}
                return _find(other, wanted, rest) if other != path else None
        return ("import", module, wanted)
    if getattr(item, "value", None) is not None and len(getattr(item, "targets", [0])) == 1:
        try:
            value = ast.literal_eval(item.value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return None
        if isinstance(value, (int, float, str, bytes, type(None))):  # two equal lists are still two lists
            return ("constant", repr(value), None)
    return None


def _same_thing(name, paths, trees, moved, seen):
    """Does `name` mean the same in both files? Definitions that exist twice are compared all the way down."""
    was, now = (_find(p, name, t) for p, t in zip(paths, trees))
    if was is None or now is None or was[0] != now[0]:
        return False
    if was[0] != "def":
        return was == now
    if moved.get(was[1], was[1]) == now[1] or name in seen:
        return True  # one definition, reached by two routes; any edit to it is visible at its own place
    if ast.dump(was[2]) != ast.dump(now[2]):
        return False
    inner = loads(was[2]) - locals_of(was[2]) - {was[2].name}
    known = [set(bindings(t[x[1]])) for x, t in ((was, trees[0]), (now, trees[1]))]
    return not inner & MODULE_BOUND and all(
        x in known[0] and x in known[1] and _same_thing(x, (was[1], now[1]), trees, moved, seen | {name})
        for x in inner if x in known[0] or x in known[1])


def python_doubt(name, old_file, new_file, old_trees, new_trees, moved):
    """Return (why the move may change behaviour or None, what was checked)."""
    here, there = old_trees[old_file["old"]], new_trees[new_file["new"]]
    was, now = bindings(here), bindings(there)
    old_node, node = (next(x for x in t.body if isinstance(x, DEFS) and x.name == name) for t in (here, there))
    if len(was[name]) != 1 or len(now[name]) != 1:
        return f"`{name}` is defined more than once in the file", []
    if odd_decorators(node):
        return f"its decorator `{odd_decorators(node)[0]}` runs at import, so order or place may matter", []
    if isinstance(node, ast.ClassDef) and (node.keywords or not {tail(b) for b in node.bases} <= PLAIN_BASES):
        return "its base class may keep a list of the classes built on it", []
    if isinstance(node, ast.ClassDef) and any(isinstance(x, ast.Call) for part in node.body
                                              if not isinstance(part, DEFS) for x in ast.walk(part)):
        return "its class body calls something at import, so order or place may matter", []
    for part in there.body:
        if part.lineno < node.lineno and name in _runs_now(part):
            return f"`{name}` is used at import before its new place, on line {part.lineno}", []
    for used in sorted(set().union(*map(loads, eager(node)), set())):
        for item in now.get(used, []):
            if item is None or item.lineno > node.lineno:
                return f"it needs `{used}` at import, which is only set later in the file", []
    if old_file is new_file:
        return None, ["Defined once before and once after", "Nothing uses it at import before its new place"]
    return _elsewhere(name, old_node, node, (old_file, new_file), (was, now), (old_trees, new_trees), moved)


def _runs_now(part):
    return set().union(*map(loads, eager(part)), set()) if isinstance(part, DEFS) else loads(part)


def _elsewhere(name, old_node, node, files, binds, trees, moved):
    """The extra checks for a move from one file to another."""
    (old_file, new_file), (was, now), same = files, binds, []
    if name.lower().startswith("test"):
        if not posixpath.basename(new_file["new"]).startswith("test_") or getattr(node, "args", None) and ast.dump(node.args) != EMPTY:
            return "a test may not be found there, or may get other fixtures", []
    futures = [sorted(a.name for x in t.body if isinstance(x, ast.ImportFrom) and x.module == "__future__"
                      for a in x.names) for t in (trees[0][old_file["old"]], trees[1][new_file["new"]])]
    if futures[0] != futures[1]:
        return "the two files have different `from __future__` imports", []
    if "*" in was or "*" in now:
        return "one of the files uses `import *`", []
    if any(isinstance(x, ast.ImportFrom) and x.level for x in ast.walk(node)):
        return "it contains a relative import", []
    at_import = set().union(*map(loads, eager(old_node)), set())
    for used in sorted((loads(old_node) - locals_of(old_node) | at_import) - {name}):
        if used in MODULE_BOUND:
            return f"it uses `{used}`, which depends on the module", []
        if used not in was and used not in now:
            continue
        if used not in now:
            if hasattr(builtins, used):
                return f"`{used}` was redefined in {old_file['old']} but is the builtin in {new_file['new']}", []
            return f"`{used}` is not defined in {new_file['new']}", []
        if used not in was:
            return f"`{used}` means something else in {new_file['new']}", []
        if not _same_thing(used, (old_file["old"], new_file["new"]), trees, moved, frozenset()):
            return f"`{used}` may not be the same thing in {new_file['new']}", []
        same.append(used)
    left = trees[1].get(old_file["new"]) if old_file["new"] else None
    if left and name not in bindings(left) and name in loads(left):
        return f"{old_file['new']} still uses `{name}` but no longer defines it", []
    checks = ["Defined once before and once after", "Nothing uses it at import before its new place"]
    return None, checks + [f"`{x}` leads to the same definition in both files" for x in same]
