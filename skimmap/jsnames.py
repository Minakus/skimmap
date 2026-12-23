# Author: Minakus
"""What the top level of a JavaScript or TypeScript file declares, without a full parser.

Everything unclear is recorded as None, which makes every question about that word end in doubt.
"""
import posixpath
import re
from functools import lru_cache

from .braces import SCRIPT

NAME = r"([A-Za-z_$][\w$]*)"
DECLARE = re.compile(r"(?:export\s+)?(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?"
                     r"(const|let|var|function\s*\*?|class|type|interface|enum|namespace)\s+" + NAME)
FIXED = re.compile(r"(?:type|interface) .*|const " + NAME + r"(?:: \w+)? = (?:-?[\d.]+|'[^'\\]*'|\"[^\"\\]*\"|true|false|null);?", re.S)
FROM = re.compile(r"import\s+(?:type\s+)?(.*?)\s*from\s*['\"]([^'\"]+)['\"]", re.S)
WORDS = re.compile(r"(?:(?<![\w$.])|(?<=\.\.\.))[A-Za-z_$][\w$]*")
BINDS = re.compile(r"\b(?:var|function\s*\*?|class)\s+([A-Za-z_$][\w$]*)|([A-Za-z_$][\w$]*)\s*=(?![=>])")
PLACE = re.compile(r"\bthis\b|\barguments\b|import\.meta|__dirname|__filename|\brequire\s*\(|\bimport\s*\(|['\"`]\.\.?/")


def chunks(lines):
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
    for part in ",".join(re.findall(r"\{(.*?)\}", found[1], re.S)).split(","):
        if part.strip():
            yield part.split()[-1], ("import", place, part.split(" as ")[0].strip())
    for part in re.sub(r"\{.*?\}", "", found[1], flags=re.S).split(","):
        if part.strip():
            yield part.split()[-1], ("import", place, "*" if "*" in part else "default")


def declared(path, lines):
    """Top-level word -> list of descriptions. Equal descriptions mean the same thing, None means unsure."""
    return _declared(path, tuple(lines))


@lru_cache(maxsize=512)
def _declared(path, lines):
    found = {}
    for chunk in chunks(lines):
        source, plain = FROM.match(chunk), DECLARE.match(chunk)
        if source:
            for word, what in _imports(path, source):
                found.setdefault(word, []).append(what)
        elif plain and plain[1].startswith("function") and chunk.endswith("}"):
            found.setdefault(plain[2], []).append(("function", chunk))
        elif plain and FIXED.fullmatch(chunk):
            found.setdefault(plain[2], []).append(("text", chunk))
        elif plain and plain[1] in ("class", "enum", "namespace"):
            found.setdefault(plain[2], []).append(None)
        elif re.match(r"(export|const|let|var|import|type|interface|async|function)\b", chunk):
            for word in WORDS.findall(chunk):  # perhaps several names, or more than one statement
                found.setdefault(word, []).append(None)
        else:
            for pair in BINDS.findall(chunk):
                found.setdefault(pair[0] or pair[1], []).append(None)
    return found


def same_word(word, was, now, homes, seen):
    """Does a word mean the same at the top level of both files?"""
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
        same_word(x, was, now, homes, seen | {word}) for x in set(WORDS.findall(a[0][1])))
