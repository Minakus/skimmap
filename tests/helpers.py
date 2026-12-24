# Author: Minakus
"""Build a small git repository, change it, and run skimmap on the change."""
import atexit
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from skimmap import gitio
from skimmap.cli import build


def run_git(cwd, *args):
    subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def make_executable(folder, name):
    """Set the bit on disk and in the index: with core.fileMode git reads the disk, without it (Windows) only the index."""
    (folder / name).chmod(0o755)
    run_git(folder, "update-index", "--chmod=+x", name)


def write(folder, files):
    for name, text in files.items():
        path = folder / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8", "surrogateescape"))


@lru_cache(maxsize=None)
def blank_repo():
    """One empty repository per test run; copying it is faster than calling git init again."""
    folder = Path(tempfile.mkdtemp())
    run_git(folder, "init", "-q", "-b", "main", "--template=")
    with open(folder / ".git" / "config", "a", encoding="utf-8") as handle:
        handle.write("[user]\n\tname = Test\n\temail = test@example.com\n[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n")
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return folder


def start(folder, files):
    shutil.copytree(blank_repo() / ".git", folder / ".git")
    write(folder, files)
    run_git(folder, "add", "-A")
    run_git(folder, "commit", "-q", "-m", "before")


def change(folder, files, revs=("HEAD",)):
    write(folder, files)
    run_git(folder, "add", "-A", "-N")
    return build(gitio.diff(list(revs), folder), revs, folder)


def compare(folder, before, after):
    """Files missing from `after` stay as they are; None deletes a file."""
    start(folder, before)
    return change(folder, after)


def lines(result, state=None):
    return [x for f in result["files"] for r in f["runs"] for x in r["old"] + r["new"]
            if state is None or x["state"] == state]


def folded(result):
    return [x["text"] for x in lines(result, "folded")]


def glanced(result):
    return [x["text"] for x in lines(result, "glance")]


def shown(result):
    """Text that the page shows in full, in a stop."""
    return [x["text"] for x in lines(result) if x["state"] in ("read", "suspect")]


def rules(result):
    return {f["rule"] for f in result["folds"]}
