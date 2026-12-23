# Author: Minakus
"""Find top-level functions and classes that left one place and arrived in another."""
import ast
import re
from difflib import SequenceMatcher

from .bracemoves import brace_blocks, brace_doubt
from .braces import SCRIPT
from .model import ext, fold, is_open, suspect, texts
from .neutral import python_tree
from .pyfacts import bindings, words
from .pymoves import python_blocks, python_doubt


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


def fold_moves(files, tree_known, ask):
    """`ask(names)` maps each name to the files outside the diff that mention it."""
    gone, came = _blocks(files, "old"), _blocks(files, "new")
    trees = [{f[s]: python_tree(f[s + "_text"]) for f in files if f[s] and ext(f) == ".py" and f[s + "_text"] is not None}
             for s in ("old", "new")]
    paths = {f["old"]: f["new"] for f in files if f["old"]}
    pairs = []
    for key in gone.keys() & came.keys():
        (old_file, old), (new_file, new) = gone[key][0], came[key][0]
        if len(gone[key]) == len(came[key]) == 1 and old[0]["run"] is not new[0]["run"]:
            changed = edits(old, new)
            if len(changed) <= max(4, (len(old) + len(new)) // 5):  # otherwise it is a rewrite, not a move
                pairs.append((key, old_file, old, new_file, new, changed))
    asked = {p[1]["old"]: p[0][1] for p in pairs if p[1] is not p[3]}
    names = {p[0][0] for p in pairs} | {_stem(p) for p in asked}
    names |= {n for path, python in asked.items() if python for n in bindings(trees[0][path])}
    outside = ask(names) if asked else {}
    for (name, python), old_file, old, new_file, new, changed in sorted(pairs, key=lambda p: (p[3]["new"], p[4][0]["no"])):
        spot = f"{old_file['old']}:{old[0]['no']} to {new_file['new']}:{new[0]['no']}"
        if python:
            doubt, checks = python_doubt(name, old_file, new_file, *trees, paths)
        else:
            doubt, checks = brace_doubt(name, old_file, new_file, texts(new))
        if not doubt and old_file is not new_file:
            doubt, checks = _outside(name, old_file, trees, tree_known, outside, checks)
            if python and not doubt:
                doubt = _patched(old, old_file, new_file, files, trees, outside)
        if doubt:
            suspect(old + new, f"`{name}` moved from {spot}, but {doubt}")
            continue
        same = f"{len(old) - sum(x['side'] == '-' for x in changed)} lines are identical and in the same order"
        for x in changed:
            x["moved"] = (old, new)
        suspect(changed, f"`{name}` moved from {spot} and was edited on the way")
        fold(old + new, "moved", f"`{name}` moved from {spot}"
             + (", with edits that are shown" if changed else ""), [same, *checks])


def _stem(path):
    """The word other files use to import this one."""
    folder, _, name = path.rpartition("/")
    stem = name.split(".")[0]
    return folder.rpartition("/")[2] if stem in ("__init__", "index") else stem


def _outside(name, old_file, trees, tree_known, outside, checks):
    """A function that left its file must not be missed by files the diff does not show."""
    if not tree_known or outside is None:
        return "the rest of the repository could not be checked", []
    left = trees[1].get(old_file["new"]) if old_file["new"] else None
    if left and name in bindings(left):
        return None, checks + [f"`{name}` can still be imported from {old_file['new']}"]
    used, stem = sorted(outside.get(name, ())), _stem(old_file["old"])
    if used and outside.get(stem) and ext(old_file) != ".go":
        return f"{used[0]} also mentions `{name}` and is not in this diff", []
    return None, checks + [f"No file outside this diff mentions both `{stem}` and `{name}`"]


def _patched(old, old_file, new_file, files, trees, outside):
    """A test or a settings file may set `utils.LIMIT` from outside; the moved code would no longer see it."""
    used, stem = {w for t in texts(old) for w in words(t)}, _stem(old_file["old"])
    held = {n for n, items in bindings(trees[0][old_file["old"]]).items() if isinstance(items[0], (ast.Assign, ast.AnnAssign))}
    for name in sorted(used & held):
        near = sorted(outside.get(stem, set()) & outside.get(name, set()))
        for file in files:
            whole = "\n".join(file["new_text"] or ())
            if file not in (old_file, new_file) and stem in words(whole) and re.search(rf"[.'\"]{name}\b", whole):
                near.append(file["new"])
        if near:
            return f"{near[0]} may set `{name}` in {old_file['old']}, which it no longer reads"
    return None
