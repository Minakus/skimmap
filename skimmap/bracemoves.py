# Author: Minakus
"""Moved functions in JavaScript, TypeScript and Go.

There is no parser here, so the rule is narrow: whole top-level functions only, and every word in the
function that either file declares at top level must be declared the same way in both.
"""
import posixpath
import re

from .braces import PIECE, SCRIPT, known_lines
from .jsnames import DECLARE, NAME, PLACE, declared, js_words, same_word, sure_names
from .model import ext
from .world import nearest

SCRIPT_FUNC = re.compile(r"(?:export\s+)?(?:async\s+)?function\s*\*?\s*" + NAME + r"\s*[(<]")
GO_FUNC = re.compile(r"func\s+(\([^)]*\)\s*)?" + NAME + r"\s*[(\[]")
DIRECTIVE = re.compile(r"['\"]use [\w ]+['\"]")


def brace_blocks(file, lines):
    """Top-level functions as (name, first line, last line), with the // comments right above them."""
    shape = SCRIPT_FUNC if ext(file) in SCRIPT else GO_FUNC
    end, found, at, depth, comment = known_lines(lines), [], 0, 0, False
    while at < end:
        head = shape.match(lines[at]) if depth == 0 else None  # column 0 can still be inside a wrapper
        stop = next((k for k in range(at + 1, end) if lines[k][:1] not in ("", " ", "\t", "\r", ")")), None) if head else None
        if head and stop is not None and lines[stop].rstrip() == "}":
            first = at
            while first and lines[first - 1].startswith("//"):
                first -= 1
            receiver = head[1] if shape is GO_FUNC and head[1] else ""
            found.append((receiver + head[head.lastindex], first + 1, stop + 1))
            at = stop
        elif comment:
            comment = "*/" not in lines[at]
        else:
            bare, comment, _ = PIECE.sub(" ", lines[at]).partition("/*")
            depth += sum(map(bare.count, "({[")) - sum(map(bare.count, ")}]"))
        at += 1
    return found


def _directive(lines):
    """'use strict' and friends only work as the first statement."""
    first = next((x for x in lines or () if x.strip() and not x.startswith(("//", "/*", " *", "*", "#!"))), "")
    return DIRECTIVE.match(first) is not None


def brace_doubt(name, old_file, new_file, body, world):
    """Return (why the move may change behaviour or None, what was checked)."""
    script = ext(old_file) in SCRIPT
    for file, side in ((old_file, "old_text"), (new_file, "new_text")):
        heads = [DECLARE.match(x) for x in file[side]] if script else brace_blocks(file, file[side])
        if sum(bool(h) and name == h[2 if script else 0] for h in heads) != 1:
            return f"`{name}` is declared more than once in the file", []
    if name == "init" or any(re.match(r"//\S", x) for x in body):
        return "it runs on its own or carries a tool instruction", []
    if _directive(new_file["old_text"]) != _directive(new_file["new_text"]) and new_file["old"]:
        return "it now stands above a 'use ...' line, which only works at the top", []
    checks = ["Declared once before and once after", "Functions like this can be used before they are declared"]
    if old_file is new_file:
        return None, checks
    return (_script if script else _go)(name, old_file, new_file, body, checks, world)


def _go(_, old_file, new_file, body, checks, __):
    paths, imports = (old_file["old"], new_file["new"]), []
    whole = "\n".join(old_file["old_text"] + new_file["new_text"])
    if posixpath.dirname(paths[0]) != posixpath.dirname(paths[1]):
        return "it moved to another Go package", []
    if any("_" in posixpath.basename(p) for p in paths) or re.search(r'^//(go:build| ?\+build)|import "C"', whole, re.M):
        return "one of the files is only built on some systems or in tests", []
    for lines in (old_file["old_text"], new_file["new_text"]):
        plain = re.sub(r"//.*", "", "\n".join(lines))
        blocks = re.findall(r"^import\s*\((.*?)\)", plain, re.M | re.S) + re.findall(r"^import\s+([^(\n]+)$", plain, re.M)
        rows = re.findall(r'([\w.]+\s+)?"([^"\s]+)"', ";".join(blocks))
        imports.append({alias.strip() or path.split("/")[-1]: path for alias, path in rows})
    differ = set(imports[0].items()) ^ set(imports[1].items())
    text = "\n".join(body)
    used = js_words(text)
    known = set(imports[0]) | set(imports[1])
    unknown = [x for x in re.findall(r"(?<![\w.)\]])([a-z_]\w*)\.", re.sub(r'"[^"]*"', "", text))
               if x not in known and not re.search(rf"(?<![\w.]){x}\b(?!\.)", text)]
    if differ and unknown:
        return f"`{unknown[0]}` may be a package with another name than its path", []
    for word, path in sorted(differ):
        if word in used or not re.fullmatch(r"[a-z_]\w*", word) or re.fullmatch(r"v\d+", word):
            return f'the import "{path}" is not the same in both files', []
    return None, checks + ["Same Go package", "Every import it uses is the same in both files"]


def _script(name, old_file, new_file, body, checks, world):
    paths, text = (old_file["old"], new_file["new"]), "\n".join(body)
    modes = [{x.strip(" ;") if x[0] in "'\"" else "module" for x in f if re.match(r"['\"]use |import\b|export\b", x)} for f in (old_file["old_text"], new_file["new_text"])]
    if posixpath.splitext(paths[0])[1] != posixpath.splitext(paths[1])[1] or PLACE.search(text) or modes[0] != modes[1]:
        return "it depends on the file it lives in", []
    if any(nearest(paths[0], x, world["paths"]()) != nearest(paths[1], x, world["paths"]()) for x in ("package.json", "tsconfig.json")):
        return "it moved to another package, which may have other versions", []
    if new_file["old"] and name not in sure_names(new_file["old"], new_file["old_text"]) and name in js_words("\n".join(new_file["old_text"])):
        return f"{paths[1]} already used another `{name}`", []
    was, now = declared(paths[0], old_file["old_text"]), declared(paths[1], new_file["new_text"])
    homes, same = [posixpath.splitext(p)[0] for p in paths], []
    sure = sure_names(paths[0], old_file["old_text"]), sure_names(paths[1], new_file["new_text"])
    for word in sorted(js_words(text) - {name}):
        if not same_word(word, was, now, homes, sure, frozenset({name})):
            return f"`{word}` may not be the same thing in {paths[1]}", []
        same += [f"`{word}` has the same definition text, or the same import, in both files"] if word in was else []
    if old_file["new"] and name not in sure_names(old_file["new"], old_file["new_text"]) \
            and name in js_words("\n".join(old_file["new_text"])):
        return f"{old_file['new']} still uses `{name}` but no longer declares it", []
    return None, checks + same
