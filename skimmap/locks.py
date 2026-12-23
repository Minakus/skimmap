# Author: Minakus
"""Compare lock files package by package, in their full old and new versions.

A clean comparison earns a summary line, never a fold: nobody checked whether the new packages are good.
"""
import posixpath
import re
from urllib.parse import unquote

from .lockread import READERS, read_lock
from .model import glance, suspect
from .world import nearest

LOCKS = {
    "package-lock.json": "package.json", "npm-shrinkwrap.json": "package.json", "yarn.lock": "package.json",
    "pnpm-lock.yaml": "package.json", "bun.lock": "package.json", "poetry.lock": "pyproject.toml",
    "uv.lock": "pyproject.toml", "pdm.lock": "pyproject.toml", "Pipfile.lock": "Pipfile",
    "Cargo.lock": "Cargo.toml", "go.sum": "go.mod", "composer.lock": "composer.json",
    "Gemfile.lock": "Gemfile", "mix.lock": "mix.exs", "pubspec.lock": "pubspec.yaml", "Podfile.lock": "Podfile",
}
ADDRESS = re.compile(r"(?:[a-z0-9]+\+)?([a-z][a-z0-9.-]*)://(?:[^/?#@]*@)?(\[[^\]]+\]|[^/:?#]+)", re.I)


def _host(source):
    """(scheme, host), or None for a path or anything else that is not an address."""
    found = ADDRESS.match(source)
    return found and (found[1].lower(), found[2].lower())


def _flat(text):
    return re.sub(r"[-_.+]+", "-", unquote(text).lower())


def _fits(name, version, place):
    """Does a file name or an address carry the name and the version of the package?"""
    path = unquote(place.split("#")[0].split("?")[0])
    base, last = _flat(path.rpartition("/")[2]), _flat(name.rpartition("/")[2])
    whole = "/-/" not in path or path.rpartition("/-/")[0].lower().endswith("/" + name.lower())
    return whole and re.fullmatch(rf"{re.escape(last)}-{re.escape(_flat(version))}(-.*)?", base) is not None


def _doubts(old, new):
    """Yield (what is odd about a package, texts to find it by)."""
    before = {}
    for p in old:
        before.setdefault((p["slot"], p["version"]), []).append(p)
    known = {s for p in old for s in p["sources"]}
    hosts = {_host(s) for s in known}
    hashed, scripts = any(p["hashes"] for p in old or new), {p["name"] for p in old if p["script"]}
    for p in new:
        label = f"`{p['name']}` {p['version']}".rstrip()
        twins = before.get((p["slot"], p["version"]), [])
        if p in twins:
            continue
        for was in twins[:1]:
            differ = set(was["hashes"]) ^ set(p["hashes"])
            if differ:
                yield f"A hash of {label} changed, but its version did not", [h[-1] for h in differ]
            moved = set(was["sources"]) ^ set(p["sources"])
            if moved:
                yield f"The source of {label} changed, but its version did not", moved
        for source in p["sources"]:
            host = _host(source)
            if source in known:
                continue
            if host is None or host[0] != "https" and host not in hosts:
                yield f"{label} comes from a new kind of source", [source]
            elif old and host not in hosts:
                yield f"New download host for {label}: {host[1]}", [source]
            elif not _fits(p["name"], p["version"], source):
                yield f"The address of {label} does not match its name and version", [source]
        for file in p["files"]:
            if not _fits(p["name"], p["version"], file):
                yield f"A file of {label} does not match its name and version", [file]
        if hashed and not p["hashes"] and not p["local"] and not twins:
            yield f"{label} has no hash", [*p["sources"], p["name"]]
        if p["script"] and p["name"] not in scripts:
            yield f"{label} now runs a script when it is installed", ["hasInstallScript"]


def _story(old, new):
    """What happened to the packages, as sentences."""
    was, now = {}, {}
    for side, packages in ((was, old), (now, new)):
        for p in packages:
            side.setdefault(p["slot"], (p["name"], set()))[1].add(p["version"])
    both = [f"`{now[s][0]}` {', '.join(sorted(was[s][1]))} to {', '.join(sorted(now[s][1]))}" for s in now if s in was and was[s][1] != now[s][1]]
    came, gone = ([f"`{a[s][0]}` {', '.join(sorted(a[s][1]))}" for s in a if s not in b] for a, b in ((now, was), (was, now)))
    counts = f"{len(both)} packages changed version, {len(came)} added, {len(gone)} removed"
    return counts, [f"{what}: {', '.join(names)}" for what, names in (("Changed", both), ("Added", came), ("Removed", gone)) if names]


def _manifest(path, name, manifest, present, world):
    """The changed manifest this lock file was made from: in the same folder, or below it without a lock file of its own."""
    home = posixpath.dirname(path)
    for other in sorted(p for p in present if posixpath.basename(p) == manifest):
        if posixpath.dirname(other) == home:
            return other
        if (not home or other.startswith(home + "/")) and world["known"] and nearest(other, name, world["paths"]()) == path:
            return other
    return None


def judge_lock(file, present, world):
    lines = [x for run in file["runs"] for x in run["old"] + run["new"]]
    name = posixpath.basename(file["new"])
    source = _manifest(file["new"], name, LOCKS[name], present, world)
    if not source:
        return suspect(lines, f"This lock file changed, but no {LOCKS[name]} that belongs to it did")
    if name not in READERS:
        return suspect(lines, "skimmap cannot read this kind of lock file, so nothing in it was checked")
    if file["new_text"] is None:
        return suspect(lines, "The whole lock file could not be read, so nothing in it was checked")
    try:
        (old, rest_old), (new, rest) = read_lock(name, file["old_text"]) if file["old"] else ([], {}), read_lock(name, file["new_text"])
    except ValueError as problem:
        return suspect(lines, f"This lock file could not be read, so nothing in it was checked: {problem}")
    for why, needles in _doubts(old, new):
        hit = [x for x in lines if any(n and n in x["text"] for n in needles)]
        suspect(hit or lines, why)
    counts, story = _story(old, new)
    hosts = sorted({h[1] for p in new for h in map(_host, p["sources"]) if h})
    other = [f"Changed too, and not looked at: {', '.join(k for k in {**rest_old, **rest} if rest_old.get(k) != rest.get(k))}"] if rest_old != rest and file["old"] else []
    glance(lines, "lock", f"{file['new']}: {counts}, together with {source}",
           [*story, "Compared for every package in the whole old and new file: version, hashes, address, host",
            f"Hosts in the new file: {', '.join(hosts) or 'none named'}", *other,
            "Not checked: whether the packages are good, and fields such as dependency ranges"])
