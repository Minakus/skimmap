# Author: Minakus
"""Follow a top-level Python name to what it really is, and compare that between two files."""
import ast
import posixpath
import re
import sys

from .pyfacts import DEFS, FUNCTIONS, bindings, loads, locals_of

MODULE_BOUND = {"__name__", "__file__", "__package__", "__doc__", "__spec__", "__path__", "globals", "locals",
                "vars", "eval", "exec", "dir", "__import__"}


TESTS = re.compile(r"(^|/)(tests?|testing|examples?|docs)/")


def _homes(module, path, item, paths, both):
    """Files or folders of the repository that an import may mean, as paths without .py."""
    base = path
    for _ in range(getattr(item, "level", 0)):
        base = posixpath.dirname(base)
    if getattr(item, "level", 0):
        return {posixpath.join(base, module) if module else base}
    found = set()
    if module.split("/")[0] in sys.stdlib_module_names:  # a file next to the importer could still hide it, see same_thing
        return found
    aside = not any(TESTS.search(p) for p in both)
    for known in paths:
        if known.endswith(".py") and not (aside and TESTS.search(known)):
            place = "/" + known[:-3].removesuffix("/__init__") + "/"
            at = place.find("/" + module + "/")
            if at >= 0:
                found.add(place[1:at + len(module) + 1])
    return found


def find(path, name, trees, paths, both):
    """("def", path, node), ("constant", value, None) or ("import", place, name). None if unsure."""
    found = bindings(trees[path]).get(name, []) if trees.get(path) else []
    if len(found) != 1 or found[0] is None:
        return None
    item = found[0]
    if isinstance(item, DEFS):
        return ("def", path, item)
    if isinstance(item, (ast.Import, ast.ImportFrom)):
        alias = next(a for a in item.names if (a.asname or a.name.split(".")[0]) == name)
        whole = isinstance(item, ast.Import)
        module = (alias.name if whole else item.module or "").replace(".", "/")
        homes = _homes(module, path, item, paths, both)
        if len(homes) > 1:
            return None  # the same import could mean two files of this repository
        place = homes.pop() if homes else module
        for other in (place + ".py", place + "/__init__.py"):
            if not whole and other in trees and other != path:
                return find(other, alias.name, {k: v for k, v in trees.items() if k != path}, paths, both)
        return ("import", place + (" as" if whole and alias.asname else ""), None if whole else alias.name)
    if getattr(item, "value", None) is not None and len(getattr(item, "targets", [0])) == 1:
        try:
            value = ast.literal_eval(item.value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return None
        if isinstance(value, (int, float, str, bytes, type(None))):  # two equal lists are still two lists
            return ("constant", repr(value), None)
    return None


def same_thing(name, paths, trees, moved, known, seen=frozenset()):
    """Does `name` mean the same in both files?

    `paths` are the old and the new file, `trees` the parsed old and new versions, `known` all paths of the repository.
    """
    was, now = (find(p, name, t, known, paths) for p, t in zip(paths, trees))
    if was is None or now is None or was[0] != now[0]:
        return False
    if was[0] == "import":
        near = [posixpath.join(posixpath.dirname(p), was[1].split("/")[0] + ".py") in known for p in paths]
        return was == now and (near[0] == near[1] or posixpath.dirname(paths[0]) == posixpath.dirname(paths[1]))
    if was[0] == "constant":
        return was == now
    if moved.get(was[1], was[1]) == now[1] or name in seen:
        return True  # one definition, reached by two routes; any edit to it is visible at its own place
    if ast.dump(was[2]) != ast.dump(now[2]):
        return False
    label, left, before = was[2].name, trees[1].get(moved.get(was[1])), trees[0].get(now[1])
    twins = left and label in bindings(left) or before and label in bindings(before)
    if twins and (not isinstance(was[2], FUNCTIONS) or was[2].decorator_list or was[2].args.defaults or was[2].args.kw_defaults):
        return False  # two classes, or two functions with their own memory, are not one
    if any(isinstance(x, ast.ImportFrom) and x.level for x in ast.walk(was[2])):
        return False
    inner = loads(was[2]) - locals_of(was[2]) - {label}
    here = [set(bindings(t[x[1]])) for x, t in ((was, trees[0]), (now, trees[1]))]
    return not inner & MODULE_BOUND and all(
        x in here[0] and x in here[1] and same_thing(x, (was[1], now[1]), trees, moved, known, seen | {name})
        for x in inner if x in here[0] or x in here[1])
