# Author: Minakus
"""Run every rule in a fixed order and prove that no line got lost."""
import re

from . import gitio
from .braces import fold_blank, fold_braces
from .generated import fold_generated
from .model import lines_of, rebuild, suspect
from .moves import fold_moves
from .neutral import fold_neutral
from .parse import parse
from .renames import fold_renames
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
    return files, top, gitio.find_tree(files, top, revs)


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
    fold_generated(files)
    fold_neutral(files)
    fold_braces(files)
    fold_renames(files, world)
    fold_moves(files, world)
    fold_blank(files)
    return check_balance(files)


def check_balance(files):
    """Every changed line is read, suspect or folded, and folded lines are listed exactly once."""
    lines = lines_of(files)
    folds = list({id(x["fold"]): x["fold"] for x in lines if x["fold"]}.values())
    count = {s: sum(x["state"] == s for x in lines) for s in ("read", "suspect", "folded")}
    listed = [id(x) for f in folds for x in f["lines"]]
    if sum(count.values()) != len(lines) or len(listed) != len(set(listed)) or len(listed) != count["folded"]:
        raise AssertionError(f"line accounting is broken: {count}, {len(lines)} lines, {len(listed)} listed")
    return {"files": files, "folds": folds, "count": count, "total": len(lines)}
