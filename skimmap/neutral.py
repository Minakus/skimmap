# Author: Minakus
"""The proof behind every fold: layout and plain comments in Python and JSON, checked by parsing.

The proof: put only the folded lines into the old file, and take only the folded lines out of the new one. Both
times the file must keep the same tokens and the same syntax tree (for JSON: the same data). So whatever changes
the program is in the lines that stay on the page.
"""
import ast
import io
import json
import re
import tokenize
import warnings
from functools import lru_cache

from .model import ext, fold, open_parts, splice, texts

BUDGET = 400  # shortcut: parses per file; what is left over stays visible, raise it if big reformats need it
CANNOT_PARSE = (SyntaxError, ValueError, RecursionError, MemoryError)
# Comments that surely talk to a tool. They go to the top. The list may miss some, so it never decides a fold.
TOOL = re.compile(r"#!|# ///|coding[:=]|type:|noqa|pragma|fmt:|nosec|nopep8|nosonar|cython|distutils|language_level|%%"
                  r"|\b(?:pylint|isort|pyright|mypy|ruff|flake8|yapf|black|ty|codespell|autopep8|nuitka[\w-]*)\s*:|pyre|pytype"
                  r"|^#\s*(?:(?:end)?region\b|\||(?-i:MAGIC|COMMAND|DBTITLE)|databricks|[!%+])|codeql|skipcq|noinspection|nosem|lgtm"
                  r"|\w+ignore\b|gitleaks|trufflehog|semgrep|checkov|bandit|sourcery|airflow|\bdag\b|no.?cover|[:\[-]\s*(?:ignore|allow|disable|enable|skip)", re.I)
# A comment is plain only if it reads like a sentence: three words or more, and no sign that tools use.
PLAIN = re.compile(r"# [A-Z]?[a-z']+,?(?: (?:[A-Z]?[a-z']+|[A-Z]|\d+)[,.!?]?){2,}")


def python_tree(lines):
    return _tree("\n".join(lines) + "\n")


@lru_cache(maxsize=256)
def _tree(text):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse(text)
        except CANNOT_PARSE:
            return None


def tree_form(lines):
    tree = python_tree(lines)
    try:
        return tree and ast.dump(tree)
    except RecursionError:
        return None


def _tokens(lines):
    """Everything Python reads, with f-strings kept as raw text. Comments and blank lines are left out."""
    skip = (tokenize.COMMENT, tokenize.NL, tokenize.ENDMARKER)
    empty = (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)
    out, depth, start = [], 0, None
    for tok in tokenize.generate_tokens(io.StringIO("\n".join(lines) + "\n").readline):
        kind = tokenize.tok_name[tok.type]
        if kind in ("FSTRING_START", "TSTRING_START"):
            start, depth = start if depth else tok.start, depth + 1
        elif kind in ("FSTRING_END", "TSTRING_END"):
            depth -= 1
            if not depth:
                (a, b), (c, d) = start, tok.end
                rows = lines[a - 1:c]
                rows[-1] = rows[-1][:d]
                out.append(("F", "\n".join([rows[0][b:], *rows[1:]])))
        elif not depth and tok.type not in skip:
            out.append((kind, "" if tok.type in empty else tok.string))
    return out


def python_form(lines):
    tree = tree_form(lines)
    try:
        return tree and (tree, _tokens(lines))
    except (tokenize.TokenError, *CANNOT_PARSE):
        return None


def json_form(lines):
    """Key order, repeated keys and the spelling of numbers all count as content."""
    text = "\n".join(lines)
    if re.search("[\udc80-\udcff]", text):
        return None  # a byte that is not UTF-8 looks like an escape once it is decoded
    try:
        data = json.loads(text, object_pairs_hook=lambda pairs: ("object", pairs),
                          parse_int=lambda s: ("number", s), parse_float=lambda s: ("number", s))
    except CANNOT_PARSE:
        return None
    return repr(data)


def python_comments(lines):
    """Map line number -> comment text, or None if the file cannot be tokenized."""
    try:
        return {tok.start[0]: tok.string.rstrip() for tok in tokenize.generate_tokens(
            io.StringIO("\n".join(lines) + "\n").readline) if tok.type == tokenize.COMMENT}
    except (tokenize.TokenError, *CANNOT_PARSE):
        return None


def _bare(lines, form):
    """What must be equal for `form` to be equal, without parsing. None if a quick look cannot tell."""
    text = "".join(re.sub(r"#[^'\"]*$", "", x) for x in lines)  # no quote after the #: a comment, or a line of a long string
    if form is json_form or "#" in text or "\\" in text:
        return None
    return re.sub(r"\s" if form is python_form else r"[\s\"'(),]", "", text)


def _halves(part):
    i, a, j, b = part
    half = len(a) // 2
    return [(i, a[:half], j, b[:half]), (i + half, a[half:], j + half, b[half:])] if half and len(a) == len(b) else []


def neutral_parts(file, form, parts, done=(), rename=None):
    """Those parts of the diff that leave `form` alone, together with the parts in `done`.

    A part is (old position, old lines, new position, new lines). `rename` maps old text to new names first.
    """
    if not parts:
        return []

    def was(lines):
        return [rename(t) for t in texts(lines)] if rename else texts(lines)

    old, new = [rename(t) for t in file["old_text"]] if rename else file["old_text"], file["new_text"]
    want_old, want_new, left = form(old), form(new), [BUDGET]
    if want_old is None or want_new is None:
        return []

    def same(some):
        left[0] -= 2
        some = [*done, *some]
        return (form(splice(old, [(at, len(a), texts(b)) for at, a, _, b in some])) == want_old
                and form(splice(new, [(at, len(b), was(a)) for _, a, at, b in some])) == want_new)

    def pieces(part):
        """Halve a part that cannot be neutral until its halves could be. A look at the text is enough, so nobody parses for it."""
        i, a, j, b = part
        one, two = _bare(was(a), form), _bare(texts(b), form)
        if None in (one, two) or one == two:
            return [part]
        return [piece for half in _halves(part) for piece in pieces(half)]

    def search(some):
        if not some or left[0] <= 0:
            return []
        if same(some):
            return some
        if len(some) == 1:
            return [part for half in _halves(some[0]) for part in search(pieces(half))]
        half = len(some) // 2
        return search(some[:half]) + search(some[half:])

    kept = search([piece for part in parts for piece in pieces(part)])
    return kept if same(kept) else []


def fold_json(files):
    for file in files:
        if ext(file) == ".json" and file["old_text"] is not None and file["old"] and file["new"]:
            parts = [part for run in file["runs"] for part in open_parts(run)]
            for _, old, _, new in neutral_parts(file, json_form, parts):
                fold(old + new, "format", "Same JSON data, other layout",
                     ["Old file with only the folded lines put in: same data. New file with only the folded lines taken out: same data",
                      "Compared: key order, repeated keys, and how numbers are written"])
