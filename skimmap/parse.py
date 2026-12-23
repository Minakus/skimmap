# Author: Minakus
"""Turn `git diff` output into plain dicts: files -> runs -> lines.

A run is one unbroken block of removed and added lines. Every changed line ends up in exactly one
of three states: "read", "suspect" or "folded". They all start as "read".
"""
import re

HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
ESCAPE = re.compile(rb'\\([0-7]{3}|.)', re.S)
LETTERS = {b"n": b"\n", b"t": b"\t", b"r": b"\r", b"a": b"\a", b"b": b"\b", b"f": b"\f", b"v": b"\v"}


def decode(data):
    """Accept what shells do to a pipe: a BOM, UTF-16, or CRLF added to every line."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        data = data.decode("utf-16", "replace").encode("utf-8", "replace")
    if data[:3] == b"\xef\xbb\xbf":
        data = data[3:]
    rows = data.decode("utf-8", "surrogateescape").split("\n")
    heads = [r for r in rows if r.startswith("diff --git ")]
    if heads and all(r.endswith("\r") for r in heads):
        rows = [r[:-1] if r.endswith("\r") else r for r in rows]
    return rows


def _path(raw):
    """Undo git's quoting and drop the a/ or b/ prefix."""
    raw = raw.rstrip("\t\r")
    if raw.startswith('"') and raw.endswith('"'):
        data = raw[1:-1].encode("utf-8", "surrogateescape")
        data = ESCAPE.sub(lambda m: bytes([int(m[1], 8) & 255]) if len(m[1]) == 3
                          else LETTERS.get(m[1], m[1]), data)
        raw = data.decode("utf-8", "surrogateescape")
    return None if raw == "/dev/null" else re.sub(r"^[a-z]/", "", raw)


def _new_file(head):
    half = head[len("diff --git "):].rstrip("\r")
    middle = len(half) // 2  # "a/x b/x": both halves are equal unless the file was renamed
    name = _path(half[:middle]) if half[2:middle] == half[middle + 3:] else None
    return {"old": name, "new": name, "old_text": None, "new_text": None, "runs": [], "context": {},
            "notes": [], "opaque": False, "old_blob": None}


def parse(data):
    """Return the list of files. Raises ValueError when the input is not a plain git diff."""
    rows, files, file, at = decode(data), [], None, 0
    if any("\x1b[" in r for r in rows if r.lstrip("\x1b[0123456789;m").startswith("diff --git ")):
        raise ValueError("this diff contains colour codes; use `git diff --no-color`")
    while at < len(rows):
        row = rows[at]
        at += 1
        if row.startswith("diff --git "):
            file = _new_file(row)
            files.append(file)
        elif row.startswith(("diff --cc ", "diff --combined ")):
            raise ValueError("this is a combined merge diff; compare two commits instead, "
                             "for example main...HEAD")
        elif row.startswith("Submodule "):  # diff.submodule=log prints this instead of a diff
            file = _new_file("diff --git a/- b/-")
            file.update(old=row.split()[1], new=row.split()[1], opaque=True, notes=[row.strip()])
            files.append(file)
        elif file is None:
            continue
        elif row.startswith("@@ "):
            at = _hunk(file, rows, at - 1)
        else:
            _header(file, row.rstrip("\r"))
    for file in files:
        if not file["old"] and not file["new"]:
            raise ValueError("the diff is cut off or damaged: a file has no name")
        if not file["runs"] and not file["notes"]:
            file["notes"].append("empty file added" if not file["old"] else "empty file removed" if not file["new"] else
                                 "listed by git without a visible change")
    if not files and any(r.strip() for r in rows):
        raise ValueError("no `diff --git` header found; is this the output of `git diff`?")
    return files


def _header(file, row):
    word, _, rest = row.partition(" ")
    if word == "---":
        file["old"] = _path(rest)
    elif word == "+++":
        file["new"] = _path(rest)
    elif row.startswith("new file mode"):
        file["old"] = None
        file["mode"] = row[-6:]
    elif row.startswith("deleted file mode"):
        file["new"] = None
        file["mode"] = row[-6:]
    elif row.startswith(("rename from ", "copy from ")):
        file["old"] = _path("a/" + row.split(" ", 2)[2]) if '"' not in row else _path(row.split(" ", 2)[2])
        file["copied"] = word == "copy"
    elif row.startswith(("rename to ", "copy to ")):
        file["new"] = _path("b/" + row.split(" ", 2)[2]) if '"' not in row else _path(row.split(" ", 2)[2])
        verb = "copied" if word == "copy" else "renamed"
        file["notes"].append(f"{verb} from {file['old']} to {file['new']}")
    elif row.startswith("old mode"):
        file["old_mode"] = row[-6:]
    elif row.startswith("new mode"):
        file["notes"].append(f"file mode changed from {file.get('old_mode')} to {row[-6:]}")
    elif word == "index":
        file["old_blob"] = rest.split("..")[0]
        file["mode"] = rest[-6:] if " " in rest else file.get("mode", "")
    elif row.startswith(("Binary files ", "GIT binary patch")):
        file["opaque"] = True
        file["notes"].append("git shows this file as binary, so its content is not in the diff")
    if file.get("mode") in ("120000", "160000") and not file["opaque"]:
        file["opaque"] = True
        file["notes"].append("symbolic link" if file["mode"] == "120000" else "submodule pointer")


def _hunk(file, rows, at):
    found = HUNK.match(rows[at])
    if not found:
        raise ValueError(f"broken hunk header on input line {at + 1}: {rows[at][:60]}")
    old, new = int(found[1]), int(found[3])
    left, right = int(found[2] or 1), int(found[4] or 1)
    old, new = old + (left == 0), new + (right == 0)  # git counts "after line N" for empty sides
    run, last = None, None
    while left > 0 or right > 0:
        at += 1
        row = rows[at] if at < len(rows) else None
        sign = row[:1] if row else " " if row == "" and at < len(rows) - 1 else None
        if sign == "\\":
            last["no_newline"] = True
            continue
        if sign not in (" ", "-", "+") or (sign != "+" and left < 1) or (sign != "-" and right < 1):
            raise ValueError(f"the diff is cut off or damaged near input line {at + 1}")
        if sign == " ":
            file["context"][new] = (old, row[1:])
            run, last = None, {}
        else:
            if run is None:
                run = {"file": file, "old_at": old - 1, "new_at": new - 1, "old": [], "new": []}
                file["runs"].append(run)
            last = {"side": sign, "no": old if sign == "-" else new, "text": row[1:], "file": file,
                    "state": "read", "why": None, "fold": None, "run": run}
            run["old" if sign == "-" else "new"].append(last)
        old, left = old + (sign != "+"), left - (sign != "+")
        new, right = new + (sign != "-"), right - (sign != "-")
    if at + 1 < len(rows) and rows[at + 1].startswith("\\"):
        last["no_newline"] = True
        at += 1
    return at + 1
