# Author: Minakus
"""Edge cases of the skip pile that a fresh reviewer found, and the harmless twins that should still be skipped."""
import pytest
from helpers import compare, folded, glanced, shown

SCRIPT = '# /// script\n# requires-python = ">=3.12"\n#\n# dependencies = ["requests"]\n# ///\nx = 1\n'
CELL = "# %% [markdown]\n# the first line of text\n# the second line of text\nx = 1\n"
NOQA = "if x:\n    a = 1\n\n    b = 2  # noqa\n"

NEVER = [
    ("JSON escape became a raw byte", "a.json", '{"a": "\\udce9", "b": 1}\n', b'{"a": "\xe9", "b": 1}\n'),
    ("JSON raw byte became an escape", "a.json", b'{"a": "\x80", "b": 1}\n', '{"a": "\\udc80", "b": 1}\n'),
    ("blank line after a bare # in a script block", "s.py", SCRIPT, SCRIPT.replace("#\n# dep", "#\n\n# dep")),
    ("sentence inside a script block", "s.py", SCRIPT, SCRIPT.replace("#\n# dep", "#\n# we need the web here\n# dep")),
    ("bare # added to a script block", "s.py", SCRIPT, SCRIPT.replace("# ///\nx", "#\n# ///\nx")),
    ("text of a notebook cell", "n.py", CELL, CELL.replace("second line", "third line")),
    ("blank line in a notebook cell", "n.py", CELL, CELL.replace("# the second", "\n# the second")),
    ("space in a file with an odd encoding", "u.py", "# coding: utf-7\nx = 5 +ACs-1\n", "# coding: utf-7\nx = 5 +ACs -1\n"),
    ("backslash above the encoding line", "u.py", "\n# coding: latin-1\nx = '\u00e4'\n", "\\\n# coding: latin-1\nx = '\u00e4'\n"),
    ("tool word inside a sentence", "k.py", "K = 1\n", "K = 1  # this is fine ggignore\n"),
    ("half of a joint change", "h.py", NOQA, NOQA.replace("    ", "  ")),
]
STILL = [
    ("sentence added above code", "a.py", "x = 1\ny = 2\n", "x = 1\n# we need the web here\ny = 2\n"),
    ("sentence removed", "a.py", "x = 1\n# we need the web here\ny = 2\n", "x = 1\ny = 2\n"),
    ("two paragraphs with a bare # between them", "a.py", "# one two three\n#\n# four five six\nx = 1\n", "# one two three\n#\n# four five seven\nx = 1\n"),
    ("UTF-8 named in the encoding line", "a.py", "# -*- coding: utf-8 -*-\n\nx = [1,2]\n", "# -*- coding: utf-8 -*-\n\nx = [1, 2]\n"),
    ("tabs to spaces", "a.py", "if x:\n\ta = 1\n\tb = 2\n", "if x:\n    a = 1\n    b = 2\n"),
    ("JSON escape spelled as the letter", "a.json", '{"a": "\\u00e4"}\n', '{"a": "\u00e4"}\n'),
]


@pytest.mark.parametrize("name, before, after", [c[1:] for c in NEVER], ids=[c[0] for c in NEVER])
def test_never_skipped(tmp_path, name, before, after):
    result = compare(tmp_path, {name: before}, {name: after})
    assert folded(result) == [] and shown(result) + glanced(result)


@pytest.mark.parametrize("name, before, after", [c[1:] for c in STILL], ids=[c[0] for c in STILL])
def test_still_skipped(tmp_path, name, before, after):
    result = compare(tmp_path, {name: before}, {name: after})
    assert shown(result) + glanced(result) == [] and folded(result)
