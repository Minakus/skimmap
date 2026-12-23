# Author: Minakus
"""Change one word in a change that needs no reading. The changed line must come back in full."""
import random
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from helpers import change, lines, start, write
from planted_cases import HONEST

ROUNDS = 40
SWAPS = {"<=": "<", ">=": ">", "+": "-", "*": "/", "0": "1", "1": "2", "and": "or", "return": "yield", "if": "while",
         "true": "false", "True": "False", "min": "max", "(": "((", "items": "rows", "2": "3", "/": "*", ",": ", 0,"}
FULL = [c for c in HONEST if c[0] in ("moved", "rename", "format") and c[4] == 1.0]


def one_edit(rng, text, spots):
    """Swap one token on one of the given lines. Returns (new text, line number) or None."""
    rows = text.split("\n")
    no = rng.choice(spots)
    found = [m for m in re.finditer(r"\w+|<=|>=|[^\w\s]", rows[no - 1])]
    if not found:
        return None
    token = rng.choice(found)
    fresh = SWAPS.get(token[0], token[0] + "_" if token[0].isidentifier() else token[0] * 2)
    rows[no - 1] = rows[no - 1][:token.start()] + fresh + rows[no - 1][token.end():]
    return "\n".join(rows), no


@pytest.mark.parametrize("case", FULL, ids=[f"{c[0]}: {c[1]}" for c in FULL])
def test_one_changed_word_is_shown_in_full(tmp_path, case):
    _, _, before, after, _ = case
    rng = random.Random(7)
    plans = [rng.random() for _ in range(ROUNDS)]

    def work(k):
        folder = tmp_path / str(k)
        folder.mkdir()
        start(folder, before)
        bad, tried, spots = [], 0, {}
        for x in lines(change(folder, after)):
            if x["state"] in ("glance", "folded") and x["side"] == "+" and x["text"].strip():
                spots.setdefault(x["file"]["new"], []).append(x["no"])
        for seed in plans[k::4]:
            local = random.Random(seed)
            name = local.choice(sorted(spots))
            made = one_edit(local, after[name], spots[name])
            if made and made[0] != after[name]:
                tried += 1
                result = change(folder, {name: made[0]})
                hit = [x for x in lines(result) if x["side"] == "+" and x["file"]["new"] == name and x["no"] == made[1]]
                if hit and hit[0]["state"] in ("glance", "folded"):
                    bad.append((hit[0]["text"], hit[0]["fold"]["reason"]))
                write(folder, {name: after[name]})
        return bad, tried

    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(work, range(4)))
    assert sum(t for _, t in done) >= ROUNDS * 3 // 4
    assert [b for bad, _ in done for b in bad] == []
