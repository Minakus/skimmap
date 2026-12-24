# Author: Minakus
"""What the files around a change may do to the answer, and what they may not."""
import re

import pytest
from helpers import change, compare, glanced, run_git, shown, start, write
from skimmap import gitio
from skimmap.cli import build, main
from skimmap.world import is_page

USER = {"a.py": "def get_user(n):\n    return n\n", "b.py": "from a import get_user\n\nprint(get_user(1))\n"}
CUSTOMER = {name: text.replace("get_user", "load_customer") for name, text in USER.items()}
FEE = "def late_fee(d):\n    return d * LIMIT\n"
MOVE = ({"shop/old.py": "from shop.conf import LIMIT\n\n\n" + FEE + "\n\nX = 1\n", "shop/new.py": "from shop.conf import LIMIT\n\nY = LIMIT\n",
         "shop/conf.py": "LIMIT = 2\n"},
        {"shop/old.py": "from shop.conf import LIMIT\n\n\nX = 1\n", "shop/new.py": "from shop.conf import LIMIT\n\nY = LIMIT\n\n\n" + FEE})


@pytest.mark.parametrize("name", ["skimmap.html", "review.htm", "docs/my map.html", "notes"])
def test_a_page_from_the_last_run_does_not_change_the_answer(tmp_path, monkeypatch, capsys, name):
    start(tmp_path, USER)
    write(tmp_path, CUSTOMER)
    (tmp_path / "docs").mkdir()
    monkeypatch.chdir(tmp_path)
    said = []
    for page in (name, name, "second.html", name):
        assert main(["HEAD", "-o", page]) == 0
        said.append(capsys.readouterr().out.rpartition("\nMap:")[0])
    assert "Read 0, glance at 6" in said[0] and len(set(said)) == 1


@pytest.mark.parametrize("revs", [["HEAD"], ["HEAD~1"], ["HEAD~1..HEAD"]], ids=" ".join)
def test_a_page_that_was_committed_uses_no_names(tmp_path, monkeypatch, revs):
    start(tmp_path, USER)
    write(tmp_path, CUSTOMER)
    monkeypatch.chdir(tmp_path)
    assert main(["HEAD"]) == 0
    if revs == ["HEAD"]:
        run_git(tmp_path, "add", "skimmap.html")
        run_git(tmp_path, "commit", "-q", "-m", "page only")
    else:
        run_git(tmp_path, "add", "-A")
        run_git(tmp_path, "commit", "-q", "-m", "all")
    result = build(gitio.diff(revs, tmp_path), revs, tmp_path)
    assert result["count"]["glance"] == 6 and result["count"]["suspect"] == 0


@pytest.mark.parametrize("name, text", [
    ("index.html", "<!doctype html>\n<script>get_user(1)</script>\n"),
    ("tool.js", 'const head = \'<meta name="generator" content="skimmap">\';\nget_user(head);\n'),
    ("view.html", '<!doctype html>\n<meta name="generator" content="skimmap">\n<title>%%title%%</title>\n<script>get_user(1)</script>\n'),
])
def test_other_files_that_use_the_name_still_count(tmp_path, name, text):
    assert f"still used in {name}" in compare(tmp_path, USER | {name: text}, CUSTOMER)["stops"][0]["why"]


def test_no_file_of_skimmap_itself_passes_for_a_page():
    for path in (gitio.os.path.dirname(gitio.__file__), gitio.os.path.dirname(__file__)):
        for name in gitio.os.listdir(path):
            if name.endswith((".py", ".html")):
                with open(gitio.os.path.join(path, name), encoding="utf-8") as handle:
                    assert not is_page(handle.read()), name


QUIET = {"NOTES.txt": "hello\nworld\n", "logo.png": b"\x89PNG\x00\x01\x02", "tool.sh": "echo 1\n", "lib/part.py": "def part():\n    return 1\n"}


@pytest.mark.parametrize("name, fresh", [("NOTES.txt", "NOTES2.txt"), ("logo.png", "img/brand.png"), ("lib/part.py", "lib/piece.py"), ("tool.sh", None)])
@pytest.mark.parametrize("before, after", [(USER, CUSTOMER), MOVE], ids=["rename", "move"])
def test_a_file_without_changed_content_switches_nothing_off(tmp_path, before, after, name, fresh):
    start(tmp_path, before | QUIET)
    if fresh:
        write(tmp_path, {fresh: QUIET[name], name: None})
    else:
        run_git(tmp_path, "update-index", "--chmod=+x", name)
    result = change(tmp_path, after)
    assert result["tree"] == "" and result["count"]["suspect"] == 0 and glanced(result)
    assert [s["why"] for s in result["stops"]] == [f"renamed from {name} to {fresh}" if fresh else "file mode changed from 100644 to 100755"]


@pytest.mark.parametrize("name, fresh, text", [
    ("cli.py", "main.py", "from a import get_user\n\nget_user(2)\n"),
    ("web/x.js", "web/y.js", "call('get_user')\n"),
    ("jobs.txt", "tasks.txt", "a.get_user daily\n"),
])
def test_a_renamed_file_that_still_uses_the_old_name_is_noticed(tmp_path, name, fresh, text):
    result = compare(tmp_path, USER | {name: text}, CUSTOMER | {name: None, fresh: text})
    assert f"`get_user` is still used in {fresh}" in result["stops"][0]["why"] and result["count"]["glance"] == 0


def test_a_renamed_file_that_still_imports_from_the_old_place_is_noticed(tmp_path):
    text = "from shop.old import late_fee\n\nprint(late_fee(1))\n"
    result = compare(tmp_path, MOVE[0] | {"cli.py": text}, MOVE[1] | {"cli.py": None, "main.py": text})
    assert "main.py may still take `late_fee` from shop/old.py" in result["stops"][0]["why"]


def test_two_files_that_swap_names_change_what_a_moved_function_reads(tmp_path):
    before = MOVE[0] | {"shop/spare.py": "# Limits for the other shop, in days and not in weeks\nLIMIT = 9\n",
                        "shop/new.py": "from shop.spare import LIMIT\n\nY = LIMIT\n"}
    after = MOVE[1] | {"shop/conf.py": None, "shop/spare.py": None, "shop/limits.py": before["shop/spare.py"], "shop/base.py": before["shop/conf.py"],
                       "shop/old.py": MOVE[1]["shop/old.py"].replace("shop.conf", "shop.base"),
                       "shop/new.py": MOVE[1]["shop/new.py"].replace("shop.conf", "shop.limits")}
    assert "`LIMIT` may not be the same thing in shop/new.py" in " ".join(s["why"] for s in compare(tmp_path, before, after)["stops"])


def test_one_doubt_about_many_functions_is_told_once(tmp_path):
    body = "\n\n".join(f"def job_{n}(a):\n    return a + {n}\n" for n in range(21))
    start(tmp_path, {"a.py": "X = 1\n\n\n" + body, "b.py": "Y = 1\n"})
    write(tmp_path, {"a.py": "X = 1\n", "b.py": "Y = 1\n\n\n" + body})
    data = gitio.diff(["HEAD"], tmp_path)
    write(tmp_path, {"b.py": "Y = 2\n"})  # now nothing matches the diff, so the other files cannot be checked
    result = build(data, (), tmp_path)
    assert result["tree"] is None and result["count"]["suspect"] == 84
    for stop in result["stops"]:
        assert len(re.findall("could not be checked", stop["why"])) == 1 and "20 more" in stop["why"] and len(stop["why"]) < 250


def test_a_diff_with_moves_can_be_read_without_its_repository(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "out").mkdir()
    script = "export function f(a) {\n  return a + 1;\n}\n"
    start(tmp_path / "in", MOVE[0] | {"a.py": "from shop.conf import LIMIT\n\n\n" + FEE, "web/a.js": script})
    write(tmp_path / "in", MOVE[1] | {"a.py": None, "b.py": "from shop.conf import LIMIT\n\nZ = 1\n\n\n" + FEE, "web/a.js": None, "web/b.js": "export const x = 1;\n" + script})
    run_git(tmp_path / "in", "add", "-A", "-N")
    result = build(gitio.diff(["HEAD", "--no-renames"], tmp_path / "in"), (), tmp_path / "out")
    why = " ".join(s["why"] for s in result["stops"])
    assert result["count"]["glance"] == 0 and result["blind"] and "`late_fee` moved from a.py" in why and "`f` moved from web/a.js" in why
