# Author: Minakus
"""Find top-level functions and classes that left one place and arrived in another."""
from difflib import SequenceMatcher

from .bracemoves import brace_blocks, brace_doubt
from .braces import SCRIPT
from .jsnames import declared
from .model import ext, glance, is_open, suspect, texts
from .neutral import python_tree
from .pyfacts import bindings, reads
from .pymoves import python_blocks, python_doubt
from .users import missed, questions
from .world import words


UNSEEN = "Not checked: values that change while the program runs, circular imports, frameworks that look names up"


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


def judge_moves(files, world):
    gone, came = _blocks(files, "old"), _blocks(files, "new")
    trees = [{f[s]: python_tree(f[s + "_text"]) for f in files if f[s] and ext(f) == ".py" and f[s + "_text"] is not None}
             for s in ("old", "new")]
    renamed = {f["old"]: f["new"] for f in files if f["old"]}
    pairs = []
    for key in gone.keys() & came.keys():
        (old_file, old), (new_file, new) = gone[key][0], came[key][0]
        if len(gone[key]) == len(came[key]) == 1 and old[0]["run"] is not new[0]["run"]:
            changed = edits(old, new)
            if len(changed) < len(old) + len(new) and len(changed) <= max(4, (len(old) + len(new)) // 5):  # otherwise it is a rewrite, not a move
                pairs.append((key, old_file, old, new_file, new, changed))
    pairs.sort(key=lambda p: (p[3]["new"], p[4][0]["no"]))
    held, asked = {}, set()
    for (name, python), old_file, _, new_file, *_ in (p for p in pairs if p[1] is not p[3]):
        for path, tree, text in ((old_file["old"], trees[0], old_file["old_text"]), (new_file["new"], trees[1], new_file["new_text"])):
            if path not in held:
                held[path] = set(bindings(tree[path]) if python else declared(path, text))
            asked |= questions(name, path, held[path])
    outside = world["ask"](asked) if asked else {}
    for (name, python), old_file, old, new_file, new, changed in pairs:
        spot = f"{old_file['old']}:{old[0]['no']} to {new_file['new']}:{new[0]['no']}"
        if python:
            doubt, checks = python_doubt(name, old_file, new_file, trees, renamed, world)
        else:
            doubt, checks = brace_doubt(name, old_file, new_file, texts(new), world)
        used = set()
        if old_file is not new_file:
            said = reads(trees[0][old_file["old"]], name) if python else {w for t in texts(old) for w in words(t)}
            used = (held[old_file["old"]] | held[new_file["new"]]) & said - {name}
        if not doubt and old_file is not new_file:
            is_class = python and any(t.startswith("class ") for t in texts(old))
            doubt = missed(name, used, is_class, old_file, new_file, files, outside, world)
            checks = checks + [f"No file was found that imports `{name}` from {old_file['old']} or assigns to what it uses"]
        if doubt:
            suspect(old + new, f"`{name}` moved from {spot}, but {doubt}")
            continue
        same = f"{len(old) - sum(x['side'] == '-' for x in changed)} lines are identical and in the same order"
        for x in changed:
            x["moved"] = (old, new)
        suspect(changed, f"`{name}` moved from {spot} and was edited on the way")
        glance(old + new, "moved", f"`{name}` moved from {spot}" + (", edits are shown above" if changed else "")
               + (". It uses " + ", ".join(f"`{x}`" for x in sorted(used)) if used else ""), [same, *checks, UNSEEN])
