# Author: Minakus
"""HTML for single diff lines. Everything that comes from the diff passes through text()."""
import re
from collections import Counter
from difflib import SequenceMatcher
from html import escape
from itertools import groupby
from os.path import commonprefix
from zlib import crc32

from .classify import HIDDEN

WORDS = re.compile(r"\w+|\s+|.", re.S)
STEPS = re.compile(r"[^;,{}()]*[;,{}()]+|.+", re.S)
LONG = 400  # words. A longer line, such as minified code, is compared in blocks first, and its equal parts are shortened
KEEP = 120  # characters that stay visible at both ends of a shortened part
EFFORT = 1_000_000  # shortcut: pairs of equal pieces to look at; beyond that the whole stretch is marked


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


def _same(raw):
    """Text that did not change. From a very long stretch only both ends are shown, and the page says so."""
    left_out = len(raw) - 2 * KEEP
    if left_out < 1000 or HIDDEN.search(raw):
        return text(raw)
    return f'{text(raw[:KEEP])}<span class="cut">{left_out:,} characters that did not change</span>{text(raw[-KEEP:])}'


def _compare(a, b):
    """Two lists of words or steps as (equal, old text, new text) stretches. Only one stretch when little is shared."""
    count, match = Counter(b), SequenceMatcher(None, a, b, autojunk=False)
    if sum(count[x] for x in a) > EFFORT or match.ratio() < 0.5:
        return [(False, "".join(a), "".join(b))]
    return [(op == "equal", "".join(a[i:j]), "".join(b[k:m])) for op, i, j, k, m in match.get_opcodes()]


def _blocks(line):
    """Pieces of some hundred characters. The text alone decides where they end, so an insertion moves no other end."""
    out = [""]
    for step in STEPS.findall(line):
        out[-1] += step
        out += [""] if crc32(step.encode("utf-8", "surrogateescape")) % 32 == 0 else []
    return out


def _compare_long(old, new, cuts=(_blocks, STEPS.findall, WORDS.findall)):
    """The same for long lines: block by block, then in smaller steps where blocks differ, then word by word."""
    a, b = cuts[0](old), cuts[0](new)
    head = len(commonprefix([a, b]))
    tail = len(commonprefix([a[head:][::-1], b[head:][::-1]]))
    start, end = "".join(a[:head]), "".join(a[len(a) - tail:])
    inner = _compare(a[head:len(a) - tail], b[head:len(b) - tail])
    if cuts[1:]:
        inner = [p for part in inner for p in ([part] if part[0] else _compare_long(*part[1:], cuts[1:]))]
    return [(True, start, start), *inner, (True, end, end)]


def _marked(old, new):
    """The two versions of a line with the differing words marked, or plain when little is shared."""
    if old != new and old.rstrip(" \t\r") == new.rstrip(" \t\r"):
        return [text(x.rstrip(" \t\r")) + _tail(x) for x in (old, new)]
    old, new = old.rstrip("\r"), new.rstrip("\r")
    words = [WORDS.findall(t) for t in (old, new)]
    parts = _compare(*words) if max(map(len, words)) <= LONG else _compare_long(old, new)
    shared = sum(len(was) for same, was, _ in parts if same)
    if not shared or max(map(len, words)) > LONG and 4 * shared < len(old) + len(new):
        return text(old), text(new)
    out = ["", ""]
    for same, group in groupby(parts, key=lambda p: p[0]):
        for k, piece in enumerate(map("".join, list(zip(*group))[1:])):
            out[k] += _same(piece) if same else f"<mark>{text(piece)}</mark>" if piece else ""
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
        html = [(_same if sign == " " else text)(r["text"].rstrip("\r")) for r in group]
        minus = [k for k, r in enumerate(group) if r["sign"] == "-"]
        plus = [k for k, r in enumerate(group) if r["sign"] == "+"]
        if len(minus) == len(plus):
            for a, b in zip(minus, plus):
                html[a], html[b] = _marked(group[a]["text"], group[b]["text"])
        out += [line_html(r["sign"], r["old"], r["new"], h, r["line"]) for r, h in zip(group, html)]
    return "".join(out)
