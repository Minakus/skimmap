# Author: Minakus
"""When is a new name more than a new name? The checks that look at all files at once."""
import builtins
import keyword
import re

from .braces import BRACES
from .js_rename import brace_objection
from .model import ext
from .py_rename import python_objection
from .world import WORD

# Names that a test runner or a framework looks for by itself.
FOUND_BY_NAME = re.compile(
    r"tests?(_|$|[A-Z])|Test|Benchmark|Example|Fuzz|setUp|tearDown|pytest_|do_[A-Z]|visit_|on[A-Z_]|handle|lambda_"
    r"|get(ServerSide|Static)|generate[A-Z]|(main|init|app|application|loader|action|middleware|GET|POST|PUT|PATCH|DELETE)$")


def bad_name(a, b):
    if keyword.iskeyword(a) or keyword.iskeyword(b) or hasattr(builtins, b) or hasattr(builtins, a):
        return "one of them is a keyword or a builtin"
    if not (a + b).isascii():
        return "one of them has letters outside plain ASCII, which can look alike"
    if len(a) - len(a.lstrip("_")) != len(b) - len(b.lstrip("_")) or a.endswith("__") or b.endswith("__"):
        return "leading underscores change what a name means"
    if a.lstrip("_")[:1].isupper() != b.lstrip("_")[:1].isupper():
        return "the first letter changed case, which has a meaning in some languages"
    if FOUND_BY_NAME.match(a) or FOUND_BY_NAME.match(b):
        return "test runners and frameworks find names like this by themselves"
    return None


def defined(files, a, b, cache, world):
    """Return (where the name is defined, what speaks against a plain rename)."""
    where, why, used = None, None, False
    for file in files:
        for side, name in (("old", a), ("new", b)):
            text = file[side + "_text"]
            if text is None or not file[side] or ext(file) not in BRACES | {".py", ".pyi"}:
                continue
            key = (id(file), side, "words")
            if key not in cache:
                cache[key] = set(WORD.findall("\n".join(text)))
            if name in cache[key]:
                check = python_objection if ext(file) in (".py", ".pyi") else brace_objection
                place, objection, seen = check(file, side, name, files, cache, world)
                where, why, used = where or place, why or objection, used or seen
    if not where:
        return None, why or "no definition with this name changed in the diff"
    return where, why or (None if used else "nothing uses it, so something else may find it by name")


def left_over(files, a, b, outside, world):
    if not world["known"]:
        return "the rest of the repository could not be checked"
    for name, text in ((a, "is still used"), (b, "already existed")):
        for path in sorted(outside.get(name, ())):
            return f"`{name}` {text} in {path}, outside this diff"
    for file in files:
        for side, name, text in (("new", a, "is still used"), ("old", b, "already existed")):
            for no, line in enumerate(file[side + "_text"] or (), 1):
                if name in line and name in WORD.findall(line):
                    return f"`{name}` {text} in {file[side]}:{no}"
    was, now = (sum(WORD.findall(line).count(name) for file in files for line in file[side + "_text"] or () if name in line)
                for side, name in (("old", a), ("new", b)))
    if now < was:
        return f"`{a}` stood in {was} places and `{b}` only in {now}"
    return None
