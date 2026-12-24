# Author: Minakus
"""Group the visible lines into stops and put the stops in reading order."""
import re
from difflib import SequenceMatcher

from .model import lines_of, row, texts

DEFINE = re.compile(r"^\s*(?:(?:export|default|public|private|protected|static|abstract|final|async|pub)\s+)*"
                    r"(?:def|class|function\s*\*?|func(?:\s+\([^)]*\))?|interface|type|struct|enum|fn)\s+([A-Za-z_$][\w$]*)")
BRANCH = re.compile(r"\b(?:if|elif|else|while|for|until|switch|case|match|when|unless|try|catch|except|finally|return"
                    r"|raise|throw|assert|break|continue|and|or|not)\b|&&|\|\||[<>!=]=|[<>]|\?\?")
TEST = re.compile(r"(^|/)(tests?|spec|__tests__|testdata|fixtures)/|(^|/)test_|[._-](test|spec)\.\w+$|_test\.\w+$")
DOC = re.compile(r"\.(md|rst|txt|adoc)$|(^|/)(LICENSE|CHANGELOG)", re.I)
NEAR = 3  # unchanged lines shown around a stop, as in git
KINDS = {1: "Suspect", 2: "Likely to change behaviour", 3: "Uses something that changed", 4: "Other changes", 5: "Tests and text"}


def _context(file, first, last):
    return [row(" ", file["context"][n][1], file["context"][n][0], n)
            for n in range(first, last + 1) if n in file["context"]]


def _rows(file, runs):
    """Diff rows for some neighbouring runs. Lines not shown here become one row that points at their entry."""
    rows, at = _context(file, runs[0]["new_at"] - NEAR + 1, runs[0]["new_at"]), None
    for run in runs:
        rows += _context(file, at, run["new_at"]) if at else []
        links = {}
        for x in run["old"] + run["new"]:
            if x["state"] in ("folded", "glance") or x.get("moved"):
                fold = x["fold"] or next(y["fold"] for side in x["moved"] for y in side if y["fold"])
                key = fold["state"], fold["reason"]
                if key not in links:
                    links[key] = {"sign": "~", "fold": fold, "count": 0, "line": None}
                    rows.append(links[key])
                links[key]["count"] += x["state"] == "glance" or x["state"] == "folded"
            else:
                rows.append(row(x["side"], x["text"], x["no"] if x["side"] == "-" else None,
                                 x["no"] if x["side"] == "+" else None, x))
        at = run["new_at"] + len(run["new"]) + 1
    return rows + _context(file, at, at + NEAR - 1)


def _moved_rows(old, new):
    """Compare a moved block with itself, so that only the edit stands out."""
    rows, last = [], 0
    for group in SequenceMatcher(None, texts(old), texts(new), autojunk=False).get_grouped_opcodes(NEAR):
        for op, a, b, c, d in group:
            if op == "equal":
                rows += [row(" ", new[c + k]["text"], old[a + k]["no"], new[c + k]["no"]) for k in range(b - a)]
            else:
                rows += [row("-", x["text"], x["no"], None, x) for x in old[a:b]]
                rows += [row("+", x["text"], None, x["no"], x) for x in new[c:d]]
    return rows


def _reason(file, lines):
    """Return (kind, why) for lines that no rule objected to."""
    was, now = ([x["text"] for x in lines if x["side"] == side] for side in "-+")
    path = file["new"] or file["old"]
    if TEST.search(path):
        return 5, "test"
    if DOC.search(path):
        return 5, "documentation"
    defs = [[m[1] for m in map(DEFINE.match, side) if m] for side in (was, now)]
    lost = [n for n in defs[0] if n not in defs[1]]
    if lost:
        return 2, f"removes or replaces `{lost[0]}`"
    if defs[0]:
        return 2, f"changes the definition of `{defs[0][0]}`"
    if not now:
        return 2, "only removes code"
    if was and any(map(BRANCH.search, was + now)):
        return 2, "changes a condition, a loop or an exit"
    fresh = DEFINE.match(next((t for t in now if t.strip()), ""))
    if not was and file["old"] and not fresh and any(map(BRANCH.search, now)):
        return 2, "adds a condition, a loop or an exit to existing code"
    return 4, "changes existing code" if was else "new code" if file["old"] else "new file"


def _groups(file):
    """Neighbouring runs that a reader would look at together."""
    groups = []
    for run in file["runs"]:
        seen = [x for x in run["old"] + run["new"] if x["state"] in ("read", "suspect") and not x.get("moved")]
        if not seen:
            continue
        odd = any(x["state"] == "suspect" for x in seen)
        if groups and groups[-1][2] == odd and run["new_at"] - groups[-1][0][-1]["new_at"] - len(groups[-1][0][-1]["new"]) <= 2 * NEAR:
            groups[-1][0].append(run)
            groups[-1][1].extend(seen)
        else:
            groups.append(([run], seen, odd))
    return groups


def _where(stop):
    """The definition a stop is in, found by walking up to a less indented one."""
    line = stop["lines"][-1] if stop["lines"] else None
    text = line and stop["file"]["old_text" if line["side"] == "-" else "new_text"]
    if not text:
        return ""
    depth = len(line["text"]) - len(line["text"].lstrip())
    for above in reversed(text[:line["no"] - 1]):
        found = DEFINE.match(above)
        if found and len(above) - len(above.lstrip()) < depth:
            return found[1]
    return ""


def _told_once(whys):
    """All reasons in one text. When many end in the same doubt, the first one speaks for them."""
    groups = {}
    for why in dict.fromkeys(whys):
        groups.setdefault(why.rpartition(", but ")[2], []).append(why)
    return "; ".join(g[0] + (f" (and {len(g) - 1} more like this)" if g[1:] else "") for g in groups.values())


def make_stops(files):
    """Return the stops in reading order. Every read or suspect line is in exactly one of them."""
    stops = []
    moved = {id(x["moved"][1]): x["moved"] for x in lines_of(files) if x.get("moved")}
    for at, file in enumerate(files):
        for runs, seen, odd in _groups(file):
            kind, why = (1, None) if odd else _reason(file, seen)
            if odd:
                why = _told_once(x["why"] for x in seen if x["why"])
            stops.append({"file": file, "at": at, "no": seen[-1]["no"] if seen[-1]["side"] == "-" else
                          next(x["no"] for x in seen if x["side"] == "+"), "kind": kind, "why": why,
                          "rows": _rows(file, runs), "lines": seen})
        for old, new in moved.values():
            if new[0]["file"] is file:
                seen = [x for x in old + new if x.get("moved")]
                stops.append({"file": file, "at": at, "no": next((x["no"] for x in seen if x["side"] == "+"), new[0]["no"]),
                              "kind": 1, "why": seen[0]["why"], "rows": _moved_rows(old, new), "lines": seen})
        if file["notes"] and (not any(s["file"] is file for s in stops) or not file["opaque"] and any("mode" in n for n in file["notes"])):
            stops.append({"file": file, "at": at, "no": 0, "kind": 1 if file["opaque"] else 2 if "mode" in " ".join(file["notes"]) else 4,
                          "why": "; ".join(file["notes"]), "rows": [], "lines": []})
    _callers(stops)
    stops.sort(key=lambda s: (s["kind"], s["at"], s["no"]))
    for number, stop in enumerate(stops, 1):
        stop["number"] = number
        stop["where"] = _where(stop)
    shown = [id(r["line"]) for s in stops for r in s["rows"] if r["line"]]
    wanted = {id(x) for f in files for r in f["runs"] for x in r["old"] + r["new"] if x["state"] in ("read", "suspect")}
    if len(shown) != len(set(shown)) or set(shown) != wanted:
        raise AssertionError(f"{len(wanted)} lines need reading but the stops show {len(set(shown))}")
    return stops


def _callers(stops):
    """Lift plain changes that use a definition changed at an earlier stop."""
    names = {m[1] for s in stops if s["kind"] <= 2 for x in s["lines"] for m in [DEFINE.match(x["text"])] if m}
    for stop in stops:
        if stop["kind"] == 4 and names:
            used = names & {w for x in stop["lines"] for w in re.findall(r"[A-Za-z_$][\w$]*", x["text"])}
            if used:
                stop["kind"], stop["why"] = 3, f"uses `{sorted(used)[0]}`, whose definition changed"
