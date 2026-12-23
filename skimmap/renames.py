# Author: Minakus
"""Find names that were replaced by one other name, everywhere, with nothing else changed.

If every `a` in the program became `b`, and `b` did not exist before, the program is the same program.
Anything that weakens that argument (strings, attributes, frameworks that look names up) stops the fold.
"""
import builtins
import keyword
import re
from difflib import SequenceMatcher

from .braces import BRACES, SCRIPT, known_lines
from .model import ext, fold, open_parts, suspect, texts
from .neutral import fold_python, python_tree
from .pyfacts import WORD, string_lines
from .rename_facts import brace_objection, python_objection

LANGS = SCRIPT | {".go", ".py"}
FOUND_BY_NAME = re.compile(r"tests?(_|$|[A-Z])|Test|Benchmark|Example|Fuzz|setUp|tearDown|do_[A-Z]|visit_|on[A-Z_]|handle"
                           r"|main$|init$|app$|application$")
LIMIT = 250_000  # shortcut: larger runs get a faster, less careful pairing


def _pairs(run):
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


def _candidates(files):
    """Map old name -> {new name: line pairs}, from lines where only words differ."""
    found = {}
    for file in files:
        if ext(file) not in LANGS or file["old_text"] is None or not file["old"] or not file["new"]:
            continue
        for run in file["runs"]:
            for old, new in _pairs(run):
                for a, b in zip(WORD.findall(old["text"]), WORD.findall(new["text"])):
                    if a != b:
                        spots = found.setdefault(a, {}).setdefault(b, [])
                        if not spots or spots[-1][0] is not old:
                            spots.append((old, new))
    return found


def _bad_name(a, b):
    if keyword.iskeyword(a) or keyword.iskeyword(b) or hasattr(builtins, b) or hasattr(builtins, a):
        return "one of them is a keyword or a builtin"
    if not (a + b).isascii():
        return "one of them has letters outside plain ASCII, which can look alike"
    if len(a) - len(a.lstrip("_")) != len(b) - len(b.lstrip("_")) or a.endswith("__") or b.endswith("__"):
        return "leading underscores change what a name means"
    if a.lstrip("_")[:1].isupper() != b.lstrip("_")[:1].isupper():
        return "the first letter changed case, which has a meaning in some languages"
    if FOUND_BY_NAME.match(a) or FOUND_BY_NAME.match(b):
        return "test runners and frameworks find names like this by themselves"
    return None


def fold_renames(files, tree_known, ask):
    found = _candidates(files)
    back = {}
    for a, targets in found.items():
        for b in targets:
            back.setdefault(b, set()).add(a)
    outside = ask({n for a, t in found.items() for n in (a, *t)}) if found else {}
    sure, doubts = {}, []
    cache = {}
    for a in sorted(found):
        spots = [p for pairs in found[a].values() for p in pairs]
        b = max(found[a], key=lambda n: len(found[a][n]))
        where, why = _defined(files, a, b, cache)
        if not where and len(spots) < 2:
            continue  # one name swapped for another on one line is an ordinary edit
        if len(found[a]) > 1:
            why = "it became " + " and ".join(f"`{n}`" for n in sorted(found[a]))
        elif len(back[b]) > 1:
            why = f"`{b}` also replaced " + " and ".join(f"`{n}`" for n in sorted(back[b] - {a}))
        else:
            why = _bad_name(a, b) or _left_over(files, a, b, tree_known, outside) or why
        if why:
            doubts.append((spots, f"`{a}` became `{b}` here, but {why}"))
        else:
            sure[a] = (b, where)
    if sure:
        _apply(files, sure)
    for spots, why in doubts:
        suspect([x for pair in spots for x in pair], why)


def _defined(files, a, b, cache):
    """Return (where the name is defined, what speaks against a plain rename)."""
    where, why, used = None, None, False
    for file in files:
        for side, name in (("old", a), ("new", b)):
            text = file[side + "_text"]
            if text is None or not file[side] or ext(file) not in BRACES | {".py", ".pyi"}:
                continue
            key = (id(file), side, "words")
            if key not in cache:
                cache[key] = set(WORD.findall("\n".join(text)))
            if name in cache[key]:
                check = python_objection if ext(file) in (".py", ".pyi") else brace_objection
                place, objection, seen = check(file, side, name, files, cache)
                where, why, used = where or place, why or objection, used or seen
    if not where:
        return None, why or "no definition with this name changed in the diff"
    return where, why or (None if used else "nothing uses it, so something else may find it by name")


def _left_over(files, a, b, tree_known, outside):
    if not tree_known or outside is None:
        return "the rest of the repository could not be checked"
    for name, text in ((a, "is still used"), (b, "already existed")):
        for path in sorted(outside.get(name, ())):
            return f"`{name}` {text} in {path}, outside this diff"
    for file in files:
        for side, name, text in (("new", a, "is still used"), ("old", b, "already existed")):
            for no, line in enumerate(file[side + "_text"] or (), 1):
                if name in line and name in WORD.findall(line):
                    return f"`{name}` {text} in {file[side]}:{no}"
    was, now = (sum(WORD.findall(line).count(name) for file in files for line in file[side + "_text"] or () if name in line)
                for side, name in (("old", a), ("new", b)))
    if now < was:
        return f"`{a}` stood in {was} places and `{b}` only in {now}"
    return None


def _apply(files, sure):
    """Fold each line pair that is identical after renaming."""
    swap = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(sure, key=len, reverse=True))) + r")\b")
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
            for old, new in list(_pairs(run)):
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
