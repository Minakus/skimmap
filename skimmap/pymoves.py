# Author: Minakus
"""Is a moved Python definition still the same thing in its new place?

Identical text is not enough: a function that reads TIMEOUT behaves differently in a module where TIMEOUT
has another value. So every outside name it uses must lead to the same definition as before.
"""
import ast
import builtins
import posixpath
import sys

from .neutral import python_tree
from .pyfacts import (DEFS, FUNCTIONS, PLAIN_BASES, bindings, defaults, eager, loads, locals_of, odd_decorators, tail,
                      top)
from .pyorigin import MODULE_BOUND, same_thing
from .world import words

EMPTY = ast.dump(ast.parse("def f(): pass").body[0].args)
AROUND_TESTS = {"pytestmark", "autouse", "setup_module", "teardown_module", "setup_function", "teardown_function",
                "setUpModule", "tearDownModule"}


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


def _import_time(tree, end):
    """Names that run while the file is imported, before line `end`, followed through its own functions."""
    todo, seen = set(), set()
    for part in tree.body:
        if part.lineno < end:
            todo |= set().union(*map(loads, eager(part)), set()) if isinstance(part, DEFS) else loads(part)
    inside = {x.name: x for x in tree.body if isinstance(x, DEFS)}
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo |= loads(inside[name]) if name in inside else set()
    return seen


def _worked_out(x, bound):
    """Is this part of a default value computed, and not a constant of the standard library or a plain field()?"""
    if isinstance(x, ast.Attribute):
        items = bound.get(getattr(x.value, "id", None), [])
        return not (x.attr.isupper() and len(items) == 1 and isinstance(items[0], ast.Import) and not any(a.asname for a in items[0].names)
                    and x.value.id in sys.stdlib_module_names)
    if isinstance(x, ast.Call):
        plain = all(isinstance(k.value, ast.Constant) or getattr(k.value, "id", None) in ("list", "dict", "set", "tuple", "str", "int")
                    for k in x.keywords)
        return not (getattr(x.func, "id", None) == "field" and plain and not x.args)
    return isinstance(x, (ast.Subscript, ast.Await, ast.Yield, ast.NamedExpr))


def _starts_with_text(tree):
    first = tree.body[0] if tree and tree.body else None
    return isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)


def python_doubt(name, old_file, new_file, trees, moved, world):
    """Return (why the move may change behaviour or None, what was checked)."""
    here, there = trees[0][old_file["old"]], trees[1][new_file["new"]]
    was, now = bindings(here), bindings(there)
    old_node, node = (next(x for x in t.body if isinstance(x, DEFS) and x.name == name) for t in (here, there))
    if len(was[name]) != 1 or len(now[name]) != 1:
        return f"`{name}` is defined more than once in the file", []
    if odd_decorators(node):
        return f"its decorator `{odd_decorators(node)[0]}` runs at import, so order or place may matter", []
    if isinstance(node, ast.ClassDef) and (node.keywords or not {tail(b) for b in node.bases} <= PLAIN_BASES):
        return "its base class may keep a list of the classes built on it", []
    if name.lower().startswith("test") and old_file is new_file:
        return "tests run in the order of the file, and may share something", []
    if old_file is new_file and {"globals", "getmembers", "__subclasses__"} & words("\n".join(new_file["new_text"])):
        return "this file lists its own definitions, so their order may matter", []
    if any(_worked_out(x, now) for part in defaults(node) for x in ast.walk(part)):
        return "a default or a class field is worked out at import, so order or place may matter", []
    if _starts_with_text(trees[0].get(new_file["old"])) and not _starts_with_text(there):
        return "it now stands above the text that describes the module", []
    if name in _import_time(there, node.lineno):
        return f"`{name}` is needed at import, before its new place in the file", []
    for used in sorted(set().union(*map(loads, eager(node)), set())):
        items = now.get(used, [])
        if not items and "*" in now and not hasattr(builtins, used):
            return f"it needs `{used}` at import, which comes from an `import *`", []
        if len(items) > 1 or any(item is None or item.lineno > node.lineno for item in items):
            return f"it needs `{used}` at import, which is set later or more than once", []
    if old_file is new_file:
        if "*" in was or "*" in now:
            return "the file uses `import *`, which may bring in the same name", []
        return None, ["Defined once before and once after", "Nothing at the top level of the file needs it before its new place"]
    return _elsewhere(name, old_node, node, (old_file, new_file), (was, now), trees, moved, world)


def _elsewhere(name, old_node, node, files, binds, trees, moved, world):
    """The extra checks for a move from one file to another."""
    (old_file, new_file), (was, now), same = files, binds, []
    paths, here, there = (old_file["old"], new_file["new"]), trees[0][old_file["old"]], trees[1][new_file["new"]]
    before = trees[0].get(new_file["old"])
    if before and name not in bindings(before) and name in loads(before):
        return f"{paths[1]} already used another `{name}`", []
    if name.lower().startswith("test"):
        around = AROUND_TESTS & words("\n".join(old_file["old_text"] + new_file["new_text"]))
        apart = posixpath.dirname(paths[0]) != posixpath.dirname(paths[1])
        if not posixpath.basename(paths[1]).startswith("test_") or around or apart or not isinstance(node, FUNCTIONS) \
                or ast.dump(node.args) != EMPTY:
            return "a test may not be found there, or may run in another setting", []
    futures = [sorted(a.name for x in t.body if isinstance(x, ast.ImportFrom) and x.module == "__future__"
                      for a in x.names) for t in (here, there)]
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
                return f"`{used}` was redefined in {paths[0]} but is the builtin in {paths[1]}", []
            return f"`{used}` is not defined in {paths[1]}", []
        if used not in was:
            return f"`{used}` means something else in {paths[1]}", []
        if not same_thing(used, paths, trees, moved, world["paths"]()):
            return f"`{used}` may not be the same thing in {paths[1]}", []
        same.append(used)
    left = trees[1].get(old_file["new"]) if old_file["new"] else None
    if left and name not in bindings(left) and name in loads(left):
        return f"{old_file['new']} still uses `{name}` but no longer defines it", []
    checks = ["Defined once before and once after", "Nothing at the top level of the file needs it before its new place"]
    return None, checks + [f"`{x}` has the same definition text, or the same import, in both files" for x in same]
