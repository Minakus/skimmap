# Author: Minakus
"""Read whole lock files into packages. A reader raises ValueError for anything it does not fully understand.

A package is {slot, name, version, sources, files, hashes, script, local}. `slot` is the place in the file that it fills, and
`local` marks a folder of the project itself, which has no hash.
"""
import json
import re
import tomllib

SOURCES = {"url", "registry", "git", "source", "path", "directory", "editable", "virtual", "resolved_reference", "revision", "reference", "index"}
HASHES = {"hash", "checksum", "integrity"}
ASIDE = {"dependencies", "dev-dependencies", "optional-dependencies", "extras", "metadata", "resolution-markers"}


def package(slot, name, version, sources=(), hashes=(), files=(), script=False, local=False):
    return {"slot": slot, "name": name, "version": str(version or ""), "sources": sorted({str(s) for s in sources if s}),
            "hashes": sorted({h for h in hashes if h[-1]}), "files": sorted(set(files)), "script": bool(script), "local": local}


def _object(pairs):
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("a key appears twice in the same place")
    return dict(pairs)


def _json(text):
    data = json.loads(text, object_pairs_hook=_object)
    if not isinstance(data, dict):
        raise ValueError("not a lock file")
    return data


def _npm(text):
    data, found = _json(text), []
    for path, item in data.pop("packages", {}).items():
        if path:
            name = item.get("name") or path.rpartition("node_modules/")[2]
            found.append(package(path, name, item.get("version"), [item.get("resolved")],
                                 [(h,) for h in str(item.get("integrity") or "").split()], script=item.get("hasInstallScript"),
                                 local="node_modules/" not in path and not item.get("resolved")))
    todo = [("", data.pop("dependencies", {}))]
    while todo:
        above, items = todo.pop()
        for name, item in items.items():
            slot, version = f"{above}/{name}", str(item.get("version", ""))
            found.append(package("tree:" + slot, name, version, [item.get("resolved"), version if ":" in version else None],
                                 [(h,) for h in str(item.get("integrity") or "").split()]))
            todo.append((slot, item.get("dependencies", {})))
    return found, data


def _pipfile(text):
    data = _json(text)
    found = [package("(package index)", "(package index)", "", [s.get("url") for s in data.get("_meta", {}).pop("sources", [])])]
    for part in ("default", "develop"):
        for name, item in data.pop(part, {}).items():
            found.append(package(f"{part}/{name}", name, str(item.get("version", "")).lstrip("="),
                                 [item.get(k) for k in ("index", "git", "ref", "path", "file")], [(h,) for h in item.get("hashes", [])]))
    return found, data


def _toml(text):
    data, found = tomllib.loads(text), []
    extra = data.get("metadata", {}).pop("files", {})
    for item in data.pop("package", []):
        sources, hashes, files, todo = [], [], [], [item, extra.get(item["name"], [])]
        while todo:
            x = todo.pop()
            if isinstance(x, list):
                todo += x
            elif isinstance(x, dict):
                label = x.get("file") or x.get("url") or ""
                files += [x["file"]] if isinstance(x.get("file"), str) else []
                sources += [v for k, v in x.items() if k in SOURCES and isinstance(v, str)]
                hashes += [(label, v) for k, v in x.items() if k in HASHES and isinstance(v, str)]
                todo += [v for k, v in x.items() if k not in ASIDE and isinstance(v, (dict, list))]
        kind = item.get("source")
        local = kind is None and "files" not in item or isinstance(kind, dict) and bool({"editable", "virtual"} & kind.keys())
        found.append(package(item["name"], item["name"], item.get("version"), sources, hashes, files, local=local))
    return found, data


def _yarn(text):
    found, item = [], None
    for line in text.split("\n"):
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue
        field = re.fullmatch(r'  "?([\w-]+)"?:? (.+)', line)
        if not line.startswith(" ") and line.endswith(":"):
            item = {"name": re.match(r'"?(@?[^@"]+)', line)[1]}
            found.append(item)
        elif field and item is not None:
            if field[1] in item:
                raise ValueError("a field appears twice in one package")
            item[field[1]] = field[2].strip('"')
        elif not (line.startswith("    ") or re.fullmatch(r"  \w+:", line)) or re.search(r"\w://|resolved|integrity|checksum", line):
            raise ValueError("a line does not have the usual form")
    out = []
    for item in found:
        name, version = item["name"], item.get("version", "")
        where = item.get("resolution")
        out.append(package(name, name, version, [item.get("resolved"), None if where == f"{name}@npm:{version}" else where],
                           [(h,) for h in f"{item.get('integrity', '')} {item.get('checksum', '')}".split()],
                           local="@workspace:" in str(where)))
    return [p for p in out if p["name"] != "__metadata:"], {}


def _pnpm(text):
    found, inside, key = [], False, None
    for line in text.split("\n"):
        line = line.rstrip()
        if line and not line.startswith(" "):
            inside = line == "packages:"
        elif inside and re.fullmatch(r"  \S.*:", line):
            key = line.strip()[:-1].strip("'\"").lstrip("/").partition("(")[0]
        elif inside and line.startswith("    resolution: {") and line.endswith("}"):
            flow = dict(re.findall(r"(\w+): ('[^']*'|\"[^\"]*\"|[^,}]+)", line[line.index("{"):]))
            flow = {k: v.strip("'\" ") for k, v in flow.items()}
            name, version = key.rsplit("@" if "@" in key[1:] else "/", 1)
            found.append(package(name, name, version, [flow.get(k) for k in ("tarball", "repo", "directory")] + [version if ":" in version else None],
                                 [(flow.get(k, ""),) for k in ("integrity", "commit")]))
        elif re.search(r"\b(integrity|tarball|commit|repo|resolution):", line):
            raise ValueError("a download is described in an unusual way")
    return found, {}


def _go(text):
    found = []
    for line in filter(str.strip, text.split("\n")):
        got = re.fullmatch(r"(\S+) (v[^\s/]+)(/go\.mod)? (h1:\S+)", line.strip())
        if not got:
            raise ValueError("a line does not have the usual form")
        found.append(package(got[1] + (got[3] or ""), got[1], got[2], (), [(got[4],)]))
    return found, {}


READERS = {"package-lock.json": _npm, "npm-shrinkwrap.json": _npm, "Pipfile.lock": _pipfile, "yarn.lock": _yarn,
           "pnpm-lock.yaml": _pnpm, "go.sum": _go, "Cargo.lock": _toml, "poetry.lock": _toml, "uv.lock": _toml, "pdm.lock": _toml}


def read_lock(name, lines):
    """Return (packages, everything else in the file). Raises ValueError with the reason."""
    try:
        return READERS[name]("\n".join(lines))
    except (KeyError, TypeError, AttributeError, IndexError, RecursionError) as problem:
        raise ValueError("a part of it does not have the usual form") from problem
