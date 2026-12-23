# Author: Minakus
"""Choose the reader for a lock file. Readers raise ValueError for anything they do not fully understand."""
import json

from .lockjson import npm, pipfile
from .locktext import go, pnpm, yarn
from .locktoml import toml

READERS = {"package-lock.json": npm, "npm-shrinkwrap.json": npm, "Pipfile.lock": pipfile, "yarn.lock": yarn,
           "pnpm-lock.yaml": pnpm, "go.sum": go, "Cargo.lock": toml, "poetry.lock": toml, "uv.lock": toml, "pdm.lock": toml}


def read_lock(name, lines):
    """Return (packages, everything else in the file). Raises ValueError with the reason."""
    if any(x.startswith(("<<<<<<<", ">>>>>>>")) for x in lines):
        raise ValueError("it has an unresolved merge conflict")
    try:
        return READERS[name]("\n".join(lines))
    except (KeyError, TypeError, AttributeError, IndexError, RecursionError, json.JSONDecodeError) as problem:
        raise ValueError("a part of it does not have the usual form") from problem
