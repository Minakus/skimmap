# Author: Minakus
"""The page itself: its sentences, its long lines, and its keys."""
import os
import re
import shutil
import subprocess
from html import unescape

import pytest
from helpers import compare
from skimmap.cli import headline, summary
from skimmap.order import KINDS
from skimmap.page import render, write_page
from skimmap.rows import _marked


def plain(html):
    return unescape(re.sub(r"<[^>]*>", "", html))


def page_of(folder, before, after):
    folder.mkdir()
    result = compare(folder, before, after)
    return plain(render(result, headline(result), KINDS)), summary(result)


def test_one_of_everything_is_singular(tmp_path):
    page, _ = page_of(tmp_path / "one", {"a.js": "let a = 1;\n", "b.py": "x = 1\n", "c.py": "y = 1\n"},
                      {"a.js": "let a = 1; \n", "b.py": "x = 1\n\n", "c.py": "y = 1\nz = 1\n"})
    assert "Read 1 line, in 1 stop," in page and "Glance at 1 summary that stands for 2 lines." in page and "Skip 1 line." in page
    page, _ = page_of(tmp_path / "two", {"a.js": "let a = 1;\n\nlet b;\n"}, {"a.js": "let a = 1;\nlet b;\n"})
    assert "Glance at 1 summary that stands for 1 line. It looks mechanical" in page and "Skip 0 lines." in page


def test_many_stay_plural(tmp_path):
    page, said = page_of(tmp_path / "one", {"a.js": "let a = 1;\n", "a.py": "f(a, 'b')\n"}, {"a.js": "let a = 1; \n", "a.py": 'f(a, "b")\n'})
    assert "Glance at 2 summaries that stand for 4 lines. They look mechanical" in page and "4 changed lines" in said


def test_one_changed_line_in_the_terminal(tmp_path):
    assert "\n1 changed line\n" in page_of(tmp_path / "one", {"a.py": "x = 1\n"}, {"a.py": "x = 1\ny = 2\n"})[1]


LONG = ";".join(f"var v{n}=f({n},'k{n % 7}')" for n in range(2500))


@pytest.mark.parametrize("name, new, marks", [
    ("one number", LONG.replace("f(1200,", "f(1201,"), [["1200"], ["1201"]]),
    ("both ends", LONG.replace("v0=", "w0=").replace("f(2499,", "f(7,"), [["v0", "2499"], ["w0", "7"]]),
    ("text added", LONG.replace("v900=", "v900=1+"), [[], ["1+"]]),
    ("text removed", LONG.replace("var v900=f(900,'k4');", ""), None),
    ("end cut off", LONG[:-9], None),
    ("one repeated word", None, None),
])
def test_a_small_change_in_a_long_line_is_marked_and_short(name, new, marks):
    old = LONG if new else "x=1;" * 9000
    new = new or "x=1;" * 4500 + "x=2;" + "x=1;" * 4499
    got = _marked(old, new)
    found = [re.findall(r"<mark>(.*?)</mark>", side) for side in got]
    assert any(found) and (marks is None or found == marks)
    for whole, side in zip((old, new), got):
        assert len(side) < 4000 and "did not change" in side
        # what is left out is counted, so nothing can disappear
        left_out = sum(int(n.replace(",", "")) for n in re.findall(r'<span class="cut">([\d,]+) ', side))
        assert len(plain(re.sub(r'<span class="cut">.*?</span>', "", side))) + left_out == len(whole)


def test_long_lines_with_little_in_common_are_shown_whole():
    new = ";".join(f"let q{n}=g[{n + 5000}]" for n in range(2500))
    assert [plain(x) for x in _marked(LONG, new)] == [LONG, new]


def test_short_lines_are_never_shortened():
    assert _marked("total = price * 2", "total = price * 3") == ["total = price * <mark>2</mark>", "total = price * <mark>3</mark>"]


def browser():
    places = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    return next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chrome"))), None) or next(filter(os.path.exists, places), None)


# Each step is a key, or "top" to scroll back to the start. The result is the list of stops marked as read.
KEYS = [("jjjjx", ["stop-4"]), ("jjjjjjx", ["stop-6"]), ("jjjjjkx", ["stop-4"]), ("jx", ["stop-1"]), ("jjx", ["stop-2"]),
        ("jjjjjj^x", []), ("jjjjjj^jx", ["stop-1"]), ("jjjjjjxkx", ["stop-6", "stop-5"])]


@pytest.mark.skipif(not browser(), reason="needs Chrome or Edge")
def test_keys_act_on_the_stop_that_has_the_focus(tmp_path):
    names = [f"f{n}.py" for n in range(6)]
    result = compare(tmp_path, {n: "x = 1\n" for n in names}, {n: "x = 2\n" for n in names})
    path = tmp_path / "map.html"
    write_page(result, str(path), headline(result), KINDS)
    probe = """<script>
    const seen = [];
    for (const keys of %s) {
      done = new Set(); document.activeElement.blur(); scrollTo(0, 0);
      for (const key of keys) key === '^' ? scrollTo(0, 0) : dispatchEvent(new KeyboardEvent('keydown', { key }));
      seen.push([...done]);
    }
    document.body.innerHTML = '<pre>' + JSON.stringify(seen) + '</pre>';
    </script></body>""" % [k for k, _ in KEYS]
    path.write_text(path.read_text(encoding="utf-8").replace("</body>", probe), encoding="utf-8")
    out = subprocess.run([browser(), "--headless", "--disable-gpu", "--no-sandbox", "--no-first-run", f"--user-data-dir={tmp_path / 'profile'}", "--window-size=1280,900",
                          "--dump-dom", path.as_uri()], capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
    if not out:
        pytest.skip("the browser did not start")
    assert unescape(re.search("<pre>(.*?)</pre>", out)[1]) == str([v for _, v in KEYS]).replace("'", '"').replace(", ", ",")
