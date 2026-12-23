# Author: Minakus
"""A person's git settings, and the way the diff is asked for, must not switch a check off."""
import subprocess

import pytest
from helpers import change, folded, run_git, shown, start, write
from skimmap import gitio
from skimmap.cli import build, main

FEE = "def late_fee(d):\n    return d * 2\n"
BEFORE = {"shop/invoice.py": FEE + "\n\nX = 1\n", "shop/fees.py": "Y = 1\n", "shop/cli.py": "from shop.invoice import late_fee\n"}
AFTER = {"shop/invoice.py": "X = 1\n", "shop/fees.py": "Y = 1\n\n\n" + FEE}
FIXED = {"shop/cli.py": "from shop.fees import late_fee\n"}
SETTINGS = ["grep.lineNumber=true", "grep.column=true", "color.ui=always", "color.grep=always", "grep.patternType=fixed",
            "grep.fullName=true", "diff.context=0", "diff.interHunkContext=9", "diff.suppressBlankEmpty=true", "diff.noprefix=true",
            "diff.mnemonicPrefix=true", "diff.relative=true", "core.quotePath=true", "diff.algorithm=patience", "diff.colorMoved=zebra"]


@pytest.mark.parametrize("setting", SETTINGS)
def test_personal_git_settings_do_not_hide_an_importer(tmp_path, setting):
    start(tmp_path, BEFORE)
    run_git(tmp_path, "config", *setting.split("="))
    assert "def late_fee(d):" in shown(change(tmp_path, AFTER))


@pytest.mark.parametrize("revs", [["HEAD~2", "HEAD~1"], ["HEAD~2..HEAD~1"], ["HEAD~2...HEAD~1"], ["HEAD~1^!"]], ids=" ".join)
def test_an_older_commit_is_judged_by_its_own_files(tmp_path, revs):
    start(tmp_path, BEFORE)
    for files in (AFTER, FIXED):
        write(tmp_path, files)
        run_git(tmp_path, "commit", "-q", "-a", "-m", "next")
    assert "def late_fee(d):" in shown(build(gitio.diff(revs, tmp_path), revs, tmp_path))


def test_the_page_says_which_files_it_checked(tmp_path, monkeypatch):
    start(tmp_path, BEFORE)
    change(tmp_path, AFTER | FIXED)
    monkeypatch.chdir(tmp_path)
    assert main(["HEAD"]) == 0
    assert "were read from your working copy" in (tmp_path / "skimmap.html").read_text(encoding="utf-8")


def test_a_renamed_file_with_only_folded_lines_still_gets_a_stop(tmp_path):
    start(tmp_path, {"test_a.py": "".join(f"def test_{n}():\n    assert {n} == {n}\n\n\n" for n in range(9)) + "# the old words here\n"})
    text = (tmp_path / "test_a.py").read_text()
    result = change(tmp_path, {"test_a.py": None, "checks_a.py": text.replace("the old", "some new")})
    assert folded(result) and [s["why"] for s in result["stops"]] == ["renamed from test_a.py to checks_a.py"]


def test_a_mode_change_is_shown_next_to_other_stops(tmp_path):
    start(tmp_path, {"run.sh": "echo 1\n"})
    (tmp_path / "run.sh").write_text("echo 2\n", newline="\n")
    subprocess.run(["git", "add", "run.sh"], cwd=tmp_path, check=True)
    run_git(tmp_path, "update-index", "--chmod=+x", "run.sh")
    revs = ["--cached", "HEAD"]
    why = [s["why"] for s in build(gitio.diff(revs, tmp_path), (), tmp_path)["stops"]]
    assert any("file mode changed from 100644 to 100755" in w for w in why) and len(why) == 2
