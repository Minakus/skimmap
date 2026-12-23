# Author: Minakus
"""What the files outside the diff say. Moves and renames are only safe if the rest of the repository agrees."""
import os
import posixpath
import re
from functools import lru_cache

from . import gitio

DOCS = (".md", ".rst", ".adoc")
WORD = re.compile(r"[^\W\d]\w*")


def words(text):
    return set(WORD.findall(text))


def make_world(files, top, tree):
    """Return a dict of questions one can ask. `known` is False when the new tree could not be found."""
    touched = {p for f in files for p in (f["old"], f["new"]) if p}

    def ask(names):
        """Map each name to the untouched files that mention it. Documentation does not count."""
        if tree is None:
            return {}
        found = gitio.mentions({n for n in names if n.isascii()}, tree, top, touched)
        if found is None:
            raise ValueError("git grep failed, so the files outside this diff could not be checked")
        return {n: {p for p in paths if posixpath.splitext(p)[1].lower() not in DOCS} for n, paths in found.items()}

    @lru_cache(maxsize=None)
    def look(path):
        """The text of an untouched file."""
        if tree:
            data = gitio.blobs([f"{tree}:{path}"], top).get(f"{tree}:{path}", b"")
        else:
            with open(os.path.join(top, path), "rb") as handle:
                data = handle.read()
        return data.decode("utf-8", "replace")

    @lru_cache(maxsize=None)
    def paths():
        """Every file of the new tree, as a set."""
        args = ["ls-tree", "-r", "-z", "--name-only", "--full-tree", tree] if tree else [
            "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
        out = gitio.git(args, top)
        if out is None:
            raise ValueError("git could not list the files of the repository")
        return {p for p in out.decode("utf-8", "surrogateescape").split("\0") if p} | {f["new"] for f in files if f["new"]}

    return {"known": tree is not None, "ask": ask, "look": look, "paths": paths}


def others(files, *but):
    """The new text of every changed file except some, as (path, text)."""
    return [(f["new"], "\n".join(f["new_text"])) for f in files if f["new"] and f["new_text"] is not None
            and not any(f is x for x in but)]


def stem(path):
    """The word other files use to import this one, or None when they may not need one."""
    name = posixpath.basename(path).split(".")[0]
    return None if name in ("__init__", "index") else name


def nearest(path, name, paths):
    """The closest file called `name` in the folders above a path."""
    while path:
        path = posixpath.dirname(path)
        if posixpath.join(path, name) in paths:
            return posixpath.join(path, name)
    return None
