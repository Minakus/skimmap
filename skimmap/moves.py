# Author: Minakus
"""Find top-level functions and classes that left one place and arrived in another."""
import re
from difflib import SequenceMatcher

from .bracemoves import brace_blocks, brace_doubt
from .braces import SCRIPT
from .jsnames import declared
from .model import ext, fold, is_open, suspect, texts
from .neutral import python_tree
from .pyfacts import bindings
from .pymoves import python_blocks, python_doubt
from .rename_rules import FOUND_BY_NAME
from .world import others, stem, words

PICKLES = {"pickle", "cloudpickle", "dill", "shelve", "joblib"}


def path_read(text):
    """Does this code look at the module path of an object, itself or by pickling it?"""
    found = words(text)
    return bool(PICKLES & found or "__module__" in found)


def _blocks(files, side):
    """Definitions whose every line was removed (side "old") or added (side "new")."""
    found = {}
    for file in files:
        text, kind = file[side + "_text"], ext(file)
        if text is None or not file[side] or kind not in SCRIPT | {".go", ".py"}:
            continue
        changed = {x["no"]: x for run in file["runs"] for x in run[side]}
        for name, first, last in python_blocks(text) if kind == ".py" else brace_blocks(file, text):
            lines = [changed.get(no) for no in range(first, last + 1)]
            while lines and lines[0] is None and text[first - 1][:1] in ("#", "/"):
                lines, first = lines[1:], first + 1  # a comment above it may have stayed behind
            if lines and None not in lines and is_open(lines):
                found.setdefault((name, kind == ".py"), []).append((file, lines))
    return found


def edits(old, new):
    """Lines that differ between two versions of a block."""
    pairs = SequenceMatcher(None, texts(old), texts(new), autojunk=False).get_opcodes()
    return [x for op, a, b, c, d in pairs if op != "equal" for x in old[a:b] + new[c:d]]


def fold_moves(files, world):
    gone, came = _blocks(files, "old"), _blocks(files, "new")
    trees = [{f[s]: python_tree(f[s + "_text"]) for f in files if f[s] and ext(f) == ".py" and f[s + "_text"] is not None}
             for s in ("old", "new")]
    renamed = {f["old"]: f["new"] for f in files if f["old"]}
    pairs = []
    for key in gone.keys() & came.keys():
        (old_file, old), (new_file, new) = gone[key][0], came[key][0]
        if len(gone[key]) == len(came[key]) == 1 and old[0]["run"] is not new[0]["run"]:
            changed = edits(old, new)
            if len(changed) <= max(4, (len(old) + len(new)) // 5):  # otherwise it is a rewrite, not a move
                pairs.append((key, old_file, old, new_file, new, changed))
    pairs.sort(key=lambda p: (p[3]["new"], p[4][0]["no"]))
    held, asked = {}, set()
    for (name, python), old_file, *_ in (p for p in pairs if p[1] is not p[3]):
        path = old_file["old"]
        if path not in held:
            held[path] = set(bindings(trees[0][path]) if python else declared(path, old_file["old_text"]))
        asked |= {name, stem(path) or name} | held[path] | PICKLES
    outside = world["ask"](asked) if asked else {}
    for (name, python), old_file, old, new_file, new, changed in pairs:
        spot = f"{old_file['old']}:{old[0]['no']} to {new_file['new']}:{new[0]['no']}"
        if python:
            doubt, checks = python_doubt(name, old_file, new_file, trees, renamed, world)
        else:
            doubt, checks = brace_doubt(name, old_file, new_file, texts(new), world)
        if not doubt and old_file is not new_file:
            used = held[old_file["old"]] & {w for t in texts(old) for w in words(t)}
            doubt = _missed(name, used, python, old_file, new_file, files, outside, world)
            checks = checks + [f"No other file takes `{name}` from {old_file['old']}, or replaces what it uses there"]
        if doubt:
            suspect(old + new, f"`{name}` moved from {spot}, but {doubt}")
            continue
        same = f"{len(old) - sum(x['side'] == '-' for x in changed)} lines are identical and in the same order"
        for x in changed:
            x["moved"] = (old, new)
        suspect(changed, f"`{name}` moved from {spot} and was edited on the way")
        fold(old + new, "moved", f"`{name}` moved from {spot}"
             + (", with edits that are shown" if changed else ""), [same, *checks])


def _missed(name, used, python, old_file, new_file, files, outside, world):
    """Who else counts on the function being in its old file, or on changing what it uses there?"""
    if not world["known"]:
        return "the rest of the repository could not be checked"
    if old_file["old"].endswith(".go"):
        return None  # one package, wherever the file is
    if FOUND_BY_NAME.match(name) and not (python and name.startswith("test")):  # tests have their own check
        return "a framework may look for this name in the old file"
    if python and any(path_read(text) for _, text in others(files)) or python and PICKLES & set(outside):
        return "stored data or a lookup may hold the module name it had before"
    left, word = old_file["new_text"] or [], stem(old_file["old"])
    there = declared(old_file["new"], left) if not python and left else bindings(python_tree(left)) if left and python_tree(left) else {}
    near = others(files, old_file, new_file)
    if name not in there:
        for path, text in near:
            if name in words(text) and (word is None or word in words(text)):
                return f"{path} may still take `{name}` from {old_file['old']}"
        far = sorted(outside.get(name, ()))
        if far and (word is None or outside.get(word)):
            return f"{far[0]} also mentions `{name}` and is not in this diff"
    for held in sorted(used):  # a test or a settings file may do `utils.LIMIT = 0`, or patch("utils.LIMIT")
        poke = re.compile(rf"\.{re.escape(held)}\s*=(?!=)|[.'\"`]{re.escape(held)}['\"`]")
        far = [(p, world["look"](p)) for p in sorted(outside.get(held, set()) & (outside.get(word, set()) if word else outside.get(held, set())))]
        for path, text in near + far:
            if (word is None or word in words(text)) and poke.search(text):
                return f"{path} may replace `{held}` in {old_file['old']}, which this code no longer reads"
    return None
