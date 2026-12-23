# Author: Minakus
"""Layout and comment changes in brace languages, without a full parser.

Indentation means nothing in these languages except inside a literal that spans lines. `known_lines`
walks the file and stops trusting it at the first line it cannot fully account for.
"""
import re
from difflib import SequenceMatcher

from .model import ext, fold, is_open

SCRIPT = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}
BRACES = SCRIPT | {".go", ".java", ".c", ".h", ".cc", ".cpp", ".cxx", ".hpp"}
PIECE = re.compile(r'"(?:[^"\\]|\\.)*"' r"|'(?:[^'\\]|\\.)*'" r"|`(?:[^`\\$]|\$(?!\{)|\$\{[^`{}'\"]*\})*`"
                   r"|//.*|/\*.*?\*/")
TAGS = re.compile(r"</(?=[A-Za-z>])|/>")
PROSE = re.compile(r"\s*//\s+[A-Za-z][A-Za-z0-9 ,.'!?()-]*\s*")
TOOL = re.compile(r"lint|ignore|enable|disable|jshint|jscs|prettier|istanbul|coverage|webpack|\bvite\b|noinspection"
                  r"|clang|cppcheck|coverity|falls? ?through|^\s*//\s*(?:end)?region\b|sonar|generated|\bbiome|\bdeno\b|nosem|nosec|lgtm"
                  r"|skipcq|nopmd|codeql|gitleaks", re.I)
LIMIT = 4_000_000  # shortcut: larger runs are not aligned and stay visible


def known_lines(lines):
    """How many lines from the top surely start outside any string or template literal."""
    inside, opening = False, 0
    for at, line in enumerate(lines):
        rest = line
        if inside:
            _, closed, rest = line.partition("*/")
            if not closed:
                continue
            inside = False
        bare = PIECE.sub(" ", rest)
        if re.search(r"""["'`]""", bare) or re.search(r'R"|"""', rest):
            return at
        code, opened, _ = bare.partition("/*")
        if "/" in TAGS.sub(" ", code) and re.search(r"""["'`]|/\*|//""", rest):
            return at  # could be a regular expression hiding a quote
        if opened and code.strip(" \t{"):
            return at  # a comment that starts behind something, or visible text such as image/*
        inside, opening = bool(opened), at
    return opening if inside else len(lines)


def fold_braces(files):
    for file in files:
        if ext(file) not in BRACES or file["old_text"] is None or not file["old"] or not file["new"]:
            continue
        trust = {"-": known_lines(file["old_text"]), "+": known_lines(file["new_text"])}
        whole = "\n".join(file["old_text"] + file["new_text"])
        # In JSX a line starting with // is visible text; in Go, comments can hold C code or test output.
        plain = not re.search(r"</|/>|import \"C\"|//\s*(unordered )?output:", whole, re.I)
        for run in file["runs"]:
            lines = run["old"] + run["new"]
            if not is_open(lines) or any(x["no"] > trust[x["side"]] for x in lines):
                continue
            if plain and all(_is_prose(x["text"]) and not _joined(file, x) for x in lines):
                fold(lines, "comment", "Only // comments differ",
                     ["Every line is a plain sentence after //", "None of them looks like a tool instruction"])
            else:
                _fold_indent(run)


def _joined(file, x):
    """Is this line glued to the one above it by a backslash?"""
    text = file["old_text" if x["side"] == "-" else "new_text"]
    return x["no"] > 1 and text[x["no"] - 2].rstrip().endswith("\\")


def _is_prose(text):
    return not text.strip() or bool(PROSE.fullmatch(text)) and not TOOL.search(text)


def _fold_indent(run):
    old, new = ([x["text"].strip(" \t\r") for x in run[side]] for side in ("old", "new"))
    if len(old) * len(new) > LIMIT:
        return
    same = []
    for a, b, size in SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks():
        for k in range(size):
            text = old[a + k]
            if text and not text.endswith("\\") and not re.match(r"//\S", text):
                same += [run["old"][a + k], run["new"][b + k]]
    fold(same, "format", "Only the space at the start or end of the line differs",
         ["Same text once spaces and tabs at both ends are removed", "Same order as before",
          "Not inside a string or template that spans lines"])


def fold_blank(files):
    """Blank lines, judged last because moved code usually takes its blank lines along."""
    for file in files:
        if file["old_text"] is None or ext(file) not in BRACES | {".py", ".pyi"}:
            continue
        safe = {"-": _blank_ok(file, file["old_text"]), "+": _blank_ok(file, file["new_text"])}
        for run in file["runs"]:
            blank = [x for x in run["old"] + run["new"] if x["state"] == "read" and x["no"] in safe[x["side"]]]
            fold(blank, "format", "Blank lines",
                 ["Not inside a string", "Not after a line ending in a backslash", "Not next to a // comment"])


def _blank_ok(file, lines):
    """Numbers of the blank lines that cannot matter."""
    from .pyfacts import string_lines
    if ext(file) in BRACES:
        end, banned = 0 if 'import "C"' in lines else known_lines(lines), set()
    else:
        banned = string_lines(lines)
        end = 0 if banned is None else len(lines)
    near_no = ("//", "#") if any(x.startswith("# ///") for x in lines) else "//"
    ok = set()
    for at in range(end):
        near = lines[max(at - 1, 0):at + 2]
        if not lines[at].strip(" \t\r") and at + 1 not in (banned or ()) \
                and not any(x.rstrip().endswith("\\") or x.lstrip().startswith(near_no) for x in near):
            ok.add(at + 1)
    return ok
