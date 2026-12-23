# Author: Minakus
"""One package in a lock file, whatever the format.

A package is {slot, name, version, sources, indexes, files, hashes, script, local}. `slot` is the place in the file that it
fills. `sources` are addresses of the package itself, `indexes` are registries it was looked up in. `local` marks a folder of
the project itself, or a package inside another one, which has no hash of its own.
"""
import re

SRI = re.compile(r"(sha\d+-[\w+/]+=*)(\?\S*)?")


def package(slot, name, version, sources=(), hashes=(), files=(), script=False, local=False, indexes=()):
    return {"slot": slot, "name": name, "version": str(version or ""), "sources": sorted({str(s) for s in sources if s}),
            "indexes": sorted({str(s) for s in indexes if s}), "hashes": sorted({h for h in hashes if h[-1]}),
            "files": sorted(set(files)), "script": bool(script), "local": bool(local)}


def sri(text):
    """The hashes of an `integrity` field."""
    found = str(text or "").split()
    if not all(map(SRI.fullmatch, found)):
        raise ValueError("a hash does not have the usual form")
    return [(h,) for h in found]


def digest(text):
    if not re.fullmatch(r"[a-z]\w+:\w+", text):
        raise ValueError("a hash does not have the usual form")
    return text
