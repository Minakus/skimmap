# Author: Minakus
"""Lock files of Cargo, uv, Poetry and PDM."""
import re
import tomllib

from .lockentry import digest, package

SOURCES = {"url", "git", "path", "directory", "resolved_reference", "revision"}
HASHES = {"hash", "checksum"}
ASIDE = {"dependencies", "dev-dependencies", "optional-dependencies", "extras", "metadata", "resolution-markers", "source"}


def _hex(text):
    if not re.fullmatch(r"[0-9a-fA-F]+", text):
        raise ValueError("a hash does not have the usual form")
    return text


def toml(text):
    data, found = tomllib.loads(text), []
    extra = data.get("metadata", {}).pop("files", {})
    for item in data.pop("package", []):
        kind, sources, indexes, hashes, files, local = item.get("source"), [], [], [], [], False
        if isinstance(kind, str):  # Cargo
            (indexes if kind.startswith(("registry+", "sparse+")) else sources).append(kind)
        elif isinstance(kind, dict):  # uv, poetry
            home = kind.get("editable") or kind.get("virtual")
            local = home is not None and not re.match(r"\.\.|/|\w:", home)
            index = kind.get("type") == "legacy" or "registry" in kind
            (indexes if index else sources).extend(v for k, v in kind.items() if k not in ("type", "reference", "editable", "virtual") and isinstance(v, str))
            sources += [home] if home is not None and not local else []
        todo = [item, extra.get(item["name"], [])]
        while todo:
            x = todo.pop()
            if isinstance(x, list):
                todo += x
            elif isinstance(x, dict):
                label = x.get("file") or x.get("url") or ""
                files += [x["file"]] if isinstance(x.get("file"), str) else []
                sources += [v for k, v in x.items() if k in SOURCES and isinstance(v, str)]
                hashes += [(label, _hex(v) if k == "checksum" else digest(v)) for k, v in x.items() if k in HASHES and isinstance(v, str)]
                todo += [v for k, v in x.items() if k not in ASIDE and isinstance(v, (dict, list))]
        found.append(package(item["name"], item["name"], item.get("version"), sources, hashes, files, local=local, indexes=indexes))
    return found, data
