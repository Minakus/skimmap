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
ADDRESS = re.compile(r"(?:[a-z0-9]+\+)?([a-z][a-z0-9.-]*)://(?:[^/?#@]*@)?(\[[^\]]+\]|[^/:?#]+)(:\d+)?", re.I)
GIT = re.compile(r"git\+|git:|git@|ssh:|[^?#]*\.git([?#]|$)|https://codeload\.github\.com/|https://github\.com/[^/]+/[^/]+/?([?#]|$)|[0-9a-f]{40}$", re.I)
ENDS = re.compile(r"\.(tgz|tar\.gz|tar\.bz2|tar\.xz|zip|crate)$", re.I)


def _host(source):
    """(scheme, host and port), or None for a path or anything else that is not a plain address."""
    found = None if re.search(r"[\\\s\x00-\x1f]", source) else ADDRESS.match(source)
    return found and (found[1].lower(), found[2].lower() + ("" if found[3] in (None, ":443") else found[3]))


def _flat(text):
    return re.sub(r"[-_.+!]+", "-", unquote(text).lower())


def _fits(name, version, place):
    """Is this the file of exactly this package in exactly this version?"""
    path = unquote(place.split("#")[0].split("?")[0])
    folder, _, base = path.rpartition("/")
    if folder.endswith("/-"):  # npm registries: .../name/-/name-1.0.0.tgz
        above = folder[:-2].lower()
        if not above.endswith("/" + name.lower()) or not name.startswith("@") and above.rpartition("/")[0].rpartition("/")[2].startswith("@"):
            return False
    last = name.rpartition("/")[2]
    if base.lower().endswith(".whl"):
        return [_flat(x) for x in base.split("-")[:2]] == [_flat(last), _flat(version)]
    return ENDS.search(base) is not None and _flat(ENDS.sub("", base)) == _flat(f"{last}-{version}")


def _entries(packages, *keys):
    found = {}
    for p in packages:
        found.setdefault(tuple(p[k] for k in keys), []).append(p)
    return found


def _doubts(old, new, fresh):
    """Yield (what is odd about a package, texts to find it by)."""
    before, twins_by_name, slots = _entries(old, "slot", "version"), _entries(old, "name", "version"), _entries(old, "slot")
    known = {s for p in old for s in p["sources"]}
    indexes, hosts = {s for p in old for s in p["indexes"]}, {_host(s) for p in old for s in p["sources"] + p["indexes"]}
    hashed, scripts = not old or any(p["hashes"] for p in old), {p["name"] for p in old if p["script"]}
    for p in new:
        label, place = f"`{p['name']}` {p['version']}".rstrip(), [f'"{p["slot"]}"', f'name = "{p["name"]}"', f"{p['name']}@"]
        twins = before.get((p["slot"], p["version"]), [])
        if p in twins:
            continue
        if twins and p["slot"] == "(package index)":
            yield "The package index changed, or its certificate check did", set(twins[0]["indexes"]) ^ set(p["indexes"])
            continue
        if (p["slot"],) in slots and p["name"] not in {x["name"] for x in slots[p["slot"],]}:
            yield f"The place of `{slots[p['slot'],][0]['name']}` is now taken by {label}", [*p["sources"], *place]
        for was in twins[:1] or [x for x in twins_by_name.get((p["name"], p["version"]), []) if x["hashes"] and p["hashes"]][:1]:
            differ = set(was["hashes"]) ^ set(p["hashes"])
            if differ:
                yield f"A hash of {label} changed, but its version did not", [h[-1] for h in differ]
            moved = set(was["sources"] + was["indexes"]) ^ set(p["sources"] + p["indexes"])
            if moved:
                yield f"The source of {label} changed, but its version did not", moved
        git = False
        for source in p["sources"] + p["indexes"]:
            host, index = _host(source), source in p["indexes"]
            if index and source in indexes:
                continue
            if source not in known and (host is None and not re.fullmatch(r"[0-9a-f]{40}", source) or host and host[0] != "https" and host not in hosts):
                yield f"{label} comes from a new kind of source", [source]
            elif host and not fresh and host not in hosts:
                yield f"New download host for {label}: {host[1]}", [source]
            elif GIT.match(source):
                git = True
                yield f"{label} now comes from another git commit", [source]
            elif not index and not _fits(p["name"], p["version"], source):
                yield f"The address of {label} does not match its name and version", [source]
        for file in p["files"]:
            if not _fits(p["name"], p["version"], file):
                yield f"A file of {label} does not match its name and version", [file]
        if hashed and not p["hashes"] and not p["local"] and not twins and not git:
            yield f"{label} has no hash", [*p["sources"], *place]
        if p["script"] and p["name"] not in scripts:
            yield f"{label} now runs a script when it is installed", ["hasInstallScript"]


def _story(old, new):
    """What happened to the packages, as sentences."""
    was, now = _entries(old, "slot"), _entries(new, "slot")

    def versions(group):
        return ", ".join(sorted({p["version"] for p in group}))

    both = {f"`{now[s][0]['name']}` {versions(was[s])} to {versions(now[s])}" for s in now if s in was and versions(was[s]) != versions(now[s])}
    came, gone = ({f"`{a[s][0]['name']}` {versions(a[s])}" for s in a if s not in b} for a, b in ((now, was), (was, now)))
    counts = f"{len(both)} package{'s' * (len(both) != 1)} changed version, {len(came)} added, {len(gone)} removed"
    bare = sorted({f"`{p['name']}`" for p in new if p["local"] and p["slot"] != "(package index)"} - {f"`{p['name']}`" for p in new if p["hashes"]})
    return counts, [f"{what}: {', '.join(sorted(names))}" for what, names in (("Changed", both), ("Added", came), ("Removed", gone)) if names] + (
        [f"Without a hash, as folders of the project, bundled packages and packages for other systems are: {', '.join(bare)}"] if bare else [])


def _manifest(path, manifest, present, world):
    """The changed manifest this lock file was made from: in the same folder, or below it without a lock file of its own."""
    home, kin = posixpath.dirname(path), [name for name, made_from in LOCKS.items() if made_from == manifest]
    for other in sorted(p for p in present if posixpath.basename(p) == manifest):
        if posixpath.dirname(other) == home:
            return other
        if (not home or other.startswith(home + "/")) and world["known"]:
            owners = [posixpath.dirname(x) for x in (nearest(other, name, world["paths"]()) for name in kin) if x]
            if all(len(x) <= len(home) for x in owners):
                return other
    return None


def judge_lock(file, present, world):
    lines = [x for run in file["runs"] for x in run["old"] + run["new"]]
    name = posixpath.basename(file["new"])
    source = _manifest(file["new"], LOCKS[name], present, world)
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
    for why, needles in _doubts(old, new, not file["old"]):
        hit = [x for x in lines if any(n and n in x["text"] for n in needles)]
        suspect(hit or lines, why)
    counts, story = _story(old, new)
    hosts = sorted({h[1] for p in new for h in map(_host, p["sources"] + p["indexes"]) if h})
    other = [f"Changed too, and not looked at: {', '.join(k for k in {**rest_old, **rest} if rest_old.get(k) != rest.get(k))}"] if rest_old != rest and file["old"] else []
    glance(lines, "lock", f"{file['new']}: {counts}, together with {source}",
           [*story, "Compared for every package in the whole old and new file: version, hashes, address, host",
            f"Hosts in the new file: {', '.join(hosts) or 'none named'}", *other,
            "Not checked: whether the packages are good, and fields such as dependency ranges"])
