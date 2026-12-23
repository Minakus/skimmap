# Author: Minakus
"""The four states of a changed line, and the only functions that may set them.

read     nobody looked at it for you, read it
suspect  read it first, `why` says what is odd
glance   probably mechanical: one summary line stands for the group, and it is always on the page
folded   proven by a parser: the program or the data is the same with and without it
"""
import os

PROVEN = {"format": "Same code or data, other layout", "comment": "Plain comments"}
LIKELY = {
    "moved": "Moved",
    "rename": "Renamed",
    "respelled": "Same Python syntax tree, other spelling",
    "space": "Space at the ends of lines, and blank lines",
    "remark": "Comments",
    "lock": "Lock files",
    "generated": "Generated files",
}


def ext(file):
    """The file extension, or "" when the old and new names disagree about it."""
    kinds = {os.path.splitext(p)[1].lower() for p in (file["old"], file["new"]) if p}
    return kinds.pop() if len(kinds) == 1 else ""


def _claim(lines, state, rule, reason, checks):
    lines = [x for x in lines if x["state"] == "read"]
    if lines:
        made = {"rule": rule, "reason": reason, "checks": checks, "lines": lines, "state": state}
        for line in lines:
            line["state"], line["fold"] = state, made


def fold(lines, rule, reason, checks):
    """Hide lines. Only neutral.py and pyfold.py may call this, after the proof."""
    _claim(lines, "folded", rule, reason, checks)


def glance(lines, rule, reason, checks):
    """Let one summary stand for lines. `checks` says what was compared, and what was not."""
    _claim(lines, "glance", rule, reason, checks)


def suspect(lines, why):
    for line in lines:
        if line["state"] == "read":
            line["state"], line["why"] = "suspect", why


def is_open(lines):
    return all(x["state"] == "read" for x in lines)


def open_parts(run):
    """What no rule has claimed yet in a run, as (old position, old lines, new position, new lines)."""
    old, new = run["old"], run["new"]
    if is_open(old + new):
        return [(run["old_at"], old, run["new_at"], new)]
    parts, start = [], None
    for k in range(len(old) + 1 if len(old) == len(new) else 0):
        free = k < len(old) and is_open([old[k], new[k]])
        if free and start is None:
            start = k
        elif not free and start is not None:
            parts.append((run["old_at"] + start, old[start:k], run["new_at"] + start, new[start:k]))
            start = None
    return parts


def lines_of(files):
    return [line for f in files for r in f["runs"] for line in r["old"] + r["new"]]


def splice(lines, parts):
    """Replace several (start, length, new lines) parts of a list at once."""
    out, at = [], 0
    for start, length, fresh in sorted(parts, key=lambda p: p[:2]):
        out += lines[at:start] + fresh
        at = start + length
    return out + lines[at:]


def texts(lines):
    return [line["text"] for line in lines]


def rebuild(file, old_text):
    """Set the full old and new text of a file, but only if the diff really applies to old_text."""
    lost = any(old_text[no - 1:no] != [text] for no, text in file["context"].values())
    if lost or any(old_text[r["old_at"]:r["old_at"] + len(r["old"])] != texts(r["old"]) for r in file["runs"]):
        return False
    file["old_text"] = old_text
    file["new_text"] = splice(old_text, [(r["old_at"], len(r["old"]), texts(r["new"])) for r in file["runs"]])
    return True


def row(sign, text, old=None, new=None, line=None):
    return {"sign": sign, "text": text, "old": old, "new": new, "line": line}
