# Author: Minakus
"""The promise: a bug hidden in a boring change is never folded. The honest twin of that change is."""
import pytest
from helpers import compare, folded, rules, visible
from honest_review import HONEST as EVERYDAY
from planted_cases import BUGS, HONEST
from planted_review import BUGS as MORE
from planted_review_moves import BUGS as MOVES
from planted_review_two import BUGS as ROUND_TWO

BUGS = BUGS + MORE + MOVES + ROUND_TWO
HONEST = HONEST + EVERYDAY


def names(cases):
    return [f"{c[0]}: {c[1]}" for c in cases]


@pytest.mark.parametrize("rule, hidden, before, after, must_show", BUGS, ids=names(BUGS))
def test_planted_bug_stays_visible(tmp_path, rule, hidden, before, after, must_show):
    result = compare(tmp_path, before, after)
    for text in must_show:
        assert any(text in x for x in visible(result)), f"{text!r} is not visible"
        assert not any(text in x for x in folded(result)), f"{text!r} was folded"


@pytest.mark.parametrize("rule, what, before, after, share", HONEST, ids=names(HONEST))
def test_honest_change_is_folded(tmp_path, rule, what, before, after, share):
    result = compare(tmp_path, before, after)
    assert rule in rules(result)
    assert result["count"]["folded"] / result["total"] >= share, visible(result)
