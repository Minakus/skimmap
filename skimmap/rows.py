# Author: Minakus
"""HTML for single diff lines. Everything that comes from the diff passes through text()."""
import re
from difflib import SequenceMatcher
from html import escape
from itertools import groupby

from .classify import HIDDEN


def text(raw):
    """Escape text for HTML and make characters visible that would otherwise not show."""
    raw = raw.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    parts, at = [], 0
    for found in HIDDEN.finditer(raw):
        parts += [escape(raw[at:found.start()]), f'<span class="hid">U+{ord(found[0]):04X}</span>']
        at = found.end()
    return "".join(parts) + escape(raw[at:])


def prose(raw):
    """Our own sentences: `x` becomes code."""
    return re.sub(r"`([^`]*)`", r"<code>\1</code>", text(raw))


def _tail(raw):
    """The space at the end of a line, spelled out."""
    end = raw[len(raw.rstrip(" \t\r")):]
    return "".join(f'<span class="hid">{ {" ": "space", chr(9): "tab", chr(13): "CR"}[c] }</span>' for c in end)


def _marked(old, new):
    """The two versions of a line with the differing words marked, or plain when little is shared."""
    if old != new and old.rstrip(" \t\r") == new.rstrip(" \t\r"):
        return [text(x.rstrip(" \t\r")) + _tail(x) for x in (old, new)]
    old, new = old.rstrip("\r"), new.rstrip("\r")
    split = [re.findall(r"\w+|\s+|.", t, re.S) for t in (old, new)]
    if max(map(len, split)) > 400:
        return text(old), text(new)
    match = SequenceMatcher(None, *split, autojunk=False)
    if match.ratio() < 0.5:
        return text(old), text(new)
    out = ["", ""]
    for op, a, b, c, d in match.get_opcodes():
        for k, piece in enumerate(("".join(split[0][a:b]), "".join(split[1][c:d]))):
            out[k] += text(piece) if op == "equal" else f"<mark>{text(piece)}</mark>" if piece else ""
    return out


def line_html(sign, old, new, html, last=None):
    kind = {"+": "add", "-": "del"}.get(sign, "")
    note = " <i>(no line break at the end of the file)</i>" if last and last.get("no_newline") else ""
    return (f'<span class="{kind}"><i class="o">{old or ""}</i><i>{new or ""}</i><i class="s">{sign}</i>'
            f"<b>{html}{note}</b></span>")


def code_html(rows, fold_ids):
    out = []
    for sign, group in groupby(rows, key=lambda r: "±" if r["sign"] in "+-" else r["sign"]):
        group = list(group)
        if sign == "~":
            links = []
            for row in group:
                n = row["count"]
                verb = "skipped" if row["fold"]["state"] == "folded" else "at a glance"
                links.append(f'<a class="fold" href="#{fold_ids[id(row["fold"])]}">{n} line{"s" * (n != 1)} {verb}: '
                             f'{prose(row["fold"]["reason"])}</a>')
            size = sum(row["count"] for row in group)
            out.append("".join(links) if len(links) < 4 else
                       f'<details class="fold"><summary>{size:,} lines that are not shown here, in {len(links)} parts</summary>{"".join(links)}</details>')
            continue
        html = [text(r["text"].rstrip("\r")) for r in group]
        minus = [k for k, r in enumerate(group) if r["sign"] == "-"]
        plus = [k for k, r in enumerate(group) if r["sign"] == "+"]
        if len(minus) == len(plus):
            for a, b in zip(minus, plus):
                html[a], html[b] = _marked(group[a]["text"], group[b]["text"])
        out += [line_html(r["sign"], r["old"], r["new"], h, r["line"]) for r, h in zip(group, html)]
    return "".join(out)
