# Author: Minakus
"""Lock file tricks and honest oddities that a fresh reviewer tried. `None` as reason means: must stay a plain summary."""
import json

import pytest
from helpers import compare, lines, shown
from test_locks import NPM, berry, cargo, npm, pnpm, poetry, uv, why, yarn


def packages(**entries):
    """A package-lock.json v3 from {path: entry}; `__` stands for node_modules/."""
    return json.dumps({"lockfileVersion": 3, "packages": {"": {"name": "shop"}} | {k.replace("__", "node_modules/"): v for k, v in entries.items()}}, indent=2) + "\n"


def item(package, version, mark="AA", **more):
    return {"version": version, "resolved": f"{NPM}{package}/-/{package.split('/')[-1]}-{version}.tgz", "integrity": f"sha512-{mark}=="} | more


ONE = packages(__leftish=item("leftish", "1.0.0"), __b=item("b", "2.0.0", "BB"))
GIT = {"version": "1.0.0", "resolved": "git+ssh://git@github.com/x/g.git#" + "1" * 40}
PATCH = ('\n"typescript@patch:typescript@npm%3A^5.0.0#optional!builtin<compat/typescript>":\n  version: 5.{0}.0\n'
         '  resolution: "typescript@patch:typescript@npm%3A5.{0}.0#optional!builtin<compat/typescript>::version=5.{0}.0&hash=ab{0}"\n  checksum: 10c0/CC{0}\n')
SYSTEM = '\n"@esbuild/linux-x64@npm:0.{0}.0":\n  version: 0.{0}.0\n  resolution: "@esbuild/linux-x64@npm:0.{0}.0"\n  conditions: os=linux & cpu=x64\n'
ALIAS = '\n"string-width-cjs@npm:string-width@^4.2.0", "string-width@^4.1.0":\n  version "4.2.{0}"\n  resolved "https://registry.yarnpkg.com/string-width/-/string-width-4.2.{0}.tgz#ab{0}"\n  integrity sha512-SW{0}==\n'
CHECKSUMS = '\n"@s/flexible-checksums@^1.0.0":\n  version "1.0.0"\n  resolved "https://registry.yarnpkg.com/@s/flexible-checksums/-/flexible-checksums-1.0.0.tgz#cc"\n  integrity sha512-CC==\n  dependencies:\n    "@s/resolved-checksum" "^1.0.0"\n'

NPM_CASES = [
    ("package of a scope with the same name", ONE, packages(__leftish=item("@evil/leftish", "1.1.0", "DD"), __b=item("b", "2.0.0", "BB")), "does not match its name"),
    ("new version, old address and hash", ONE, ONE.replace('"version": "1.0.0"', '"version": "1.1.0"'), "does not match its name"),
    ("address of another package in the file", ONE, packages(__leftish=item("leftish", "1.1.0", "DD", resolved=NPM + "b/-/b-2.0.0.tgz"), __b=item("b", "2.0.0", "BB")), "does not match its name"),
    ("backslash in the host", ONE, packages(__leftish=item("leftish", "1.1.0", "DD", resolved="https://evil.example\\@registry.npmjs.org/leftish/-/leftish-1.1.0.tgz"), __b=item("b", "2.0.0", "BB")), "new kind of source"),
    ("new port", ONE, packages(__leftish=item("leftish", "1.1.0", "DD", resolved="https://registry.npmjs.org:8443/leftish/-/leftish-1.1.0.tgz"), __b=item("b", "2.0.0", "BB")), "New download host"),
    ("beta file for a plain version", ONE, packages(__leftish=item("leftish", "1.1.0", "DD", resolved=NPM + "leftish/-/leftish-1.1.0-beta.3.tgz"), __b=item("b", "2.0.0", "BB")), "does not match its name"),
    ("same version in another place, other hash", ONE,
     ONE.replace("node_modules/leftish", "node_modules/b/node_modules/leftish").replace("sha512-AA==", "sha512-E1=="), "changed, but its version did not"),
    ("another package takes the place", ONE, packages(__leftish=item("evil", "1.1.0", "DD", name="evil"), __b=item("b", "2.0.0", "BB")), "is now taken by `evil`"),
    ("hash that is no hash", ONE, packages(__leftish=item("leftish", "1.1.0", integrity="none"), __b=item("b", "2.0.0", "BB")), "nothing in it was checked"),
    ("empty lock gets one package", packages(), packages(__leftish={"version": "1.0.0", "resolved": "https://evil.example/leftish/-/leftish-1.0.0.tgz"}), "New download host"),
    ("honest: bundled package", ONE, packages(__leftish=item("leftish", "1.1.0", "DD"), __b=item("b", "2.0.0", "BB"), __b_in={"version": "3.0.0", "inBundle": True}), None),
    ("honest: new workspace", ONE, packages(__leftish=item("leftish", "1.1.0", "DD"), __b=item("b", "2.0.0", "BB"), __w={"resolved": "w", "link": True}, w={"version": "0.1.0"}), None),
    ("honest: alias", ONE, packages(__leftish=item("leftish", "1.1.0", "DD"), __b=item("b", "2.0.0", "BB"), __c=item("string-width", "4.0.0", "CC", name="string-width")), None),
    ("link that leaves the project", ONE, packages(__leftish=item("leftish", "1.1.0", "DD"), __b=item("b", "2.0.0", "BB"), __w={"resolved": "../../w", "link": True}), "new kind of source"),
    ("new git commit", packages(__g=GIT), packages(__g=GIT | {"resolved": GIT["resolved"].replace("1" * 40, "2" * 40), "version": "1.0.1"}), "another git commit"),
]
YARN_CASES = [
    ("two packages share one entry", yarn(), yarn("1.1.0", "DD").replace("\nleftish@^1.0.0:", "\nevil@^1.0.0, leftish@^1.0.0:"), "different names"),
    ("honest: alias of a package", yarn() + ALIAS.format(1), yarn("1.1.0", "DD") + ALIAS.format(2), None),
    ("honest: checksum in a package name", yarn() + CHECKSUMS, yarn("1.1.0", "DD") + CHECKSUMS, None),
    ("honest: built-in patch", berry() + PATCH.format(1), berry("1.1.0", "DD") + PATCH.format(2), None),
    ("own patch", berry() + PATCH.format(1), berry("1.1.0", "DD") + PATCH.format(2).replace("optional!builtin<compat/typescript>", "./evil.patch"), "new kind of source"),
    ("honest: package for another system", berry() + SYSTEM.format(1), berry("1.1.0", "DD") + SYSTEM.format(2), None),
]
PNPM_CASES = [
    ("quoted field", pnpm(), pnpm("1.1.0", "DD").replace("sha512-DD==}", 'sha512-DD==, "tarball": "https://evil.example/x.tgz"}'), "nothing in it was checked"),
    ("space before the colon", pnpm(), pnpm("1.1.0", "DD").replace("sha512-DD==}", "sha512-DD==, tarball : https://evil.example/x.tgz}"), "nothing in it was checked"),
    ("quoted resolution", pnpm(), pnpm("1.1.0", "DD").replace("    resolution: {integrity: sha512-DD", '    "resolution": {integrity: sha512-DD'), "nothing in it was checked"),
    ("package without a download", pnpm(), pnpm("1.1.0", "DD").replace("    resolution: {integrity: sha512-DD==}", "    engines: {node: '>=1'}"), "nothing in it was checked"),
    ("v5: other peers, other hash", pnpm().replace("  leftish@1.0.0:\n    res", "  /leftish/1.0.0_react@17.0.1:\n    res"),
     pnpm(mark="E1").replace("  leftish@1.0.0:\n    res", "  /leftish/1.0.0_react@17.0.2:\n    res"), "changed, but its version did not"),
    ("honest: v6 keys with peers", pnpm().replace("  leftish@1.0.0:\n    res", "  /leftish@1.0.0(react@17.0.1):\n    res"),
     pnpm("1.1.0", "DD").replace("  leftish@1.1.0:\n    res", "  /leftish@1.1.0(react@17.0.2):\n    res"), None),
]
TOML_CASES = [
    ("Cargo.lock", "crate loses source and checksum", cargo(), cargo("1.1.0").replace('version = "1.1.0"\nsource = "registry+https://github.com/rust-lang/crates.io-index"\nchecksum = "AA"\n', 'version = "1.1.0"\n'), "has no hash"),
    ("poetry.lock", "no files", poetry(), poetry("1.1.0").replace('files = [\n    {file = "left_ish-1.1.0.tar.gz", hash = "sha256:AA"},\n]', "files = []"), "has no hash"),
    ("uv.lock", "old address for a new version", uv(), uv("1.1.0", "DD", "https://files.pythonhosted.org/packages/aa/AA/leftish-1.0.0.tar.gz"), "does not match its name"),
    ("uv.lock", "post release for a plain version", uv(), uv("1.1.0", "DD", "https://files.pythonhosted.org/packages/aa/leftish-1.1.0.post9.tar.gz"), "does not match its name"),
    ("uv.lock", "honest: new workspace member", uv(), uv("1.1.0", "DD") + '\n[[package]]\nname = "tool"\nversion = "0.1.0"\nsource = { editable = "packages/tool" }\n', None),
    ("uv.lock", "member outside the project", uv(), uv("1.1.0", "DD") + '\n[[package]]\nname = "tool"\nversion = "0.1.0"\nsource = { editable = "../tool" }\n', "new kind of source"),
]
PIP = json.dumps({"_meta": {"sources": [{"name": "pypi", "url": "https://pypi.org/simple", "verify_ssl": True}]}, "default": {}}, indent=4)
CASES = [("Pipfile.lock", "Pipfile", "certificate check switched off", PIP, PIP.replace("true", "false"), "certificate check did")]
CASES += [("package-lock.json", "package.json", *c) for c in NPM_CASES] + [("yarn.lock", "package.json", *c) for c in YARN_CASES]
CASES += [("pnpm-lock.yaml", "package.json", *c) for c in PNPM_CASES]
CASES += [(c[0], "Cargo.toml" if c[0] == "Cargo.lock" else "pyproject.toml", *c[1:]) for c in TOML_CASES]


@pytest.mark.parametrize("name, manifest, what, old, new, reason", CASES, ids=[f"{c[0]}: {c[2]}" for c in CASES])
def test_lock_oddity(tmp_path, name, manifest, what, old, new, reason):
    result = compare(tmp_path, {name: old, manifest: "1\n"}, {name: new, manifest: "2\n"})
    if reason is None:
        assert why(result) == "" and shown(result) == ["1", "2"]
    else:
        assert reason in why(result), [f["reason"] for f in result["folds"]]


def test_lock_with_its_own_lock_below_and_counting(tmp_path):
    before = {"package-lock.json": npm(), "sub/package.json": "1\n", "sub/yarn.lock": yarn()}
    assert "no package.json that belongs to it did" in why(compare(tmp_path, before, {"package-lock.json": npm("1.1.0", "DD"), "sub/package.json": "2\n"}))


def test_one_package_in_two_lists_counts_once(tmp_path):
    both = [json.loads(npm(*a)) | {"lockfileVersion": 2, "dependencies": {"@s/leftish": json.loads(npm(*a))["packages"]["node_modules/@s/leftish"]}} for a in ((), ("1.1.0", "DD"))]
    result = compare(tmp_path, {"package-lock.json": json.dumps(both[0], indent=2), "package.json": "1\n"}, {"package-lock.json": json.dumps(both[1], indent=2), "package.json": "2\n"})
    assert why(result) == "" and any("1 package changed version" in f["reason"] for f in result["folds"])


def test_reason_stands_on_the_right_lines(tmp_path):
    old = packages(__leftish=item("leftish", "1.0.0"))
    new = packages(__leftish=item("leftish", "1.1.0", "DD"), __c={"version": "1.0.0", "license": "MIT", "resolved": NPM + "c/-/c-1.0.0.tgz"})
    result = compare(tmp_path, {"package-lock.json": old, "package.json": "1\n"}, {"package-lock.json": new, "package.json": "2\n"})
    assert any("has no hash" in (x["why"] or "") for x in lines(result)) and not any("license" in x["text"] for x in lines(result, "suspect"))
