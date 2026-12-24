# Author: Minakus
"""What the files outside the diff say. Moves and renames are only safe if the rest of the repository agrees."""
import os
import posixpath
import re
from functools import lru_cache

from . import gitio

DOCS = (".md", ".rst", ".adoc")
OURS = '<meta name="generator" content="skimmap">'
WORD = re.compile(r"[^\W\d]\w*")
# Functions and classes that a test runner or a framework looks for by itself.
FOUND_BY_NAME = re.compile(
    r"tests?(_|$|[A-Z])|Test|Benchmark|Example|Fuzz|setUp|tearDown|pytest_|do_[A-Z]|visit_|on[A-Z_]|lambda_|handle(r?$|_(request|event)$)"
    r"|get(ServerSide|Static)|generate[A-Z]|(main|init|app|application|loader|action|middleware|GET|POST|PUT|PATCH|DELETE)$")


def words(text):
    return set(WORD.findall(text))


def has(text, word):
    """Whole-word search that also works for page-list and $watch."""
    return word in text and re.search(rf"(?<![\w$]){re.escape(word)}(?![\w$])", text) is not None


def is_doc(path):
    return posixpath.splitext(path)[1].lower() in DOCS or posixpath.basename(path) in ("LICENSE", "COPYING", "NOTICE", "AUTHORS")


def is_page(text):
    """A page that skimmap wrote. It quotes the code of a diff, but it does not use it. Our template is not a page."""
    head = text[:600]
    return head[:15].lower() == "<!doctype html>" and OURS in head and "%%" not in head


def only_quotes(file):
    """Documentation and our own pages mention names without using them."""
    return is_doc(file["new"] or file["old"]) or is_page("\n".join((file["new_text"] or file["old_text"] or [])[:20]))


def make_world(files, top, tree):
    """Return a dict of questions one can ask. `known` is False when the new tree could not be found."""
    touched = {p for f in files if f["new_text"] is not None or not gitio.unchanged(f) for p in (f["old"], f["new"]) if p}

    def ask(names):
        """Map each name to the untouched files that mention it. Documentation and our own pages do not count."""
        if tree is None:
            return {}
        found = gitio.mentions({n for n in names if n.isascii()} | {"skimmap"}, tree, top, touched)
        if found is None:
            raise ValueError("git grep failed, so the files outside this diff could not be checked")
        ours = {p for p in found.get("skimmap", ()) if is_page(look(p))}
        return {n: {p for p in paths - ours if not is_doc(p)} for n, paths in found.items()}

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
        """Every file of the new tree, as a set. Without a repository, only the diff is known."""
        listed = gitio.paths(tree, top) if top else set()
        if listed is None:
            raise ValueError("git could not list the files of the repository")
        return listed | {f["new"] for f in files if f["new"]}

    @lru_cache(maxsize=2)
    def text(side):
        """Every changed file, old or new, in one string."""
        return "\n".join(line for f in files if not is_page("\n".join((f[side + "_text"] or [])[:20])) for line in f[side + "_text"] or ())

    return {"known": tree is not None, "tree": tree, "ask": ask, "look": look, "paths": paths, "text": text}


def others(files, *but):
    """The new text of every changed file except some, as (path, text)."""
    return [(f["new"], "\n".join(f["new_text"])) for f in files if f["new"] and f["new_text"] is not None
            and not only_quotes(f) and not any(f is x for x in but)]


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
