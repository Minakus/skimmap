# Author: Minakus
"""Everything that talks to git. Read-only: diff, cat-file, grep."""
import os
import re
import subprocess

DIFF = ["-c", "core.quotepath=false", "diff", "--no-ext-diff", "--no-textconv", "--no-color",
        "--full-index", "-M", "--submodule=short", "--ignore-submodules=none", "--no-relative", "--src-prefix=a/", "--dst-prefix=b/"]


NO_GIT = "git was not found. skimmap needs it to compare versions and to read whole files"


def git(args, cwd=None, stdin=b""):
    """Return stdout as bytes, or None when git fails or is missing."""
    try:
        done = subprocess.run(["git", *args], cwd=cwd, input=stdin, capture_output=True)
    except (OSError, ValueError):
        return None
    return done.stdout if done.returncode == 0 else None


def root(cwd=None):
    out = git(["rev-parse", "--show-toplevel"], cwd)
    return out.decode("utf-8", "surrogateescape").strip() if out else None


def diff(revs, cwd=None):
    """Run git diff ourselves. Raises ValueError with git's own message."""
    try:
        done = subprocess.run(["git", *DIFF, *revs], cwd=cwd, input=b"", capture_output=True)
        if done.returncode:  # outside a repository git diff prints its whole manual, so ask something simpler first
            here = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=cwd, input=b"", capture_output=True)
            raise ValueError((here if here.returncode else done).stderr.decode("utf-8", "replace").strip() or "git diff failed")
    except FileNotFoundError:
        raise ValueError(NO_GIT) from None
    return done.stdout


def blobs(names, cwd):
    """Map each object name (hash or rev:path) to its bytes; missing ones are left out."""
    names = [n for n in dict.fromkeys(names) if n and "\n" not in n]
    ask = "\n".join(names).encode("utf-8", "surrogateescape") + b"\n"
    out = git(["cat-file", "--batch"], cwd, ask) if names else None
    found, at = {}, 0
    for name in names if out else []:
        end = out.index(b"\n", at)
        head = out[at:end].split(b" ")
        at = end + 1
        if len(head) == 3 and head[1] in (b"blob", b"tree", b"commit", b"tag") and head[2].isdigit():
            size = int(head[2])
            if head[1] == b"blob":
                found[name] = out[at:at + size]
            at += size + 1
    return found


def split(data):
    """Bytes to lines. Only \\n ends a line, exactly like git."""
    lines = data.decode("utf-8", "surrogateescape").split("\n")
    return lines[:-1] if lines[-1] == "" else lines


def _same(lines, data):
    return data is not None and [x.rstrip("\r") for x in split(data)] == [x.rstrip("\r") for x in lines]


def paths(tree, cwd):
    """Every file of a revision, or of the work tree for "". None if git cannot tell."""
    out = git(["ls-tree", "-r", "-z", "--name-only", "--full-tree", tree] if tree else
              ["ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd)
    return None if out is None else {p for p in out.decode("utf-8", "surrogateescape").split("\0") if p}


def contents(names, tree, cwd):
    """Map path -> bytes for those files that exist in a revision, or in the work tree for ""."""
    if tree:
        have = blobs([f"{tree}:{name}" for name in names], cwd)
        return {name: have[f"{tree}:{name}"] for name in names if f"{tree}:{name}" in have}
    have = {}
    for name in names:
        path = os.path.join(cwd, name)
        if os.path.isfile(path):
            with open(path, "rb") as handle:
                have[name] = handle.read()
    return have


def unchanged(file):
    """A file that only has a new name or a new mode. git names no content for it, because it is still the same."""
    return bool(file["old"] and file["new"]) and not (file["runs"] or file["old_blob"] or file["opaque"])


def find_tree(files, cwd, revs=()):
    """Find where the new version of every changed file lives: a revision, "" for the work tree, or None.

    A rename or a move is only safe if files outside the diff agree with it, so we must know the tree.
    """
    same = {f["new"] for f in files if unchanged(f)}
    known = [f for f in files if not f["opaque"] and not unchanged(f)]
    if not cwd or any(f["new"] and f["new_text"] is None for f in known):
        return None
    if len(revs) == 1 and re.search(r"\^!$|\^-\d*$", revs[0]):
        tries = [re.sub(r"\^(!|-\d*)$", "", revs[0])]
    elif len(revs) == 1 and ".." in revs[0]:
        tries = [revs[0].split("..")[-1].lstrip(".") or "HEAD"]
    elif len(revs) == 2:
        tries = [revs[1]]
    else:
        tries = ["", "HEAD"]
    for tree in tries:
        have = contents([f["new"] or f["old"] for f in known], tree, cwd)
        if all(_same(f["new_text"], have.get(f["new"])) if f["new"] else f["old"] not in have for f in known) \
                and (not same or same <= (paths(tree, cwd) or set())):
            return tree
    return None


def mentions(names, tree, cwd, skip):
    """Map name -> files outside `skip` that contain it as a whole word. None if git cannot tell."""
    if tree is None or not names:
        return None if tree is None else {}
    args = ["grep", "-a", "-z", "-o", "-w", "-E", "--full-name", "--no-line-number", "--no-column", "--no-color",
            "--no-recurse-submodules", "-f", "-"]
    args += [tree] if tree else ["--untracked"]
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          input="|".join(re.sub(r"([][.^$*+?(){}|\\])", r"\\\1", n) for n in sorted(names)).encode() + b"\n")
    if done.returncode > 1:
        return None
    found = {}
    for row in done.stdout.decode("utf-8", "surrogateescape").split("\n"):
        path, sep, name = row.partition("\0")
        path = path[len(tree) + 1:] if tree else path
        if sep and name not in names:
            return None  # an unknown setting changed the output, so nothing in it can be trusted
        if sep and path not in skip:
            found.setdefault(name, set()).add(path)
    return found
