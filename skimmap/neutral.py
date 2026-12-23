# Author: Minakus
"""Formatting and comment changes in Python and JSON, proven by parsing.

The proof: put only the folded lines into the old file and it still parses to the same tree; take only
the folded lines out of the new file and that still parses to the same tree. So everything that changes
what the program means is in the lines that stay visible.
"""
import ast
import io
import json
import re
import tokenize
import warnings

from .model import ext, fold, open_parts, splice, suspect, texts

BUDGET = 400  # shortcut: parses per file; runs left over stay visible, raise it if big reformats need it
TOOL = re.compile(r"#!|# ///|coding[:=]|type:|noqa|pragma|fmt:|nosec|nopep8|nosonar|cython|distutils"
                  r"|\b(?:pylint|isort|pyright|mypy|ruff|flake8|yapf|black|ty|codespell)\s*:|language_level|^#\s*(?:end)?region\b|%%|pyre|pytype|nosem|lgtm"
                  r"|^#\s*(?:(?-i:MAGIC|COMMAND|DBTITLE)|databricks|[!%+])|codeql|skipcq|noinspection|sourcery|airflow|\bdag\b|no.?cover|[:\[-]\s*(?:ignore|allow|disable|enable|skip)", re.I)
CANNOT_PARSE = (SyntaxError, ValueError, RecursionError, MemoryError)


def python_tree(lines):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            return ast.parse("\n".join(lines) + "\n")
        except CANNOT_PARSE:
            return None


def python_form(lines):
    tree = python_tree(lines)
    try:
        return tree and ast.dump(tree)
    except RecursionError:
        return None


def json_form(lines):
    """Key order, repeated keys and the spelling of numbers all count as content."""
    try:
        data = json.loads("\n".join(lines), object_pairs_hook=lambda pairs: ("object", pairs),
                          parse_int=lambda s: ("number", s), parse_float=lambda s: ("number", s))
    except CANNOT_PARSE:
        return None
    return repr(data)


def python_comments(lines):
    """Map line number -> comment text, or None if the file cannot be tokenized."""
    found = {}
    try:
        for tok in tokenize.generate_tokens(io.StringIO("\n".join(lines) + "\n").readline):
            if tok.type == tokenize.COMMENT:
                found[tok.start[0]] = tok.string.rstrip()
    except (tokenize.TokenError, *CANNOT_PARSE):
        return None
    return found


def neutral_parts(file, form, rename=None):
    """The parts of the diff that can be applied to the old file and removed from the new one without a trace.

    A part is (old position, old lines, new position, new lines). `rename` maps old text to new names first.
    """
    def was(lines):
        return [rename(t) for t in texts(lines)] if rename else texts(lines)

    old, new = [rename(t) for t in file["old_text"]] if rename else file["old_text"], file["new_text"]
    want_old, want_new, left = form(old), form(new), [BUDGET]
    if want_old is None or want_new is None:
        return []

    def same(parts):
        left[0] -= 2
        return (form(splice(old, [(at, len(a), texts(b)) for at, a, _, b in parts])) == want_old
                and form(splice(new, [(at, len(b), was(a)) for _, a, at, b in parts])) == want_new)

    def search(parts):
        if not parts or left[0] <= 0:
            return []
        if same(parts):
            return parts
        if len(parts) == 1:
            i, a, j, b = parts[0]
            half = len(a) // 2
            if len(a) != len(b) or not half:
                return []
            return search([(i, a[:half], j, b[:half])]) + search([(i + half, a[half:], j + half, b[half:])])
        half = len(parts) // 2
        return search(parts[:half]) + search(parts[half:])

    kept = search([part for run in file["runs"] for part in open_parts(run)])
    return kept if same(kept) else []


def fold_neutral(files):
    for file in files:
        if file["old_text"] is None or not file["old"] or not file["new"]:
            continue
        if ext(file) == ".json":
            for _, old, _, new in neutral_parts(file, json_form):
                fold(old + new, "format", "Same JSON data, different layout",
                     ["The old file with only the folded lines applied parses to the same data",
                      "Key order, repeated keys and number spelling were compared too"])
        elif ext(file) in (".py", ".pyi"):
            fold_python(file)


def fold_python(file, rename=None, names=""):
    """Fold what leaves the syntax tree alone. With `rename`, names that were safely renamed count as equal."""
    old_notes, new_notes = python_comments(file["old_text"]), python_comments(file["new_text"])
    if old_notes is None or new_notes is None:
        return
    script = any(x.startswith("# ///") for x in file["old_text"] + file["new_text"])
    checks = ["The old file with only the folded lines applied has the same syntax tree",
              "The new file with only the folded lines undone has the same syntax tree"]
    for _, old, _, new in neutral_parts(file, python_form, rename):
        was = [old_notes[x["no"]] for x in old if x["no"] in old_notes]
        now = [new_notes[x["no"]] for x in new if x["no"] in new_notes]
        if any(TOOL.search(note) for note in was + now) or script and (was != now or any(
                x["text"].strip()[:1] in ("", "#") for x in old + new)):
            suspect(old + new, "This comment may be an instruction to a tool, not just text")
        elif rename:
            also = "the layout" if [rename(note) for note in was] == now else "a comment"
            fold(old + new, "rename", f"{names}, and {also} changed", checks)
        elif was == now:
            fold(old + new, "format", "Same Python code, different layout", [*checks, "No comment changed"])
        else:
            fold(old + new, "comment", "Only comments differ",
                 [*checks, "No comment looks like a tool instruction (noqa, type:, pragma, ...)"])
