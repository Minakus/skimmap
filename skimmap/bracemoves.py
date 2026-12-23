# Author: Minakus
"""Moved functions in JavaScript, TypeScript and Go.

There is no parser here, so the rule is narrow: whole top-level functions only, and every word in the
function that either file declares at top level must be declared the same way in both.
"""
import posixpath
import re
from functools import lru_cache

from .braces import SCRIPT, known_lines
from .model import ext

NAME = r"([A-Za-z_$][\w$]*)"
SCRIPT_FUNC = re.compile(r"(?:export\s+)?(?:async\s+)?function\s*\*?\s*" + NAME + r"\s*[(<]")
GO_FUNC = re.compile(r"func\s+(\([^)]*\)\s*)?" + NAME + r"\s*[(\[]")
DECLARE = re.compile(r"(?:export\s+)?(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?"
                     r"(?:const|let|var|function\s*\*?|class|type|interface|enum|namespace)\s+" + NAME)
FIXED = re.compile(r"(?:type|interface) .*|const " + NAME + r"(?:: \w+)? = (?:-?[\d.]+|'[^'\\]*'|\"[^\"\\]*\"|true|false|null);?", re.S)
FROM = re.compile(r"import\s+(?:type\s+)?(.*?)\s*from\s*['\"]([^'\"]+)['\"]", re.S)
WORDS = re.compile(r"(?:(?<![\w$.])|(?<=\.\.\.))[A-Za-z_$][\w$]*")
BINDS = re.compile(r"\b(?:var|function\s*\*?|class)\s+([A-Za-z_$][\w$]*)|([A-Za-z_$][\w$]*)\s*=(?![=>])")
PLACE = re.compile(r"\bthis\b|\barguments\b|import\.meta|__dirname|__filename|\brequire\s*\(|\bimport\s*\(|['\"`]\.\.?/")


def brace_blocks(file, lines):
    """Top-level functions as (name, first line, last line), with the // comments right above them."""
    shape = SCRIPT_FUNC if ext(file) in SCRIPT else GO_FUNC
    end, found, at = known_lines(lines), [], 0
    while at < end:
        head = shape.match(lines[at])
        stop = next((k for k in range(at + 1, end) if lines[k][:1] not in ("", " ", "\t", "\r", ")")), None) if head else None
        if head and stop is not None and lines[stop].rstrip() == "}":
            first = at
            while first and lines[first - 1].startswith("//"):
                first -= 1
            receiver = head[1] if shape is GO_FUNC and head[1] else ""
            found.append((receiver + head[head.lastindex], first + 1, stop + 1))
            at = stop
        at += 1
    return found


def _chunks(lines):
    """Top-level statements: each starts in column 0 and runs to the next one."""
    out = []
    for line in lines:
        if out and (line[:1] in ("", " ", "\t", "\r", "}", ")", "]") or not line.strip()):
            out[-1] += "\n" + line
        else:
            out.append(line)
    return [re.sub(r"^export (?=const|function|async|type|interface)", "", c.rstrip()) for c in out]


def _imports(path, found):
    """Yield (local word, description) for one import statement."""
    place = found[2]
    if place.startswith("."):
        place = posixpath.normpath(posixpath.join(posixpath.dirname(path), place))
        stem, tail = posixpath.splitext(place)
        place = stem if tail in SCRIPT else place
    named = ",".join(re.findall(r"\{(.*?)\}", found[1], re.S))
    for part in named.split(","):
        if part.strip():
            yield part.split()[-1], ("import", place, part.split(" as ")[0].strip())
    for part in re.sub(r"\{.*?\}", "", found[1], flags=re.S).split(","):
        if part.strip():
            yield part.split()[-1], ("import", place, "*" if "*" in part else "default")


def _declared(path, lines):
    return _declared_in(path, tuple(lines))


@lru_cache(maxsize=512)
def _declared_in(path, lines):
    """Top-level word -> list of descriptions. Equal descriptions mean the same thing, None means unsure."""
    found = {}
    for chunk in _chunks(lines):
        source, plain = FROM.match(chunk), DECLARE.match(chunk)
        if source:
            for word, what in _imports(path, source):
                found.setdefault(word, []).append(what)
        elif plain:
            sure = "function" if re.match(r"(async )?function", chunk) else "text" if FIXED.fullmatch(chunk) else None
            found.setdefault(plain[1], []).append(sure and (sure, chunk))
        elif re.match(r"(export|const|let|var|import)\b", chunk):
            for word in WORDS.findall(chunk):
                found.setdefault(word, []).append(None)
        else:
            for pair in BINDS.findall(chunk):
                found.setdefault(pair[0] or pair[1], []).append(None)
    return found


def _same_word(word, was, now, homes, seen):
    a, b = was.get(word), now.get(word)
    if a is None and b is None or word in seen:
        return True  # local to the function, or a global of the runtime
    if not a or not b or len(a) != 1 or len(b) != 1 or None in (a[0], b[0]):
        return False
    kinds = {a[0][0], b[0][0]}
    if kinds == {"import", "function"}:  # one file imports it from the other
        link = a[0] if a[0][0] == "import" else b[0]
        return link[1] == homes[b[0] is not link] and link[2] == word
    if a != b or kinds != {"function"}:
        return a == b
    return not PLACE.search(a[0][1]) and all(
        _same_word(x, was, now, homes, seen | {word}) for x in set(WORDS.findall(a[0][1])))


def brace_doubt(name, old_file, new_file, body):
    """Return (why the move may change behaviour or None, what was checked)."""
    script = ext(old_file) in SCRIPT
    for file, side in ((old_file, "old_text"), (new_file, "new_text")):
        heads = [DECLARE.match(x) for x in file[side]] if script else brace_blocks(file, file[side])
        if sum(bool(h) and name == h[1 if script else 0] for h in heads) != 1:
            return f"`{name}` is declared more than once in the file", []
    if name == "init" or any(re.match(r"//\S", x) for x in body):
        return "it runs on its own or carries a tool instruction", []
    checks = ["Declared once before and once after", "Functions like this can be used before they are declared"]
    if old_file is new_file:
        return None, checks
    return (_script if script else _go)(name, old_file, new_file, body, checks)


def _go(_, old_file, new_file, body, checks):
    paths, imports = (old_file["old"], new_file["new"]), []
    whole = "\n".join(old_file["old_text"] + new_file["new_text"])
    if posixpath.dirname(paths[0]) != posixpath.dirname(paths[1]):
        return "it moved to another Go package", []
    if any("_" in posixpath.basename(p) for p in paths) or re.search(r'^//(go:build| ?\+build)|import "C"', whole, re.M):
        return "one of the files is only built on some systems or in tests", []
    for lines in (old_file["old_text"], new_file["new_text"]):
        rows = re.findall(r'^(?:import)?\s*([\w.]+\s+)?"([^"\s]+)"\s*$', "\n".join(lines), re.M)
        imports.append({alias.strip() or path.split("/")[-1]: path for alias, path in rows})
    differ = set(imports[0].items()) ^ set(imports[1].items())
    used = set(WORDS.findall("\n".join(body)))
    for word, path in sorted(differ):
        if word in used or not re.fullmatch(r"[a-z_]\w*", word) or re.fullmatch(r"v\d+", word):
            return f'the import "{path}" is not the same in both files', []
    return None, checks + ["Same Go package", "Every import it uses is the same in both files"]


def _script(name, old_file, new_file, body, checks):
    paths, text = (old_file["old"], new_file["new"]), "\n".join(body)
    modes = [{x.strip(" ;") if x[0] in "'\"" else "module" for x in f if re.match(r"['\"]use |import\b|export\b", x)} for f in (old_file["old_text"], new_file["new_text"])]
    if posixpath.splitext(paths[0])[1] != posixpath.splitext(paths[1])[1] or PLACE.search(text) or modes[0] != modes[1]:
        return "it depends on the file it lives in", []
    was, now = _declared(paths[0], old_file["old_text"]), _declared(paths[1], new_file["new_text"])
    homes, same = [posixpath.splitext(p)[0] for p in paths], []
    for word in sorted(set(WORDS.findall(text)) - {name}):
        if not _same_word(word, was, now, homes, frozenset({name})):
            return f"`{word}` may not be the same thing in {paths[1]}", []
        same += [f"`{word}` leads to the same definition in both files"] if word in was else []
    left = _declared(old_file["new"], old_file["new_text"]) if old_file["new"] else {}
    if old_file["new"] and name not in left and name in WORDS.findall("\n".join(old_file["new_text"])):
        return f"{old_file['new']} still uses `{name}` but no longer declares it", []
    return None, checks + same
