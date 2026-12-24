# Author: Minakus
"""The command line: every way to start it must do what the help says, or say why not."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import run_git, start, write
from skimmap import cli

HOME = str(Path(__file__).parents[1])


def run(folder, *args, path=None, **how):
    env = {**os.environ, "PYTHONPATH": HOME, "PYTHONIOENCODING": "utf-8", **({"PATH": path} if path is not None else {})}
    done = subprocess.run([sys.executable, "-m", "skimmap", *args], cwd=folder, env=env, capture_output=True, timeout=60, **how)
    return done.returncode, done.stdout.decode(), done.stderr.decode("utf-8", "replace")


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "repo"
    folder.mkdir()
    start(folder, {"a.py": "x = 1\n", "b.py": "y = 1\n"})
    write(folder, {"a.py": "x = 2\n"})
    return folder


def test_without_a_pipe_it_shows_the_uncommitted_work(repo):
    code, out, _ = run(repo, stdin=subprocess.DEVNULL)
    assert code == 0 and "Read 2, glance at 0, skip 0" in out


def test_an_empty_pipe_says_what_to_do(repo):
    code, out, _ = run(repo, input=b"")
    assert code == 0 and "Nothing to read" in out and "python -m skimmap HEAD" in out


def test_a_silent_pipe_is_not_a_silent_program(repo):
    env = {**os.environ, "PYTHONPATH": HOME}
    with subprocess.Popen([sys.executable, "-m", "skimmap"], cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as made:
        try:
            assert b"waiting for a diff" in made.stderr.readline()  # nothing was sent, and the pipe is still open
            out, _ = made.communicate(subprocess.run(["git", "diff"], cwd=repo, capture_output=True).stdout, timeout=60)
        finally:
            made.kill()
    assert b"Read 2, glance at 0, skip 0" in out


def test_long_work_is_announced(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo)
    monkeypatch.setattr(cli, "PATIENCE", 0)
    assert cli.main(["HEAD"]) == 0
    assert "still sorting" in capsys.readouterr().err


@pytest.mark.parametrize("args, better", [
    (["--cached"], "git diff --cached | python -m skimmap"),
    (["--staged", "HEAD"], "git diff HEAD --staged | python -m skimmap"),
    (["main", "-w", "-o", "x.html"], "git diff main -w | python -m skimmap"),
    (["-U10", "main"], "git diff main -U10 | python -m skimmap"),
])
def test_options_of_git_diff_get_a_command_that_works(repo, args, better):
    code, _, err = run(repo, *args, stdin=subprocess.DEVNULL)
    assert code == 2 and better in err


def test_the_staged_diff_can_be_piped(repo):
    run_git(repo, "add", "a.py")
    write(repo, {"b.py": "y = 2\n"})
    data = subprocess.run(["git", "diff", "--cached"], cwd=repo, capture_output=True).stdout
    code, out, _ = run(repo, input=data)
    assert code == 0 and "a.py:1" in out and "b.py" not in out


def test_missing_git_is_named(repo, tmp_path):
    data = subprocess.run(["git", "diff"], cwd=repo, capture_output=True).stdout
    code, _, err = run(repo, "HEAD", path=str(tmp_path), stdin=subprocess.DEVNULL)
    assert code == 2 and "git was not found" in err
    code, out, _ = run(repo, path=str(tmp_path), input=data)
    assert code == 0 and "1 file could not be read in full" in out and "git was not found" in out and "inside the repository" not in out
    assert "git was not found" in (repo / "skimmap.html").read_text(encoding="utf-8")


def test_outside_a_repository_it_says_so_in_one_line(repo, tmp_path):
    env_free = tmp_path / "elsewhere"
    env_free.mkdir()
    code, _, err = run(env_free, "main", stdin=subprocess.DEVNULL)
    assert code == 2 and "not a git repository" in err.lower() and len(err.strip().splitlines()) == 1
    data = subprocess.run(["git", "diff"], cwd=repo, capture_output=True).stdout
    code, out, _ = run(env_free, input=data)
    assert code == 0 and "Run skimmap inside the repository the diff came from" in out


def test_a_wrong_name_keeps_the_message_of_git(repo):
    code, _, err = run(repo, "no-such-branch", stdin=subprocess.DEVNULL)
    assert code == 2 and "no-such-branch" in err
