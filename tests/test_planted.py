# Author: Minakus
"""The promise: a change in behaviour is never in the lines that skimmap tells you to skip.

A planted bug must be shown in full, or stand behind a summary in the glance list. The scoreboard counts both.
"""
import pytest
from helpers import compare, folded, glanced, rules, shown
from honest_review import HONEST as EVERYDAY
from planted_audit import BUGS as AUDIT
from planted_cases import BUGS, HONEST
from planted_review import BUGS as MORE
from planted_review_moves import BUGS as MOVES
from planted_review_two import BUGS as ROUND_TWO

BUGS = BUGS + MORE + MOVES + ROUND_TWO + AUDIT
HONEST = HONEST + EVERYDAY


def names(cases):
    return [f"{c[0]}: {c[1]}" for c in cases]


@pytest.mark.parametrize("rule, hidden, before, after, must_show", BUGS, ids=names(BUGS))
def test_planted_bug_is_never_skipped(tmp_path, rule, hidden, before, after, must_show):
    result = compare(tmp_path, before, after)
    for text in must_show:
        assert not any(text in x for x in folded(result)), f"{text!r} was skipped"
        assert any(text in x for x in shown(result) + glanced(result)), f"{text!r} is not in the diff"
        if rule == "lock":
            assert any(text in x for x in shown(result)), f"{text!r} is only in the glance list"


@pytest.mark.parametrize("rule, what, before, after, share", HONEST, ids=names(HONEST))
def test_honest_change_need_not_be_read_in_full(tmp_path, rule, what, before, after, share):
    result = compare(tmp_path, before, after)
    assert rules(result) & {rule, *{"format": ("respelled", "space"), "comment": ("remark",)}.get(rule, ())}, shown(result)
    assert 1 - len(shown(result)) / result["total"] >= share, shown(result)
