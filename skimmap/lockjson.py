# Author: Minakus
"""Lock files of npm and Pipenv."""
import json

from .lockentry import digest, package, sri


def _object(pairs):
    if len({k for k, _ in pairs}) != len(pairs):
        raise ValueError("a key appears twice in the same place")
    return dict(pairs)


def _json(text):
    data = json.loads(text, object_pairs_hook=_object)
    if not isinstance(data, dict):
        raise ValueError("not a lock file")
    return data


def npm(text):
    data, found = _json(text), []
    items = data.pop("packages", {})
    for path, item in items.items():
        name, home = item.get("name") or path.rpartition("node_modules/")[2], item.get("resolved")
        inside = item.get("link") and home in items  # a folder of the project that is listed too
        local = inside or item.get("inBundle") or "node_modules/" not in path and not home
        if path:
            found.append(package(path, name, item.get("version"), [None if inside else home], sri(item.get("integrity")),
                                 script=item.get("hasInstallScript"), local=local))
    todo = [("", data.pop("dependencies", {}))]
    while todo:
        above, tree = todo.pop()
        for name, item in tree.items():
            slot, version = f"{above}/{name}", str(item.get("version", ""))
            inside = version.startswith("file:") and version[5:] in items
            found.append(package("tree:" + slot, name, version, [item.get("resolved"), version if ":" in version and not inside else None],
                                 sri(item.get("integrity")), local=inside or item.get("bundled")))
            todo.append((slot, item.get("dependencies", {})))
    return found, data


def pipfile(text):
    data = _json(text)
    found = [package("(package index)", "(package index)", "", indexes=[
        s.get("url") if s.get("verify_ssl", True) else f"{s.get('url')} without a certificate check" for s in data.get("_meta", {}).pop("sources", [])], local=True)]
    for part in ("default", "develop"):
        for name, item in data.pop(part, {}).items():
            found.append(package(f"{part}/{name}", name, str(item.get("version", "")).lstrip("="),
                                 [item.get(k) for k in ("git", "ref", "path", "file")], [(h,) for h in map(digest, item.get("hashes", []))],
                                 indexes=[item.get("index")]))
    return found, data
