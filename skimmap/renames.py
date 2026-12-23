# Author: Minakus
"""Find names that were replaced by one other name, everywhere, with nothing else changed.

If every `a` became `b`, and `b` did not exist before, the program is probably the same. Text alone cannot prove
it, so a rename is never folded: it gets one summary line. Known reasons for doubt send it to the top instead.
"""
import re

from .braces import SCRIPT, known_lines
from .model import ext, glance, suspect
from .neutral import python_tree
from .pairing import pairs
from .pyfacts import string_lines
from .pyfold import glance_renamed
from .rename_rules import bad_name, defined, left_over
from .world import WORD

UNSEEN = "Not checked: code that finds a name while the program runs, such as getattr, globals() or a framework"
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


def judge_renames(files, world):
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
            why = bad_name(a, b, where or "") or left_over(files, a, b, outside, world) or why
        if why:
            doubts.append((spots, f"`{a}` became `{b}` here, but {why}"))
        else:
            sure[a] = (b, where)
    if sure:
        _apply(files, sure)
    for spots, why in doubts:
        suspect([x for spot in spots for x in spot], why)


def _apply(files, sure):
    """Give each line pair that is identical after renaming to the summary of its rename."""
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
                    glance([old, new], "rename", _say(names, sure), _seen(names, sure) + ["Nothing else on the line changed", UNSEEN])
        if ext(file) == ".py" and any(swap.search(t) for t in file["old_text"]):
            here = sorted({n for t in file["old_text"] for n in swap.findall(t)})
            glance_renamed(file, lambda t: swap.sub(lambda m: sure[m[0]][0], t), _say(here, sure), _seen(here, sure) + [UNSEEN])


def _say(names, sure):
    return ", ".join(f"`{n}` is now `{sure[n][0]}`" for n in names)


def _seen(names, sure):
    return [f"`{n}` is defined in {sure[n][1]} and was renamed there" for n in names] + [
        f"A search of the repository, documentation aside, found no `{n}` after the change and no `{sure[n][0]}` before it" for n in names]
