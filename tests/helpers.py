# Author: Minakus
"""Build a small git repository, change it, and run skimmap on the change."""
import subprocess

from skimmap import gitio
from skimmap.cli import build


def run_git(cwd, *args):
    subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def write(folder, files):
    for name, text in files.items():
        path = folder / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8", "surrogateescape"))


def start(folder, files):
    run_git(folder, "init", "-q", "-b", "main")
    run_git(folder, "config", "user.name", "Test")
    run_git(folder, "config", "user.email", "test@example.com")
    run_git(folder, "config", "core.autocrlf", "false")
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


def visible(result):
    return [x["text"] for x in lines(result) if x["state"] != "folded"]


def rules(result):
    return {f["rule"] for f in result["folds"]}
