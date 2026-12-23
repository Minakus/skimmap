# Author: Minakus
"""Python layout and comments: which proven parts may be folded, and which only get a summary."""
import re

from .model import ext, fold, glance, open_parts, suspect
from .neutral import PLAIN, TOOL, neutral_parts, python_comments, python_form, tree_form

PROOF = ["Old file with only the folded lines put in: same tokens, same syntax tree",
         "New file with only the folded lines taken out: same tokens, same syntax tree"]
ENCODING = re.compile(r"[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)")
SAME_TREE = "The syntax tree is the same with and without these lines"


def _plain(notes):
    """Do all comments read like sentences? A bare # counts only next to a sentence."""
    said = [n for n in notes if n != "#"]
    return all(PLAIN.fullmatch(n) and not TOOL.search(n) for n in said) and (bool(said) or not notes)


def _around(lines, start, end):
    """The comment lines that touch lines[start:end] without a gap: they may form one block with it."""
    up, down = start, end
    while up > 0 and lines[up - 1].lstrip().startswith("#"):
        up -= 1
    while down < len(lines) and lines[down].lstrip().startswith("#"):
        down += 1
    return [x.strip() for x in lines[up:start] + lines[end:down]]


def _notes(file, part):
    """Comments inside a part, before and after, and those that touch it from outside."""
    i, old, j, new = part
    if "comments" not in file:
        file["comments"] = python_comments(file["old_text"]) or {}, python_comments(file["new_text"]) or {}
    before, after = file["comments"]
    return ([before[x["no"]] for x in old if x["no"] in before], [after[x["no"]] for x in new if x["no"] in after],
            _around(file["old_text"], i, i + len(old)) + _around(file["new_text"], j, j + len(new)))


def _odd_encoding(lines):
    found = [ENCODING.match(x) for x in lines[:3]]
    return any(m and m[1].lower().replace("_", "-") not in ("utf-8", "utf8") for m in found)


def fold_python(file):
    """Fold parts with the same tokens and tree, unless a comment in or around them could talk to a tool."""
    file["proven"] = []
    if _odd_encoding(file["old_text"]) or _odd_encoding(file["new_text"]):
        return  # Python would read other characters than we do
    parts = [part for run in file["runs"] for part in open_parts(run)]
    same, plain = neutral_parts(file, python_form, parts), []
    for part in same:
        was, now, around = _notes(file, part)
        if was != now and any(map(TOOL.search, was + now)):
            suspect(part[1] + part[3], "This comment may be an instruction to a tool, not just text")
        elif _plain(was) and _plain(now) and _plain(around + was + now):
            plain.append(part)
        elif was == now:
            glance(part[1] + part[3], "space", "Python layout next to a comment that a tool may read",
                   ["Same tokens, same syntax tree", "Not checked: whether a tool cares where that comment stands"])
        else:
            glance(part[1] + part[3], "remark", "Python comments", ["Same tokens, same syntax tree", "Not checked: whether a tool reads these comments"])
    for part in neutral_parts(file, python_form, plain):  # again, because the proof must hold for these parts alone
        was, now, _ = _notes(file, part)
        file["proven"].append(part)
        if was == now:
            fold(part[1] + part[3], "format", "Same Python code, other layout", [*PROOF, "Comments in these lines are unchanged"])
        else:
            fold(part[1] + part[3], "comment", "Only plain comments differ", [*PROOF, "Every comment here reads like a sentence, before and after"])
    for part in plain:
        glance(part[1] + part[3], "space", "Python layout that belongs to other changed lines",
               ["Same tokens, same syntax tree, but only together with changed lines that are not in the skip pile"])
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
            if _plain(_notes(file, part)[2]) and not (_odd_encoding(file["old_text"]) or _odd_encoding(file["new_text"])):
                file.setdefault("proven", []).append(part)
                fold(part[1] + part[3], "format", "Blank lines", PROOF)
            else:
                glance(part[1] + part[3], "space", "Blank lines next to a comment that a tool may read", ["Same tokens, same syntax tree"])
