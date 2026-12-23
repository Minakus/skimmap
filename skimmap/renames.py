# Author: Minakus
"""Find names that were replaced by one other name, everywhere, with nothing else changed.

If every `a` in the program became `b`, and `b` did not exist before, the program is the same program.
Anything that weakens that argument (strings, attributes, frameworks that look names up) stops the fold.
"""
import re

from .braces import SCRIPT, known_lines
from .model import ext, fold, suspect
from .neutral import fold_python, python_tree
from .pairing import pairs
from .pyfacts import string_lines
from .rename_rules import bad_name, defined, left_over
from .world import WORD

LANGS = SCRIPT | {".go", ".py"}


def _candidates(files):
    """Map old name -> {new name: line pairs}, from lines where only words differ."""
    found = {}
    for file in files:
        if ext(file) not in LANGS or file["old_text"] is None or not file["old"] or not file["new"]:
            continue
        for run in file["runs"]:
            for old, new in pairs(run):
                for a, b in zip(WORD.findall(old["text"]), WORD.findall(new["text"])):
                    if a != b:
                        spots = found.setdefault(a, {}).setdefault(b, [])
                        if not spots or spots[-1][0] is not old:
                            spots.append((old, new))
    return found


def fold_renames(files, world):
    found = _candidates(files)
    back = {}
    for a, targets in found.items():
        for b in targets:
            back.setdefault(b, set()).add(a)
    outside = world["ask"]({n for a, t in found.items() for n in (a, *t)}) if found else {}
    sure, doubts = {}, []
    cache = {}
    for a in sorted(found):
        spots = [p for group in found[a].values() for p in group]
        b = max(found[a], key=lambda n: len(found[a][n]))
        where, why = defined(files, a, b, cache, world)
        if not where and len(spots) < 2:
            continue  # one name swapped for another on one line is an ordinary edit
        if len(found[a]) > 1:
            why = "it became " + " and ".join(f"`{n}`" for n in sorted(found[a]))
        elif len(back[b]) > 1:
            why = f"`{b}` also replaced " + " and ".join(f"`{n}`" for n in sorted(back[b] - {a}))
        else:
            why = bad_name(a, b) or left_over(files, a, b, outside, world) or why
        if why:
            doubts.append((spots, f"`{a}` became `{b}` here, but {why}"))
        else:
            sure[a] = (b, where)
    if sure:
        _apply(files, sure)
    for spots, why in doubts:
        suspect([x for spot in spots for x in spot], why)


def _apply(files, sure):
    """Fold each line pair that is identical after renaming."""
    swap = re.compile(r"(?<![\w$])(?:" + "|".join(map(re.escape, sorted(sure, key=len, reverse=True))) + r")(?![\w$])")
    for file in files:
        if ext(file) not in LANGS or file["old_text"] is None or not file["old"] or not file["new"]:
            continue
        if ext(file) == ".py":
            inside = [string_lines(file[s]) if python_tree(file[s]) else None for s in ("old_text", "new_text")]
            if None in inside:
                continue
        else:
            inside = [set(range(known_lines(file[s]) + 1, len(file[s]) + 1)) for s in ("old_text", "new_text")]
        for run in file["runs"]:
            for old, new in list(pairs(run)):
                names = sorted(set(swap.findall(old["text"])))
                renamed = swap.sub(lambda m: sure[m[0]][0], old["text"])
                if names and renamed == new["text"] and old["no"] not in inside[0] and new["no"] not in inside[1]:
                    fold([old, new], "rename", ", ".join(f"`{n}` is now `{sure[n][0]}`" for n in names),
                         [f"`{n}` is gone and `{sure[n][0]}` is new, in the whole repository" for n in names]
                         + [f"`{sure[n][0]}` is defined in {sure[n][1]}" for n in names]
                         + ["Nothing else on the line changed"])
        if ext(file) == ".py" and any(swap.search(t) for t in file["old_text"]):
            here = sorted({n for t in file["old_text"] for n in swap.findall(t)})
            fold_python(file, lambda t: swap.sub(lambda m: sure[m[0]][0], t),
                        ", ".join(f"`{n}` is now `{sure[n][0]}`" for n in here))
