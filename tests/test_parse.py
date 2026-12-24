# Author: Minakus
"""Odd input: the parser must count every line, or refuse with a clear message."""
import subprocess

import pytest
from helpers import change, compare, folded, lines, run_git, shown, start, write
from skimmap import gitio
from skimmap.cli import build, main
from skimmap.parse import parse

HEAD = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n"


def test_empty_diff_has_no_lines():
    assert parse(b"") == []


@pytest.mark.parametrize("data, message", [
    (b"hello\n", "no `diff --git` header"),
    (HEAD.encode() + b"@@ -1,2 +1,2 @@\n-a\n", "cut off"),
    (HEAD.encode() + b"@@ -1 +1 @@\n-a\nnot a diff line\n", "cut off or damaged"),
    (HEAD.encode() + b"@@ what @@\n", "broken hunk header"),
    (b"diff --cc x.py\nindex 1,2..3\n", "merge diff"),
    (b"diff --git a/x.py b/y.py\nsimilarity index 90%\n", "a file has no name"),
    (b"\x1b[1mdiff --git a/x b/x\x1b[m\n", "colour codes"),
])
def test_bad_input_is_refused(data, message):
    with pytest.raises(ValueError, match=message):
        parse(data)


def test_a_cut_is_noticed_wherever_it_can_be(tmp_path):
    """Cut the diff after every byte. What is still accepted must end together with a file or a block of lines."""
    many = "".join(f"row {n}\n" for n in range(40))
    start(tmp_path, {"both.txt": many, "bin.dat": b"\0\1", "gone.txt": "a\n", "gone_empty.txt": "", "mode.sh": "echo\n",
                     "old name.txt": "one\ntwo\nthree\n", "edit.txt": many.replace("row", "line"), "\u00e4.txt": "1\n2\n3\n"})
    write(tmp_path, {"both.txt": many.replace("row 3\n", "row three\n").replace("row 30\n", "row thirty\n"), "bin.dat": b"\0\2", "gone.txt": None,
                     "gone_empty.txt": None, "old name.txt": None, "new name.txt": "one\ntwo\nthree\n", "edit.txt": None, "\u00e4.txt": None, "\u00fc.txt": "1\n2\n3\n",
                     "edited.txt": many.replace("row", "line").replace("line 7\n", "line seven\n"), "fresh.txt": "new", "fresh_empty.txt": "# not empty\n"})
    run_git(tmp_path, "update-index", "--chmod=+x", "mode.sh")
    run_git(tmp_path, "add", "-A", "-N")
    write(tmp_path, {"fresh_empty.txt": ""})
    for options in ([], ["--full-index"], ["-c", "core.quotepath=false"]):
        ask = ["git", *options, "diff"] if "-c" in options else ["git", "diff", *options]
        data = subprocess.run([*ask, "-M", "--no-rename-empty", "HEAD"], cwd=tmp_path, capture_output=True).stdout
        assert data.count(b"similarity index 100%") == 2 and len(parse(data)) == 10
        accepted = 0
        for cut in range(1, len(data)):
            try:
                parse(data[:cut])
            except ValueError:
                continue
            accepted += 1
            whole = data[cut - 1:cut] == b"\n"
            rest = data[cut:] if whole else data[data.find(b"\n", cut) + 1:]
            assert rest.startswith((b"diff --git ", b"@@ ", b"\\ ")) or not rest, data[max(cut - 60, 0):cut]
            row = data[data.rfind(b"\n", 0, cut) + 1:cut]
            assert whole or cut == data.find(b"\n", cut) or row[:1] in b"+- \\", row  # inside the last line of a block nobody can tell
        assert accepted > 9


@pytest.mark.parametrize("tail", [
    "rename from a.txt\nrename to b.txt\n", "similarity index 100%\nrename from a.txt\nrename to b.txt", "old mode 100644\nnew mode 100755\nrename from a.txt\nrename to b.txt\n",
    "similarity index 100%\ncopy from a.txt\ncopy to b.txt\n", "similarity index 100%\nrename from a.txt\nrename to b.txt\n-- \n2.55.0\n\n",
    "index 1111111..2222222\nBinary files a/a.txt and b/a.txt differ\n", "index 1111111..2222222\nGIT binary patch\nliteral 1\nIcmZPo000310RR91\n\n",
])
def test_a_whole_header_without_lines_is_accepted(tail):
    name = "a.txt" if "index 111" in tail else "b.txt"
    assert len(parse(f"diff --git a/a.txt b/{name}\n{tail}".encode())) == 1


@pytest.mark.parametrize("tail", [
    "", "old mode 100644\n", "index 1111111..2222222 100644\n", "index 1111111..2222222 100644\n--- a/a.txt\n", "new file mode 100644\n", "deleted file mode 100644\n",
    "new file mode 120000\nindex 0000000..2222222\n", "new file mode 100644\nindex 0000000..e69d\n",
    "similarity index 90%\nrename from a.txt\nrename to a.txt\n", "Submodule ",
])
def test_half_a_header_is_refused(tail):
    head = "" if tail == "Submodule " else "diff --git a/a.txt b/a.txt\n"
    with pytest.raises(ValueError, match="cut off or damaged"):
        parse(f"{head}{tail}".encode())


def test_counts_agree_with_git(tmp_path):
    before = {"a b/ä \"q\".py": "x = 1\n", "gone.py": "a\nb\n", "crlf.txt": "a\r\nb\r\n", "end.txt": "last", "bytes.txt": b"\xff\xfe\x00"[:1] + b"\n",
              "minus.sql": "-- old\n++ x\n"}
    after = {"a b/ä \"q\".py": "x = 2\n\ny = 1\n", "gone.py": None, "crlf.txt": "a\r\nc\r\n", "end.txt": "last\n", "bytes.txt": b"\xfe\n",
             "minus.sql": "-- new\n++ y\n", "new.py": "z = 1\n"}
    before = {k.replace('"', ""): v for k, v in before.items()}  # Windows cannot store quotes in names
    after = {k.replace('"', ""): v for k, v in after.items()}
    result = compare(tmp_path, before, after)
    out = subprocess.run(["git", "diff", "HEAD", "--numstat"], cwd=tmp_path, capture_output=True).stdout.decode()
    assert result["total"] == sum(int(n) for row in out.splitlines() for n in row.split("\t")[:2])
    assert not result["blind"]


def test_quoted_names_are_decoded():
    data = 'diff --git "a/\\303\\244 b.py" "b/\\303\\244 b.py"\n--- "a/\\303\\244 b.py"\n+++ "b/\\303\\244 b.py"\n@@ -1 +1 @@\n-a\n+b\n'
    assert parse(data.encode())[0]["new"] == "ä b.py"


def test_shell_line_ends_and_bom_are_undone():
    data = "\ufeff" + (HEAD + "@@ -1 +1 @@\n-a\n+b\n").replace("\n", "\r\n")
    run = parse(data.encode("utf-8"))[0]["runs"][0]
    assert (run["old"][0]["text"], run["new"][0]["text"]) == ("a", "b")


def test_diff_without_its_repository_folds_nothing_unproven(tmp_path):
    data = (HEAD + "index 1111111..2222222 100644\n@@ -1 +1 @@\n-x = [1,2]\n+x = [1, 2]\n").encode()
    result = build(data, (), tmp_path)
    assert result["count"]["folded"] == 0 and result["blind"] == ["x.py"]


def test_pasted_diff_that_does_not_match_the_repository(tmp_path):
    start(tmp_path, {"x.py": "x = [1,2]\ny = 3\n"})
    (tmp_path / "x.py").write_text("x = [1, 2]\ny = 3\n", newline="\n")
    data = gitio.diff(["HEAD"], tmp_path)
    assert build(data, (), tmp_path)["count"]["folded"] == 2
    assert build(data.replace(b" y = 3", b" y = 4"), (), tmp_path)["count"]["folded"] == 0


def test_mode_binary_rename_and_empty_file_get_a_stop(tmp_path):
    start(tmp_path, {"bin.dat": b"\x00\x01", "old_name.py": "a = 1\nb = 2\nc = 3\n"})
    result = change(tmp_path, {"bin.dat": b"\x00\x02", "old_name.py": None, "new_name.py": "a = 1\nb = 2\nc = 3\n", "empty.py": ""})
    why = " / ".join(s["why"] for s in result["stops"])
    assert "binary" in why and "renamed from old_name.py to new_name.py" in why and "empty file added" in why


def test_submodule_log_format_is_not_lost():
    files = parse(b"Submodule libs/x 1111111..2222222:\n  > message\n" + (HEAD + "@@ -1 +1 @@\n-a\n+b\n").encode())
    assert [f["new"] for f in files] == ["libs/x", "x.py"] and files[0]["opaque"]


def test_two_commits_compare_without_the_work_tree(tmp_path):
    before = {"m.py": "def old(n):\n    return n\n\n\nprint(old(1))\n"}
    start(tmp_path, before)
    change(tmp_path, {"m.py": before["m.py"].replace("old", "fresh")})
    run_git(tmp_path, "commit", "-q", "-a", "-m", "rename")
    (tmp_path / "m.py").write_text("something else\n")
    result = build(gitio.diff(["main~1..main"], tmp_path), ["main~1..main"], tmp_path)
    assert result["count"]["glance"] == result["total"] == 4


def test_large_diff_is_quick_and_complete(tmp_path):
    body = "".join(f"def f{n}(a):\n    b = a + {n}\n    return b\n\n\n" for n in range(2500))
    result = compare(tmp_path, {"big.py": body, "keep.py": "x = 1\n"}, {"big.py": body.replace("a + ", "a+"), "keep.py": "x = 2\n"})
    assert result["total"] == 5002 and shown(result) == ["x = 1", "x = 2"]


def test_command_line(tmp_path, monkeypatch, capsys):
    start(tmp_path, {"a file.py": "x = 1\n"})
    monkeypatch.chdir(tmp_path)
    assert main(["HEAD"]) == 0 and "Nothing to read" in capsys.readouterr().out
    (tmp_path / "a file.py").write_text("x = '</script><script>alert(1)</script>'\n")
    assert main(["HEAD", "-o", "map one.html"]) == 0
    page = (tmp_path / "map one.html").read_text(encoding="utf-8")
    assert "Read 2, glance at 0, skip 0" in capsys.readouterr().out
    assert "<script>alert" not in page and "&lt;/script&gt;" in page and "%%" not in page
    assert main(["HEAD", "-o", "map one.html"]) == 0  # our own page may be replaced
    assert main(["HEAD", "-o", "a file.py"]) == 2 and "not a skimmap page" in capsys.readouterr().err
    assert main(["no-such-branch"]) == 2 and "no-such-branch" in capsys.readouterr().err


def test_hidden_characters_are_spelled_out(tmp_path, monkeypatch, capsys):
    start(tmp_path, {"a.py": "x = 1\n"})
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.py").write_text("x = 1  # \u202e\n", encoding="utf-8")
    assert main(["HEAD"]) == 0 and "Hidden character U+202E" in capsys.readouterr().out
    assert "U+202E</span>" in (tmp_path / "skimmap.html").read_text(encoding="utf-8")


def test_nothing_is_lost_between_folds_and_stops(tmp_path):
    result = compare(tmp_path, {"a.py": "a = 1\n\nb = [1,2]\nc = 3\n"}, {"a.py": "a = 2\n\n\nb = [1, 2]\nc = 3\n"})
    stops = [x["text"] for s in result["stops"] for x in s["lines"]]
    assert sorted(stops + folded(result)) == sorted(x["text"] for x in lines(result))
