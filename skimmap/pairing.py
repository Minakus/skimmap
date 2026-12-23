# Author: Minakus
"""Decide which removed line became which added line."""
from difflib import SequenceMatcher

from .model import open_parts, texts
from .world import WORD

LIMIT = 250_000  # shortcut: larger runs get a faster, less careful pairing


def pairs(run):
    """Line pairs of a run that differ only in words."""
    for _, old, _, new in open_parts(run):
        yield from _match(old, new)


def _match(old, new):
    """Line pairs that are equal once every word is blanked out, matched so that most words agree."""
    masks = [[WORD.sub("\0", t) for t in texts(side)] for side in (old, new)]
    if len(old) * len(new) > LIMIT:
        for a, b, size in SequenceMatcher(None, *masks, autojunk=False).get_matching_blocks():
            yield from zip(old[a:a + size], new[b:b + size])
        return
    split = [[WORD.findall(t) for t in texts(side)] for side in (old, new)]
    best = [[0.0] * (len(new) + 1) for _ in range(len(old) + 1)]  # best[i][j]: score for old[i:], new[j:]
    gain = {}
    for i in range(len(old) - 1, -1, -1):
        for j in range(len(new) - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1])
            if masks[0][i] == masks[1][j]:
                equal = sum(map(str.__eq__, split[0][i], split[1][j]))
                gain[i, j] = 0.1 + equal / (len(split[0][i]) or 1)
                best[i][j] = max(best[i][j], gain[i, j] + best[i + 1][j + 1])
    i = j = 0
    while i < len(old) and j < len(new):
        if (i, j) in gain and best[i][j] == gain[i, j] + best[i + 1][j + 1]:
            yield old[i], new[j]
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
