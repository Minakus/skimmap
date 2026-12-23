# Author: Minakus
"""Reasons why a renamed JavaScript, TypeScript or Go name may be more than a name.

There is no parser here, so the text around the name has to rule out keys, properties and visible text.
"""
import posixpath
import re

from .braces import PIECE, SCRIPT, known_lines
from .model import ext
from .world import FOUND_BY_NAME

GLOBALS = set("name status event top length close closed open stop focus blur find print scroll origin parent self frames history location screen"
              " external opener window document global globalThis process module exports require console fetch crypto performance caches"
              " navigator localStorage sessionStorage indexedDB customElements alert confirm prompt moveTo moveBy scrollTo scrollBy postMessage structuredClone toolbar menubar chrome".split())
MEMBERS = re.compile(r"\b(?:class|struct|interface|enum)\b[^;]*$|\btype\s+\w+[^;]*=\s*$")
DEFINES = r"\b(?:function\s*\*?|class|const|let|var|func)\s+{0}\b|(?<![.\w]){0}\s*:="
CODE_WORDS = ("as|async|await|case|class|const|default|delete|do|else|export|extends|for|from|func|function|go|if|implements|import"
              "|in|instanceof|let|new|of|package|range|return|satisfies|static|throw|type|typeof|var|void|yield")
KEY = r"(?:^|[{{,])\s*{0}\s*(?:$|[,}}]|=(?!=)(?!.*;\s*$))"
VALUE = r"(?<!new )(?<!<)(?<!function )(?<!class )(?<!instanceof ){0}(?!\s*[(<=])"
METHOD = r"(?:^|[{{,;])\s*(?:(?:async|get|set|static)\s+|\*\s*)*{0}\s*\([^)]*\)\s*\{{"
PROPERTY = r"\.\s*{0}|{0}\s*\??:(?!=)|-{0}|{0}-|\s{0}=[{{\"']|{0}\.name\b"
TEXT = r"[>}}][^<>{{}}]*{0}[^<>{{}}]*[<{{]|(?<![\w$'-])(?!(?:" + CODE_WORDS + r")\s)[A-Za-z]+ {0}|{0} (?!(?:" + CODE_WORDS + r")\b)[A-Za-z]"


def _step(stack, sign, before):
    """The open brackets after one more. Each is (sign, the text in front of it)."""
    return stack + [(sign, before)] if sign in "([{" else stack[:-1]


def _at(outer, code, end):
    """The open brackets at a position in a line."""
    for found in re.finditer(r"[(){}\[\]]", code[:end]):
        outer = _step(outer, found[0], code[:found.start()])
    return outer


def _objection_at(word, code, outer, script):
    """Is the name a key in short form, or a member of a class, struct or interface?"""
    keys = [_at(outer, code, m.start() + 1) for m in re.finditer(KEY.format(word), code)] if script else []
    if any(not stack or stack[-1][0] == "{" for stack in keys) or script and re.search(METHOD.format(word), code):
        return "it may be a key in short form"
    if script and re.search(r"\b(?:private|public|protected|readonly)\s+" + word, code):
        return "it is a field of a class"
    for found in re.finditer(word, code):
        stack = _at(outer, code, found.start())
        if stack and stack[-1][0] == "{" and MEMBERS.search(stack[-1][1]) and "=" not in code[:found.start()].rpartition("{")[2]:
            return "it is a member of a class, struct or interface"
    return None


def brace_objection(file, side, name, files, _, world):
    """Return (where the name is defined, first objection, is it used)."""
    text, path = file[side + "_text"], file[side]
    word = r"(?<![\w$])" + re.escape(name) + r"(?![\w$])"
    where, uses, tags = None, 0, ext(file) in SCRIPT and re.search(r"</|/>", "\n".join(text))
    script, brackets, head = ext(file) in SCRIPT, [], ""
    if script and "constructor.name" in world["text"](side):
        return None, "a file in this diff reads `constructor.name`, so the name itself is data", True
    if script and (name in GLOBALS or re.match(r"on[a-z]+$", name)):
        return None, "browsers and Node have a global with this name", True
    if known_lines(text) < len(text):
        return None, f"{path} has text that spans lines, so strings cannot be told from code", False
    for no, line in enumerate(text, 1):
        outer, code = brackets, PIECE.sub(" ", line)
        for found in re.finditer(r"[(){}\[\]]", code):
            before = code[:found.start()]
            brackets = _step(brackets, found[0], before if before.strip() else head)  # the brace may stand on its own line
        head = code if code.strip() else head
        if name not in line:
            continue
        spot = f"{path}:{no}"
        for piece in PIECE.findall(line):
            if piece[:1] in "\"'`" and re.search(word, piece):
                return where, f"it also appears inside a string ({spot})", True
            if re.match(r"//[^\s/]|/\*[^\s*]", piece) and re.search(word, piece):
                return where, f"it stands in an instruction to a tool ({spot})", True
        if re.match(r"\s*(import\b|export\s*(type\s*)?\{)", code):
            source = re.search(r"from\s*['\"](\.[^'\"]*)['\"]", line)
            here = posixpath.normpath(posixpath.join(posixpath.dirname(path), source[1])) if source else None
            if re.search(word, code) and not any(f[side] and posixpath.splitext(f[side])[0] in (here, posixpath.splitext(here or "")[0])
                                                 for f in files):
                return where, f"it is imported from or exported to code outside this diff ({spot})", True
            uses += 1
            continue
        if re.search(PROPERTY.format(word), line if tags else code):
            return where, f"it is used as a property or a key ({spot})", True
        objection = _objection_at(word, code, outer, script)
        if objection:
            return where, f"{objection} ({spot})", True
        if tags and (re.search(TEXT.format(word), code) or not re.search(r"[={};]|" + word + r"\(|<" + word, code)):
            return where, f"it may be text that people see ({spot})", True
        if re.search(r"func\s+\([^)]*\)\s*" + word, code):
            return where, f"it is a method that an interface may ask for ({spot})", True
        if script and re.search(VALUE.format(word), code) and re.search(r"\.name\b", world["text"](side)):
            return where, f"it is passed on as a value, and a file in this diff reads `.name` ({spot})", True
        uses += len(re.findall(word, code))
        if re.search(DEFINES.format(re.escape(name)), code):
            where = where or spot
            uses -= 1
            if FOUND_BY_NAME.match(name) and re.search(r"\b(?:function\s*\*?|class|func)\s+" + word, code):
                return where, "test runners and frameworks find names like this by themselves", True
    return where, None, uses > 0
