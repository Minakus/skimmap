# Author: Minakus
"""Run every rule in a fixed order and prove that no line got lost."""
import re

from . import gitio
from .braces import glance_blank, glance_braces
from .generated import judge_generated
from .model import ext, lines_of, rebuild, suspect
from .moves import judge_moves
from .neutral import fold_json
from .parse import parse
from .pyfold import fold_blank_python, fold_python
from .renames import judge_renames
from .world import make_world

# Characters that do not show, or that make text read in another order than it runs.
HIDDEN = re.compile("[\x00-\x08\x0b-\x0d\x0e-\x1f\x7f-\x9f\u00ad\u061c\u115f\u1160\u180e\u200b-\u200f\u2028-\u202e"
                    "\u2060-\u206f\u3164\ufeff\uffa0\ufe00-\ufe0e\U000e0000-\U000e01ef]")
CODING = re.compile(r"[ \t\f]*#.*coding[:=]")


def load(data, revs, cwd=None):
    """Parse a diff and fetch the full old text of every file git still has."""
    files = parse(data)
    top = gitio.root(cwd)
    have = gitio.blobs([f["old_blob"] for f in files if f["old"]], top) if top else {}
    for file in files:
        blob = have.get(file["old_blob"])
        if file["opaque"]:
            continue
        if not file["old"]:
            rebuild(file, [])
        elif blob is not None:
            rebuild(file, gitio.split(blob))
        elif not file["new"]:
            rebuild(file, [x["text"] for run in file["runs"] for x in run["old"]])
    tree = gitio.find_tree(files, top, revs)
    if tree is not None:  # imports lead to renamed modules, so those are needed although nothing in them changed
        same = {f["new"]: f for f in files if gitio.unchanged(f) and f["new"].endswith(".py")}
        for name, data in gitio.contents(list(same), tree, top).items():
            same[name]["old_text"] = same[name]["new_text"] = gitio.split(data)
    return files, top, tree


def _head(lines):
    """The first two lines, if they tell the system how to run or read the file."""
    return [(no, x) for no, x in enumerate(lines[:2]) if CODING.match(x) or no == 0 and x.startswith("#!")]


def classify(files, top=None, tree=None):
    """Give every changed line its final state."""
    world = make_world(files, top, tree)
    for file in files:
        moved_head = file["old"] and file["new"] and file["new_text"] is not None and _head(file["old_text"]) != _head(file["new_text"])
        for run in file["runs"]:
            lines = run["old"] + run["new"]
            if moved_head:
                suspect([x for x in lines if x["no"] <= 2], "The line that says how to run or read this file changed or moved")
            if file["opaque"]:
                suspect(lines, file["notes"][-1].capitalize())
            for x in lines:
                bad = HIDDEN.search(x["text"][:-1] if x["text"].endswith("\r") else x["text"])
                if bad:
                    suspect([x], f"Hidden character U+{ord(bad[0]):04X}")
    judge_generated(files, world)
    fold_json(files)
    for file in files:
        if ext(file) in (".py", ".pyi") and file["old_text"] is not None and file["old"] and file["new"]:
            fold_python(file)
    glance_braces(files)
    judge_renames(files, world)
    judge_moves(files, world)
    fold_blank_python(files)
    glance_blank(files)
    return check_balance(files)


def check_balance(files):
    """Every changed line has one state, and every line that is not shown in full is listed exactly once."""
    lines = lines_of(files)
    folds = list({id(x["fold"]): x["fold"] for x in lines if x["fold"]}.values())
    count = {s: sum(x["state"] == s for x in lines) for s in ("read", "suspect", "glance", "folded")}
    listed = [id(x) for f in folds for x in f["lines"]]
    if sum(count.values()) != len(lines) or len(listed) != len(set(listed)) or len(listed) != count["folded"] + count["glance"]:
        raise AssertionError(f"line accounting is broken: {count}, {len(lines)} lines, {len(listed)} listed")
    return {"files": files, "folds": folds, "count": count, "total": len(lines)}
