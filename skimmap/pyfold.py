# Author: Minakus
"""Python layout and comments: which proven parts may be folded, and which only get a summary."""
from .model import ext, fold, glance, open_parts, suspect
from .neutral import PLAIN, TOOL, neutral_parts, python_comments, python_form, tree_form

PROOF = ["Old file with only the folded lines put in: same tokens, same syntax tree",
         "New file with only the folded lines taken out: same tokens, same syntax tree"]
SAME_TREE = "The syntax tree is the same with and without these lines"


def _plain(notes):
    return all(PLAIN.fullmatch(n) and not TOOL.search(n) or n == "#" for n in notes)


def _above(lines, at):
    """The comment that fills the line right above a position, if there is one."""
    line = lines[at - 1].strip() if 0 < at <= len(lines) else ""
    return [line] if line.startswith("#") else []


def _notes(file, part):
    """Comments inside a part, before and after, and those right above it."""
    i, old, j, new = part
    if "comments" not in file:
        file["comments"] = python_comments(file["old_text"]) or {}, python_comments(file["new_text"]) or {}
    before, after = file["comments"]
    return ([before[x["no"]] for x in old if x["no"] in before], [after[x["no"]] for x in new if x["no"] in after],
            _above(file["old_text"], i) + _above(file["new_text"], j))


def fold_python(file):
    """Fold parts with the same tokens and tree, unless a comment in or above them could talk to a tool."""
    file["proven"] = []
    parts = [part for run in file["runs"] for part in open_parts(run)]
    for part in neutral_parts(file, python_form, parts):
        lines = part[1] + part[3]
        was, now, above = _notes(file, part)
        if was != now and any(map(TOOL.search, was + now)):
            suspect(lines, "This comment may be an instruction to a tool, not just text")
        elif _plain(was + now + above):
            file["proven"].append(part)
            if was == now:
                fold(lines, "format", "Same Python code, other layout", [*PROOF, "Comments in these lines are unchanged"])
            else:
                fold(lines, "comment", "Only plain comments differ", [*PROOF, "Every comment here reads like a sentence, before and after"])
        elif was == now:
            glance(lines, "space", "Python layout next to a comment that a tool may read",
                   ["Same tokens, same syntax tree", "Not checked: whether a tool cares where that comment stands"])
        else:
            glance(lines, "remark", "Python comments", ["Same tokens, same syntax tree", "Not checked: whether a tool reads these comments"])
    parts = [part for run in file["runs"] for part in open_parts(run)]
    for part in neutral_parts(file, tree_form, parts):
        _respelled(file, part, "respelled", "Quotes, brackets, commas or line breaks", [SAME_TREE])


def _respelled(file, part, rule, reason, checks, rename=None):
    was, now, _ = _notes(file, part)
    was = [rename(n) for n in was] if rename else was
    if was != now and any(map(TOOL.search, was + now)):
        suspect(part[1] + part[3], "This comment may be an instruction to a tool, not just text")
    else:
        also = "" if was == now else ", and comments"
        glance(part[1] + part[3], rule, reason + also, checks)


def glance_renamed(file, rename, names, checks):
    """Lines where a rename and a new layout came together."""
    parts = [part for run in file["runs"] for part in open_parts(run)]
    for part in neutral_parts(file, tree_form, parts, rename=rename):
        _respelled(file, part, "rename", f"{names}, in a new layout", [*checks, "Same syntax tree once the name is swapped"], rename)


def _blank_parts(run):
    """Every unclaimed group of blank lines in a run."""
    for side, at, other in (("old", run["old_at"], run["new_at"]), ("new", run["new_at"], run["old_at"])):
        group = []
        for k, x in enumerate([*run[side], None]):
            if x and x["state"] == "read" and not x["text"].strip(" \t\r"):
                group.append(x)
            elif group:
                start = at + k - len(group)
                yield (start, group, other, []) if side == "old" else (other, [], start, group)
                group = []


def fold_blank_python(files):
    """Blank lines come last, because moved code usually takes its blank lines along."""
    for file in files:
        if ext(file) not in (".py", ".pyi") or file["old_text"] is None:
            continue
        parts = [part for run in file["runs"] for part in _blank_parts(run)]
        for part in neutral_parts(file, python_form, parts, tuple(file.get("proven", ()))):
            if _plain(_notes(file, part)[2]):
                file.setdefault("proven", []).append(part)
                fold(part[1] + part[3], "format", "Blank lines", PROOF)
            else:
                glance(part[1] + part[3], "space", "Blank lines next to a comment that a tool may read", ["Same tokens, same syntax tree"])
