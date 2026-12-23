# Author: Minakus
"""Changes from the final audit of 0.1.0. Same format as planted_cases.py."""
from planted import FEE, JS, LOCK, PAGE_OF, edit

OLD = {"shop/invoice.py": "GRACE = 14\n\n\n" + FEE + "\n\ndef number(t):\n    return int(t)\n",
       "shop/fees.py": "GRACE = 14\n\n\ndef flat():\n    return 5\n"}
NEW = {"shop/invoice.py": "GRACE = 14\n\n\ndef number(t):\n    return int(t)\n", "shop/fees.py": OLD["shop/fees.py"] + "\n\n" + FEE}


def poked(line, name="boot.py", head="from shop import fees\n\n"):
    """The move, while some file changes GRACE when the program runs."""
    if name in OLD:
        return {k: v + ("\n\n" + line + "\n" if k == name else "") for k, v in OLD.items()}, \
               {k: v + ("\n\n" + line + "\n" if k == name else "") for k, v in NEW.items()}
    return OLD | {name: head + line + "\n"}, NEW


def imports(first, second):
    """pageOf moves between two files that import clamp in the same style from two modules."""
    body = "\n\n" + PAGE_OF.replace("LIMIT", "20")
    old = {"src/list.js": first + body + "\nexport const a = 1;\n", "src/pages.js": second + "\n\nexport const b = 1;\n"}
    return old, {"src/list.js": first + "\n\nexport const a = 1;\n", "src/pages.js": second + "\n\nexport const b = 1;\n" + body[1:]}


def renamed(name, text, old, new, **more):
    more = {k.replace("_", "."): v for k, v in more.items()}
    return {name: text} | more, {name: text.replace(old, new)}


def lock(*swaps):
    """A version bump of leftish in package.json, and something else in the lock file."""
    return LOCK, edit(LOCK, ("package.json", "^1.0.0", "^1.1.0"), *[("package-lock.json", *s) for s in swaps])


BUMP = [('"1.0.0"', '"1.1.0"'), ("leftish-1.0.0", "leftish-1.1.0"), ("AAAA", "CCCC")]
URL = "https://registry.npmjs.org/leftish/-/leftish-1.1.0.tgz"
PIP = '{\n  "default": {\n    "a": {\n      "hashes": [\n        "sha256:11",\n        "sha256:22",\n        "sha256:33"\n      ],\n      "version": "==1.0"\n    }\n  }\n}\n'
CARGO = '[[package]]\nname = "a"\nversion = "1.0.0"\nsource = "git+https://github.com/x/a#1111"\n'
YARN = 'a@^1.0.0:\n  version "1.0.0"\n  resolved "https://registry.yarnpkg.com/a/-/a-1.0.0.tgz#1111"\n  integrity sha512-AA\n'
POETRY = '[[package]]\nname = "a"\nversion = "1.0"\nfiles = [\n    {file = "a-1.0.tar.gz", hash = "sha256:11"},\n]\n'
MOVED = ["days <= GRACE"]
TWO = ["import a from 'fs'; import {{ clamp }} from '{}';", "/* math */ import {{ clamp }} from '{}';", "import {{ clamp /* x */ }} from '{}';",
       "import {{\n  clamp // keep in range\n}} from '{}';", "  import {{ clamp }} from '{}';"]
JOB = "import threading\n\n\nclass Job:\n    def _work(self):\n        return 1\n\n    def go(self):\n        return self._work()\n"

BUGS = [("moved", f"constant of the new home set by `{line}`", *poked(line, *where), MOVED) for line, *where in [
    ("fees.GRACE = 0",), ("def test_x(monkeypatch):\n    monkeypatch.setattr('shop.fees.GRACE', 0)", "test_x.py"),
    ("def late():\n    invoice.GRACE = 30", "shop/fees.py"), ("globals()['GRACE'] = 5", "shop/fees.py"),
    ("globals().update(GRACE=5)", "shop/fees.py"), ("exec('GRACE = 5')", "shop/fees.py"),
    ("setattr(sys.modules[__name__], 'GRACE', 5)", "shop/fees.py")]]
BUGS += [("moved", f"JS import style {n}", *imports(style.format("./math.js"), style.format("./other.js")), ["clamp(page"]) for n, style in enumerate(TWO)]
BUGS += [
    ("moved", "new file still calls the old module", OLD | {"shop/fees.py": "from shop import invoice\n" + OLD["shop/fees.py"].replace("return 5", "return invoice.late_fee(20, 1000)")},
     NEW | {"shop/fees.py": "from shop import invoice\n" + NEW["shop/fees.py"].replace("return 5", "return invoice.late_fee(20, 1000)")}, MOVED),
    ("moved", "a star import picks the function up", OLD | {"main.py": "from legacy import late_fee\nfrom shop.fees import *\n\nprint(late_fee(30, 100))\n"}, NEW, MOVED),
    ("moved", "above a star import with the same name", {"m.py": "from shop.helpers import *\n\nA = 1\n\n\ndef one():\n    return 1\n\n\ndef two():\n    return 2\n\n\ndef clean(t):\n    return t\n"},
     {"m.py": "def clean(t):\n    return t\n\n\nfrom shop.helpers import *\n\nA = 1\n\n\ndef one():\n    return 1\n\n\ndef two():\n    return 2\n"}, ["def clean"]),
    ("rename", "Go struct field", *renamed("r.go", "package r\n\ntype R struct {\n\tID int\n\tOwner string\n}\n\nfunc Owner() string {\n\treturn \"a\"\n}\n\nvar X = R{1, Owner()}\n", "Owner", "Holder"), ["\tHolder string"]),
    ("rename", "Go interface method", *renamed("r.go", "package r\n\ntype S interface { Total() int }\n\nfunc Total() int {\n\treturn 1\n}\n\nvar X = Total()\n", "Total", "Sum"), ["interface { Sum() int }"]),
    ("rename", "JS class field", *renamed("b.js", "class Box {\n  total = 1;\n}\nconst total = 4;\nconsole.log(total, JSON.stringify(new Box()));\n", "total", "sum2"), ["  sum2 = 1;"]),
    ("rename", "JS class field without a value", *renamed("b.js", "class Box {\n  total;\n}\nconst total = 4;\nconsole.log(total);\n", "total", "sum2"), ["  sum2;"]),
    ("rename", "TS readonly field", *renamed("b.ts", "class Box {\n  private readonly total = 1;\n}\nconst total = 4;\nconsole.log(total);\n", "total", "sum2"), ["readonly sum2"]),
    ("rename", "star import hides the new name", *renamed("m.py", "def area(a, b):\n    return a * b\n\n\nfrom math import *\n\n\ndef total():\n    return area(3, 4)\n", "area", "hypot"), ["def hypot"]),
    ("rename", "private method meets another base class", *renamed("job.py", JOB + "\n\nclass JobThread(Job, threading.Thread):\n    pass\n", "_work", "_stop"), ["def _stop"]),
    ("rename", "the same, subclass in another file", *renamed("job.py", JOB, "_work", "_stop", t_py="from job import Job\nimport threading\n\n\nclass T(Job, threading.Thread):\n    pass\n"), ["def _stop"]),
    ("rename", "class with a mangled field", *renamed("v.py", "class Vault:\n    def __init__(self):\n        self.__key = 1\n\n\ndef make():\n    return Vault()\n", "Vault", "Safe", u_py="from v import make\n\nprint(make()._Vault__key)\n"), ["class Safe"]),
    ("rename", "lambda parameter read by a framework", *renamed("api.py", "user = Depends(lambda token: token.lower())\n", "token", "secret"), ["lambda secret"]),
    ("rename", "browser global", *renamed("c.js", "var total = 0;\nfunction add(n) {\n  total += n;\n  return total;\n}\n", "total", "status"), ["var status"]),
    ("rename", "Go embed directive", *renamed("s.go", "package s\n\nimport \"embed\"\n\n//go:embed assets\nvar assets embed.FS\n\nvar X = assets\n", "assets", "legacy"), ["//go:embed legacy"]),
    ("rename", "cgo export", *renamed("s.go", "package s\n\n//export Add\nfunc Add() int {\n\treturn 1\n}\n\nvar X = Add()\n", "Add", "Sum"), ["//export Sum"]),
    ("rename", "JS class field, brace on the next line", *renamed("b.js", "class Box\n{\n  total = 1;\n}\nconst total = 4;\nconsole.log(total, JSON.stringify(new Box()));\n", "total", "amount"), ["  amount = 1;"]),
    ("rename", "TS constructor that makes a field", *renamed("b.ts", "class Box {\n  constructor(private total = 1) {}\n}\nconst total = 4;\nconsole.log(total);\n", "total", "amount"), ["private amount"]),
    ("rename", "browser event handler", *renamed("c.js", "function ready() {\n  return 1;\n}\nready();\n", "ready", "onload"), ["function onload"]),
    ("generated", "source with the same name in another folder", {"api/user.proto": "a\n", "billing/user.proto": "a\n", "api/user_pb.py": "# Code generated. DO NOT EDIT.\n# source: user.proto\nA = 1\n"},
     {"billing/user.proto": "b\n", "api/user_pb.py": "# Code generated. DO NOT EDIT.\n# source: user.proto\nA = 2\n"}, ["A = 2"]),
    ("lock", "address of another package", *lock(("leftish/-/leftish-1.0.0", "evil/-/evil-9.9.9"), ("AAAA", "CCCC")), ["evil-9.9.9"]),
    ("lock", "hash removed", *lock((',\n      "integrity": "sha512-BBBB"', "")), ['"sha512-BBBB"']),
    ("lock", "one of three hashes replaced", {"Pipfile": "a\n", "Pipfile.lock": PIP}, {"Pipfile": "b\n", "Pipfile.lock": PIP.replace('        "sha256:11",\n', "").replace('"sha256:22",', '"sha256:22",\n        "sha256:25",')}, ["sha256:25"]),
    ("lock", "other git commit, same version", {"Cargo.toml": "a\n", "Cargo.lock": CARGO}, {"Cargo.toml": "b\n", "Cargo.lock": CARGO.replace("1111", "2222")}, ["#2222"]),
    ("lock", "other sha1, same version", {"package.json": "{}\n", "yarn.lock": YARN}, {"package.json": '{"a": 1}\n', "yarn.lock": YARN.replace("1111", "2222")}, ["#2222"]),
    ("lock", "extra hash, same version", {"pyproject.toml": "a\n", "poetry.lock": POETRY}, {"pyproject.toml": "b\n", "poetry.lock": POETRY.replace("},\n]", '},\n    {file = "a-1.0-py3-none-any.whl", hash = "sha256:22"},\n]')}, ["sha256:22"]),
    ("lock", "manifest of another folder", {"a/package.json": "{}\n", "a/package-lock.json": LOCK["package-lock.json"], "b/package.json": "{}\n"},
     {"a/package-lock.json": edit(LOCK, *[("package-lock.json", *s) for s in BUMP])["package-lock.json"], "b/package.json": '{"a": 1}\n'}, ["leftish-1.1.0"]),
]
BUGS += [("lock", f"new source written as {odd[:12]}", *lock(*BUMP, (URL, odd)), [odd]) for odd in (
    "https:\\/\\/evil.example\\/leftish-1.1.0.tgz", "HTTPS://evil.example/leftish-1.1.0.tgz", "ftp://evil.example/leftish-1.1.0.tgz", "file:../leftish-1.1.0.tgz")]
BUGS += [("comment", f"instruction `{old}`", {"n.py": f"{old}\nx = 1\n"}, {"n.py": f"{new}\nx = 1\n"}, [new]) for old, new in (
    ("#| eval: true", "#| eval: false"), ("#| export", "#| hide"), ("# | export", "# | hide"), ("# nuitka-project: --standalone", "# nuitka-project: --onefile"),
    ("# autopep8: off", "# autopep8: on"), ("# export", "# hide"), ("#%%", "#%% md"), ("# In[1]:", "# In[2]:"))]
BUGS += [("comment", "C: fall through accepted", {"m.c": "// next\nint a;\n"}, {"m.c": "// FALLTHRU\nint a;\n"}, ["// FALLTHRU"])]
