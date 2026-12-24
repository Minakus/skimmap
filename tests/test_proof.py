# Author: Minakus
"""Check the word "proved" from outside: compile the files instead of trusting the syntax trees that skimmap compares.

The subject is skimmap's own source. Each round makes many small edits in one diff: some only touch the layout, some change
the program. No line of the second kind may end up in the lines to skip.
"""
import ast
import json
import random
import re
import warnings
from pathlib import Path
from types import CodeType

import pytest
from helpers import change, compare, folded, lines, shown, start
from skimmap import neutral

SOURCES = sorted((Path(__file__).parents[1] / "skimmap").glob("*.py"))
WORDS = ["a new line of plain words", "this part does the hard work", "see the notes above for more"]


def tree(rows):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            text = "\n".join(r[0] for r in rows) + "\n"
            compile(text, "f", "exec")
            return ast.dump(ast.parse(text))
    except (SyntaxError, ValueError):
        return None


def meaning(code):
    """Everything in a code object that running it can depend on, without line numbers."""
    return (code.co_code, code.co_names, code.co_varnames, code.co_freevars, code.co_exceptiontable,
            [meaning(c) if isinstance(c, CodeType) else sorted(map(repr, c)) if isinstance(c, frozenset) else repr(c) for c in code.co_consts])


def compiled(rows):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return meaning(compile("\n".join(rows) + "\n", "f", "exec"))


def layout(rng, rows, k):
    text = rows[k][0]
    pick = rng.randrange(5)
    if pick == 0:
        return rows[:k] + [["", False]] + rows[k:]
    if pick == 1:
        return rows[:k] + [[re.match(r" *", text)[0] + "# " + rng.choice(WORDS), False]] + rows[k:]
    if pick == 2:
        return rows[:k] + [[text + "  ", False]] + rows[k + 1:]
    return rows[:k] + [[re.sub(r"(?<=[(,])(?=\S)", " ", text, count=rng.randint(1, 3)), False]] + rows[k + 1:]


def meaningful(rng, rows, k):
    text = rows[k][0]
    pick = rng.randrange(6)
    if pick == 0 and len(text) > 4:
        return rows[:k] + [[text[4:] if text.startswith("    ") else "    " + text, True]] + rows[k + 1:]
    if pick == 1:
        return rows[:k] + rows[k + 1:]
    if pick == 2:
        return rows[:k] + [["", True]] + rows[k:]  # only counts inside a string, see below
    spots = list(re.finditer(r"==|<=|\+|\b(?:and|or|not|None|True|0|1|2|in)\b|(?<=[\"'])\w", text))
    if not spots:
        return rows
    spot = rng.choice(spots)
    fresh = {"==": "!=", "<=": "<", "+": "-", "and": "or", "or": "and", "None": "0", "True": "False", "0": "3", "1": "4", "2": "5", "in": "not in", "not": ""}
    return rows[:k] + [[text[:spot.start()] + fresh.get(spot[0], " " + spot[0]) + text[spot.end():], True]] + rows[k + 1:]


@pytest.mark.parametrize("seed", range(6))
def test_no_change_in_meaning_is_skipped(tmp_path, seed):
    rng, before, after, marks, skipped = random.Random(seed), {}, {}, 0, 0
    for path in SOURCES:
        rows = [[t, False] for t in path.read_text(encoding="utf-8").split("\n")[:-1]]
        before[path.name], now = "\n".join(r[0] for r in rows) + "\n", tree(rows)
        for _ in range(40):
            real = rng.random() < 0.4
            made = (meaningful if real else layout)(rng, rows, rng.randrange(len(rows)))
            form = tree(made)
            if form and (form != now) == real:
                rows, now, marks = made, form, marks + real
        after[path.name] = (rows, "\n".join(r[0] for r in rows) + "\n")
    start(tmp_path, before)
    result = change(tmp_path, {name: text for name, (_, text) in after.items()})
    assert marks > 60 and len(folded(result)) > 100
    for x in lines(result, "folded"):
        if x["side"] == "+":
            assert not after[x["file"]["new"]][0][x["no"] - 1][1], (x["file"]["new"], x["no"], x["text"])
    for file in result["files"]:
        claimed = [(x["side"], x["no"]) for _, a, _, b in file["proven"] for x in a + b]
        assert sorted(claimed) == sorted((x["side"], x["no"]) for r in file["runs"] for x in r["old"] + r["new"] if x["state"] == "folded")
        put_in = [(at, len(a), [x["text"] for x in b]) for at, a, _, b in file["proven"]]
        taken_out = [(at, len(b), [x["text"] for x in a]) for _, a, at, b in file["proven"]]
        for text, parts in ((file["old_text"], put_in), (file["new_text"], taken_out)):
            other = list(text)
            for at, size, fresh in sorted(parts, key=lambda p: p[:2], reverse=True):
                other[at:at + size] = fresh
            assert compiled(other) == compiled(text), file["new"]


@pytest.mark.parametrize("seed", range(4))
def test_json_that_reads_differently_is_never_skipped(tmp_path, seed):
    rng = random.Random(seed)
    data = {f"key{n}": rng.choice([n, str(n), [n, n + 1], {"a": n, "b": None}, n / 2]) for n in range(200)}
    old = json.dumps(data, indent=2)
    rows = [[t, False] for t in json.dumps(data, indent=2).split("\n")]
    for _ in range(40):
        k = rng.randrange(1, len(rows) - 1)
        rows[k] = [rows[k][0].replace(": ", ":  "), rows[k][1]] if rng.random() < 0.5 else [re.sub(r"(\d)(?=\D*$)", "7\\1", rows[k][0], count=1), True]
    new = "\n".join(r[0] for r in rows)
    json.loads(new)
    start(tmp_path, {"data.json": old + "\n"})
    result = change(tmp_path, {"data.json": new + "\n"})
    plain = old.split("\n")
    for x in lines(result, "folded"):
        if x["side"] == "+" and rows[x["no"] - 1][1]:
            assert rows[x["no"] - 1][0].split() == plain[x["no"] - 1].split()
    assert folded(result)


def test_a_large_mechanical_rewrite_takes_few_parses(tmp_path, monkeypatch):
    def job(n):
        return f"def job_{n}(data, limit):\n    row = load_row(data, 'a{n}')\n    name = row['b']  # noqa\n    if limit > {n}:\n        name = 'none'\n    return name\n"

    body = "def load_row(data, key):\n    return data[key]\n\n\n" + "\n\n".join(map(job, range(300)))
    fresh = body.replace("load_row", "fetch_row").replace("'", '"').replace("limit > 77:", "limit >= 77:")
    calls, dump = [], neutral.ast.dump
    monkeypatch.setattr(neutral.ast, "dump", lambda tree: calls.append(1) or dump(tree))
    result = compare(tmp_path, {"big.py": body}, {"big.py": fresh})
    assert shown(result) == ["    if limit > 77:", "    if limit >= 77:"] and len(calls) < 100  # it was 1,000 and more
