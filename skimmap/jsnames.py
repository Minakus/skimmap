# Author: Minakus
"""What the top level of a JavaScript or TypeScript file declares, without a full parser.

Everything unclear is recorded as None, which makes every question about that word end in doubt.
"""
import posixpath
import re
from collections import Counter
from functools import lru_cache

from .braces import SCRIPT

NAME = r"([A-Za-z_$][\w$]*)"
DECLARE = re.compile(r"(?:export\s+)?(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?"
                     r"(const|let|var|function\s*\*?|class|type|interface|enum|namespace)\s+" + NAME)
FIXED = re.compile(r"(?:type|interface) .*|const " + NAME + r"(?:: \w+)? = (?:-?[\d.]+|'[^'\\]*'|\"[^\"\\]*\"|true|false|null);?", re.S)
FROM = re.compile(r"\bimport\s+(?:type\s+)?([\w$*{},\s]+?)\s*from\s*['\"]([^'\"\n]+)['\"][ \t]*;?")
NOTE = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`|//[^\n]*|/\*[\s\S]*?\*/")
REQUIRE = re.compile(r"const\s+(?:" + NAME + r"|\{([^{}=]*)\})\s*=\s*require\(\s*['\"]([^'\"]+)['\"]\s*\);?")
KEYWORDS = set("as async await break case catch const continue debugger default delete do else export extends finally for from"
               " function if import in instanceof let new of return static super switch throw try typeof var void while with yield"
               " true false null undefined".split())
WORDS = re.compile(r"(?:(?<![\w$.])|(?<=\.\.\.))[A-Za-z_$][\w$]*")
BINDS = re.compile(r"\b(?:var|function\s*\*?|class)\s+([A-Za-z_$][\w$]*)|([A-Za-z_$][\w$]*)\s*=(?![=>])")
PLACE = re.compile(r"\bthis\b|\barguments\b|import\.meta|__dirname|__filename|\brequire\s*\(|\bimport\s*\(|['\"`]\.\.?/")


@lru_cache(maxsize=512)
def read_imports(lines):
    """Split a file into its import statements and the rest, with comments taken out first."""
    text = "\n".join(lines)
    text = NOTE.sub(lambda m: m[0] if m[0][:1] in "\"'`" else " ", text)
    return list(FROM.finditer(text)), chunks([x if x.strip() else "" for x in FROM.sub("", text).split("\n")])


def js_words(text):
    return set(WORDS.findall(text)) - KEYWORDS


def chunks(lines):
    """Top-level statements: each starts in column 0 and runs to the next one."""
    out = []
    for line in lines:
        if out and (line[:1] in ("", " ", "\t", "\r", "}", ")", "]") or not line.strip()):
            out[-1] += "\n" + line
        else:
            out.append(line)
    return [re.sub(r"^export (?=const|function|async|type|interface)", "", c.rstrip()) for c in out]


def _place(path, place):
    """An import path without the extension, seen from the root of the repository."""
    if place.startswith("."):
        place = posixpath.normpath(posixpath.join(posixpath.dirname(path), place))
        stem, tail = posixpath.splitext(place)
        place = stem if tail in SCRIPT else place
    return place


def imported(path, found):
    """Yield (local word, description) for one import statement."""
    place = _place(path, found[2])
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
    sources, rest = read_imports(lines)
    for source in sources:
        for word, what in imported(path, source):
            found.setdefault(word, []).append(what)
    for chunk in rest:
        plain, require = DECLARE.match(chunk), REQUIRE.fullmatch(chunk)
        if require:
            place = _place(path, require[3])
            for part in [require[1] + ":*"] if require[1] else filter(str.strip, require[2].split(",")):
                wanted, _, word = part.partition(":") if require[2] else (require[1], "", "*")
                found.setdefault((word if require[2] and word else wanted).strip(), []).append(
                    ("import", place, wanted.strip() if require[2] else "require"))
        elif plain and plain[1].startswith("function") and chunk.endswith("}"):
            found.setdefault(plain[2], []).append(("function", chunk))
        elif plain and FIXED.fullmatch(chunk):
            found.setdefault(plain[2], []).append(("text", chunk))
        elif plain and plain[1] in ("class", "enum", "namespace"):
            found.setdefault(plain[2], []).append(None)
        elif re.match(r"(export|const|let|var|import|type|interface|async|function)\b", chunk) or re.search(r"\bimport\s+[\w{*]", chunk):
            for word in js_words(chunk):  # perhaps several names, or more than one statement
                found.setdefault(word, []).append(None)
        else:
            for pair in BINDS.findall(chunk):
                found.setdefault(pair[0] or pair[1], []).append(None)
    for word, items in found.items():  # an import or a const cannot be declared again or changed
        if any(x and x[0] != "function" for x in items):
            found[word] = [x for x in items if x]
    return found


@lru_cache(maxsize=512)
def times_declared(lines):
    """How often each name is declared at the start of a line."""
    return Counter(found[2] for found in map(DECLARE.match, lines) if found)


def sure_names(path, lines):
    """Words that the top level surely declares, unlike words that only stand in an unclear statement."""
    return _sure_names(path, tuple(lines))


@lru_cache(maxsize=512)
def _sure_names(path, lines):
    found = set()
    sources, rest = read_imports(lines)
    found |= {word for source in sources for word, _ in imported(path, source)}
    for chunk in rest:
        plain, spread = DECLARE.match(chunk), re.match(r"(?:const|let|var)\s*\{([^{}=]*)\}\s*=", chunk)
        if plain:
            found.add(plain[2])
        elif spread:
            found |= {part.split(":")[-1].strip() for part in spread[1].split(",")}
    return found


def same_word(word, was, now, homes, sure, seen):
    """Does a word mean the same at the top level of both files?"""
    a, b = was.get(word), now.get(word)
    if a is None and b is None or word in seen:
        return True  # local to the function, or a global of the runtime
    for link, home, names in ((b, homes[0], sure[0]), (a, homes[1], sure[1])):
        if link and len(link) == 1 and link[0] and link[0][0] == "import" and link[0][1:] == (home, word) and word in names:
            return True  # one file imports it from the other, so it is one and the same thing
    if not a or not b or len(a) != 1 or len(b) != 1 or None in (a[0], b[0]):
        return False
    if a != b or a[0][0] != "function":
        return a == b
    return not PLACE.search(a[0][1]) and all(
        same_word(x, was, now, homes, sure, seen | {word}) for x in js_words(a[0][1]))
