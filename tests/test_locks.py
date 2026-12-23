# Author: Minakus
"""Every readable lock format: an honest version bump gets a summary, each kind of tampering is shown in full."""
import json

import pytest
from helpers import change, compare, glanced, lines, shown, start

NPM = "https://registry.npmjs.org/"


def npm(version="1.0.0", mark="AA", url=None, **more):
    entry = {"version": version, "resolved": url or f"{NPM}@s/leftish/-/leftish-{version}.tgz", "integrity": f"sha512-{mark}=="} | more
    return json.dumps({"name": "shop", "lockfileVersion": 3, "packages": {"": {"name": "shop"}, "node_modules/@s/leftish": {
        k: v for k, v in entry.items() if v is not None}, "node_modules/b": {
            "version": "2.0.0", "resolved": NPM + "b/-/b-2.0.0.tgz", "integrity": "sha512-BB=="}}}, indent=2) + "\n"


def old_npm(version="1.0.0", mark="AA", url=None):
    inner = {"version": version, "resolved": url or f"{NPM}leftish/-/leftish-{version}.tgz", "integrity": f"sha512-{mark}=="}
    outer = {"version": "2.0.0", "resolved": NPM + "b/-/b-2.0.0.tgz", "integrity": "sha512-BB==", "dependencies": {"leftish": inner}}
    return json.dumps({"lockfileVersion": 1, "dependencies": {"b": outer}}, indent=2) + "\n"


def yarn(version="1.0.0", mark="AA", url=None):
    url = url or f"https://registry.yarnpkg.com/leftish/-/leftish-{version}.tgz#{mark}"
    return f'''# yarn lockfile v1


"@s/b@^2.0.0", "@s/b@^2.1.0":
  version "2.0.0"
  resolved "https://registry.yarnpkg.com/@s/b/-/b-2.0.0.tgz#BB"
  integrity sha512-BB==
  dependencies:
    leftish "^1.0.0"

leftish@^1.0.0:
  version "{version}"
  resolved "{url}"
  integrity sha512-{mark}==
'''


def berry(version="1.0.0", mark="AA", url=None):
    return f'''__metadata:
  version: 8
  cacheKey: 10

"b@npm:^2.0.0":
  version: 2.0.0
  resolution: "b@npm:2.0.0"
  checksum: 10c0/BB
  languageName: node
  linkType: hard

"leftish@npm:^1.0.0":
  version: {version}
  resolution: "{url or f'leftish@npm:{version}'}"
  checksum: 10c0/{mark}
  languageName: node
  linkType: hard

"shop@workspace:.":
  version: 0.0.0-use.local
  resolution: "shop@workspace:."
  languageName: unknown
  linkType: soft
'''


def pnpm(version="1.0.0", mark="AA", url=None):
    return f'''lockfileVersion: '9.0'

importers:

  .:
    dependencies:
      leftish:
        specifier: ^1.0.0
        version: {version}

packages:

  '@s/b@2.0.0':
    resolution: {{integrity: sha512-BB==}}
    engines: {{node: '>=6'}}

  leftish@{version}:
    resolution: {{integrity: sha512-{mark}=={f", tarball: {url}" if url else ""}}}

snapshots:

  '@s/b@2.0.0': {{}}

  leftish@{version}: {{}}
'''


def cargo(version="1.0.0", mark="AA", url=None):
    index = "registry+https://github.com/rust-lang/crates.io-index"
    return f'''version = 3

[[package]]
name = "b"
version = "2.0.0"
source = "{index}"
checksum = "BB"

[[package]]
name = "leftish"
version = "{version}"
source = "{url or index}"
checksum = "{mark}"

[[package]]
name = "shop"
version = "0.1.0"
dependencies = [
 "b",
]
'''


def uv(version="1.0.0", mark="AA", url=None):
    files = "https://files.pythonhosted.org/packages"
    return f'''version = 1

[[package]]
name = "leftish"
version = "{version}"
source = {{ registry = "https://pypi.org/simple" }}
sdist = {{ url = "{url or f'{files}/aa/{mark}/leftish-{version}.tar.gz'}", hash = "sha256:{mark}", size = 1 }}
wheels = [
    {{ url = "{files}/bb/leftish-{version}-py3-none-any.whl", hash = "sha256:w{mark}", size = 2 }},
]

[[package]]
name = "shop"
version = "0.1.0"
source = {{ editable = "." }}
'''


def poetry(version="1.0.0", mark="AA", url=None):
    source = f'\n[package.source]\ntype = "legacy"\nurl = "{url}"\nreference = "x"\n' if url else ""
    return f'''[[package]]
name = "left.ish"
version = "{version}"
optional = false
files = [
    {{file = "left_ish-{version}.tar.gz", hash = "sha256:{mark}"}},
]
{source}
[metadata]
content-hash = "{version}"
'''


def pdm(version="1.0.0", mark="AA", url=None):
    source = f'url = "{url}"\n' if url else ""
    return f'''[metadata]
groups = ["default"]
lock_version = "4.5.0"
content_hash = "sha256:{version.replace('.', '')}"

[[package]]
name = "leftish"
version = "{version}"
{source}summary = "Left"
groups = ["default"]
files = [
    {{file = "leftish-{version}-py3-none-any.whl", hash = "sha256:{mark}"}},
]
'''


def pipfile(version="1.0.0", mark="AA", url="https://pypi.org/simple"):
    return json.dumps({"_meta": {"sources": [{"name": "pypi", "url": url}]}, "default": {"leftish": {
        "hashes": ["sha256:11", f"sha256:{mark}"], "index": "pypi", "version": "==" + version}}, "develop": {}}, indent=4) + "\n"


def go(version="v1.0.0", mark="AA"):
    return f"a.io/b v2.0.0 h1:BB=\na.io/b v2.0.0/go.mod h1:CC=\na.io/leftish {version} h1:{mark}=\na.io/leftish {version}/go.mod h1:m{mark}=\n"


FORMATS = {"package-lock.json": (npm, "package.json"), "npm-shrinkwrap.json": (old_npm, "package.json"), "yarn.lock": (yarn, "package.json"),
           "web/yarn.lock": (berry, "web/package.json"), "pnpm-lock.yaml": (pnpm, "package.json"), "Cargo.lock": (cargo, "Cargo.toml"),
           "uv.lock": (uv, "pyproject.toml"), "poetry.lock": (poetry, "pyproject.toml"), "pdm.lock": (pdm, "pyproject.toml"), "Pipfile.lock": (pipfile, "Pipfile"), "go.sum": (go, "go.mod")}
READ = pytest.mark.parametrize("name", FORMATS)
ODD = ["https://evil.example/leftish/-/leftish-1.1.0.tgz", "HTTPS://EVIL.example/leftish-1.1.0.tgz", "git+ssh://git@evil.example/leftish.git#1",
       "http://registry.npmjs.org/leftish/-/leftish-1.1.0.tgz", "file:../leftish-1.1.0.tgz", "../leftish-1.1.0.tgz"]


def run(folder, name, old, new):
    manifest = FORMATS[name][1]
    return compare(folder, {name: old, manifest: "1\n"}, {name: new, manifest: "2\n"})


def why(result):
    return " / ".join(sorted({x["why"] for x in lines(result, "suspect")}))


@READ
def test_honest_bump_gets_one_summary(tmp_path, name):
    result = run(tmp_path, name, FORMATS[name][0](), FORMATS[name][0]("v1.1.0" if name == "go.sum" else "1.1.0", "DD"))
    assert why(result) == "" and shown(result) == ["1", "2"]
    summary, = [f for f in result["folds"] if f["rule"] == "lock"]
    assert ": 1 package changed version, 0 added, 0 removed" in summary["reason"] and "1.0.0 to" in summary["checks"][0]


@READ
def test_same_version_with_another_hash(tmp_path, name):
    result = run(tmp_path, name, FORMATS[name][0](), FORMATS[name][0](mark="E1E1"))
    assert "changed, but its version did not" in why(result) and any("E1E1" in x for x in shown(result))


@READ
def test_lock_that_cannot_be_read_is_never_called_checked(tmp_path, name):
    result = run(tmp_path, name, FORMATS[name][0](), FORMATS[name][0]() + "<<<<<<< HEAD\n  integrity: x\n")
    assert "nothing in it was checked" in why(result) and not glanced(result)


@pytest.mark.parametrize("name", [n for n in FORMATS if n != "go.sum"])
@pytest.mark.parametrize("url", ODD)
def test_new_source_is_shown(tmp_path, name, url):
    result = run(tmp_path, name, FORMATS[name][0](), FORMATS[name][0]("1.1.0", "DD", url))
    assert any(url in x for x in shown(result)), why(result)


@pytest.mark.parametrize("name, url", [
    ("package-lock.json", NPM + "evil/-/leftish-1.1.0.tgz"), ("package-lock.json", NPM + "@s/leftish/-/leftish-1.0.9.tgz"),
    ("yarn.lock", "https://registry.yarnpkg.com/leftish/-/leftish-9.9.9.tgz#DD"),
    ("uv.lock", "https://files.pythonhosted.org/packages/aa/leftish_evil-1.1.0.tar.gz")])
def test_address_that_does_not_fit_the_package(tmp_path, name, url):
    result = run(tmp_path, name, FORMATS[name][0](), FORMATS[name][0]("1.1.0", "DD", url))
    assert "does not match its name and version" in why(result) and any(url in x for x in shown(result))


def test_missing_hash_install_script_and_repeated_key(tmp_path):
    start(tmp_path, {"package.json": "1\n", "package-lock.json": npm()})
    twice = npm("1.1.0", "DD").replace('"version": "2.0.0"', '"version": "2.0.0", "version": "2.0.1"')
    for text, reason in ((npm("1.1.0", integrity=None), "has no hash"), (npm("1.1.0", "DD", hasInstallScript=True), "runs a script when it is installed"),
                         (twice, "a key appears twice"), (npm(integrity=None), "changed, but its version did not")):
        assert reason in why(change(tmp_path, {"package.json": "2\n", "package-lock.json": text}))


def test_unknown_format_and_foreign_manifest(tmp_path):
    before = {"Gemfile": "1\n", "Gemfile.lock": "GEM\n  a (1.0)\n", "a/package.json": "1\n", "a/package-lock.json": npm(), "b/package.json": "1\n",
              "b/package-lock.json": npm(), "package-lock.json": npm(), "w/x/package.json": "1\n"}
    start(tmp_path, before)
    result = change(tmp_path, {"Gemfile": "2\n", "Gemfile.lock": "GEM\n  a (1.1)\n"})
    assert "cannot read this kind of lock file" in why(result)
    result = change(tmp_path, before | {"a/package-lock.json": npm("1.1.0", "DD"), "b/package.json": "2\n"})
    assert "no package.json that belongs to it did" in why(result)
    result = change(tmp_path, before | {"package-lock.json": npm("1.1.0", "DD"), "b/package.json": "2\n"})
    assert "no package.json that belongs to it did" in why(result)
    result = change(tmp_path, before | {"package-lock.json": npm("1.1.0", "DD"), "w/x/package.json": "2\n"})
    assert why(result) == "" and any("together with w/x/package.json" in f["reason"] for f in result["folds"])
