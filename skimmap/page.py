# Author: Minakus
"""Write the result as one HTML file that needs nothing else."""
import hashlib
import os
import re
from html import escape
from itertools import groupby

from .model import RULES, UNPROVEN, lines_of
from .rows import code_html, line_html, prose, text

HOME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.html")
OURS = b'<meta name="generator" content="skimmap">'


def _strip(result):
    """Every changed line as a slice of one band, with a numbered pin per stop."""
    number = {id(x): s["number"] for s in result["stops"] for x in s["lines"]}
    total, at, bars, spots = max(result["total"], 1), 0, [], {}
    for (_, state), group in groupby(lines_of(result["files"]), key=lambda x: (id(x["file"]), x["state"])):
        group = list(group)
        for k, x in enumerate(group):
            if id(x) in number:
                spots.setdefault(number[id(x)], (at + k) / total)
        kind = {"folded": "fog", "read": "ink", "suspect": "sus"}[state]
        wide = max(len(group) / total * 1000, 4 if kind == "sus" else 1.5)
        bars.append((state != "folded", f'<rect class="{kind}" x="{at / total * 1000:.2f}" y="0" height="26" width="{wide:.2f}"/>'))
        at += len(group)
    pins, last = [], -1.0
    for n, where in sorted(spots.items(), key=lambda s: s[1]):
        if where - last >= 0.026:
            odd = " sus" if result["stops"][n - 1]["kind"] == 1 else ""
            pins.append(f'<a class="pin disc{odd}" href="#stop-{n}" style="left:{where * 100:.2f}%">{n}</a>')
            last = where
    shapes = "".join(b for _, b in sorted(bars, key=lambda b: b[0]))  # visible lines are drawn on top
    return f'<svg viewBox="0 0 1000 26" preserveAspectRatio="none" aria-hidden="true">{shapes}</svg>' + "".join(pins)


def _stops(result, kinds, fold_ids):
    out = []
    for kind, group in groupby(result["stops"], key=lambda s: s["kind"]):
        group = list(group)
        size = sum(len(s["lines"]) for s in group)
        out.append(f"<h2>{kinds[kind]}<small>{size:,} line{'s' * (size != 1)}</small></h2>")
        for s in group:
            path = s["file"]["new"] or s["file"]["old"]
            spot = text(path) + (f":{s['no']}" if s["no"] else "")
            where = f" <span>in {text(s['where'])}</span>" if s["where"] else ""
            if s["lines"] and s["file"]["old"] and s["file"]["new"] and s["file"]["old"] != path:
                where += f" <span>(was {text(s['file']['old'])})</span>"
            why = s["why"][:1].upper() + s["why"][1:]
            code = f'<div class="code">{code_html(s["rows"], fold_ids)}</div>' if s["rows"] else ""
            odd = " sus" if kind == 1 else ""
            out.append(f'<article class="stop" id="stop-{s["number"]}" tabindex="-1"><span class="disc{odd}">{s["number"]}</span>'
                       f'<label><input type="checkbox"> Read</label><h3>{spot}{where}</h3><p class="why">{prose(why)}</p>{code}</article>')
    return "\n".join(out) or "<h2>No line needs your eyes</h2>"


def _merge(folds):
    """Folds with the same reason and checks are one entry. Returns (entries, fold id -> anchor)."""
    entries, ids = {}, {}
    for fold in sorted(folds, key=lambda f: list(RULES).index(f["rule"])):
        key = (fold["rule"], fold["reason"], tuple(fold["checks"]))
        entry = entries.setdefault(key, {"lines": [], "id": f"fold-{len(entries) + 1}"})
        entry["lines"] += fold["lines"]
        ids[id(fold)] = entry["id"]
    return entries, ids


def _ledger(entries):
    if not entries:
        return "<h2>Nothing was folded</h2>"
    out = ["<h2>Folded lines</h2><p>Open an entry to see why it was folded, what was checked, and every line in it.</p>"]
    for rule, group in groupby(entries.items(), key=lambda e: e[0][0]):
        group = list(group)
        size = sum(len(e["lines"]) for _, e in group)
        basis = "by convention, content not checked" if rule in UNPROVEN else "checked"
        out.append(f"<h3>{RULES[rule]}<small>{size:,} line{'s' * (size != 1)}, {basis}</small></h3>")
        for (_, reason, checks), entry in group:
            body = ""
            for file, lines in groupby(entry["lines"], key=lambda x: (x["file"]["old"] if x["side"] == "-" else x["file"]["new"])):
                rows = "".join(line_html(x["side"], x["no"] if x["side"] == "-" else "", x["no"] if x["side"] == "+" else "",
                                     text(x["text"].rstrip("\r")), x) for x in lines)
                body += f'<div class="file">{text(file)}</div><div class="code">{rows}</div>'
            n = len(entry["lines"])
            out.append(f'<details id="{entry["id"]}"><summary>{prose(reason)}<small>{n:,} line{"s" * (n != 1)}</small></summary>'
                       f"<ul>{''.join(f'<li>{prose(c)}</li>' for c in checks)}</ul>{body}</details>")
    return "\n".join(out)


def _intro(result):
    n, stops = result["count"]["folded"], len(result["stops"])
    out = [f"<p>{stops:,} stop{'s' * (stops != 1)}, in the order worth reading. "
           f"{n:,} line{'s are' if n != 1 else ' is'} folded; each fold gives its reason, and all of them are listed at the end. "
           "Keys: <code>j</code> next, <code>k</code> back, <code>x</code> mark as read.</p>"]
    if result["blind"]:
        out.append(f'<p class="warn">{len(result["blind"])} file(s) could not be read in full, so almost nothing in them was folded. '
                   "Run skimmap inside the repository the diff came from.</p>")
    elif result["tree"] is None:
        out.append('<p class="warn">The files outside this diff could not be checked, so renames and moves between files stay visible.</p>')
    else:
        source = f"revision <code>{text(result['tree'])}</code>" if result["tree"] else "your working copy"
        out.append(f"<p>Files outside this diff were read from {source}.</p>")
    return "".join(out)


def render(result, title, kinds):
    entries, ids = _merge(result["folds"])
    parts = {"title": escape(title), "intro": _intro(result), "strip": _strip(result),
             "stops": _stops(result, kinds, ids), "ledger": _ledger(entries)}
    parts["key"] = hashlib.sha256(parts["stops"].encode()).hexdigest()[:16]
    with open(HOME, encoding="utf-8") as handle:
        return re.sub(r"%%(\w+)%%", lambda m: parts[m[1]], handle.read())


def write_page(result, path, title, kinds):
    """Write the page, but never over a file that skimmap did not make."""
    if os.path.exists(path):
        with open(path, "rb") as handle:
            if OURS not in handle.read(600):
                raise ValueError(f"{path} exists and is not a skimmap page; choose another name with -o")
    page = render(result, title, kinds)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(page)
