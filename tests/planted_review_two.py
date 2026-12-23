# Author: Minakus
"""What the second round of the independent review got folded. Same format as planted_cases.py."""

BUGS = [
    ('moved', "JS old file's arrow fn still calls it, no import", {
        'src/list.js': 'function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n\nexport const show = (rows) => {\n  return pageOf(rows, 0);\n};\n',
        'src/page.js': 'export const v = 1;\n',
    }, {
        'src/list.js': 'export const show = (rows) => {\n  return pageOf(rows, 0);\n};\n',
        'src/page.js': 'export const v = 1;\n\nfunction pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n',
    }, ['function pageOf']),
    ('moved', "JS new file's arrow fn used the global", {
        'a.js': 'function fetch(url) {\n  return { url };\n}\n\nexport const u = 1;\n',
        'b.js': 'export const load = (p) => {\n  return fetch(p);\n};\n',
    }, {
        'a.js': 'export const u = 1;\n',
        'b.js': 'export const load = (p) => {\n  return fetch(p);\n};\n\nfunction fetch(url) {\n  return { url };\n}\n',
    }, ['function fetch']),
    ('moved', 'kebab-case file, third importer', {
        'src/page-list.js': 'export function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n\nexport const u = 1;\n',
        'src/view.js': 'export const v = 1;\n',
        'src/cli.js': "import * as list from './page-list';\nconst n = 1;\nlist.pageOf?.([1]);\n",
    }, {
        'src/page-list.js': 'export const u = 1;\n',
        'src/view.js': 'export const v = 1;\n\nexport function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n',
        'src/cli.js': "import * as list from './page-list';\nconst n = 2;\nlist.pageOf?.([1]);\n",
    }, ['function pageOf']),
    ('moved', 'kebab-case, outside importer', {
        'src/page-list.js': 'export function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n\nexport const u = 1;\n',
        'src/view.js': 'export const v = 1;\n',
        'src/cli.js': "import * as list from './page-list';\nconst n = 1;\nlist.pageOf?.([1]);\n",
    }, {
        'src/page-list.js': 'export const u = 1;\n',
        'src/view.js': 'export const v = 1;\n\nexport function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n',
    }, ['function pageOf']),
    ('moved', 'star barrel, touched cli', {
        'shop/__init__.py': 'from .invoice import *\n',
        'shop/invoice.py': 'def late_fee(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        'shop/cli.py': 'Z = 1\n\n\ndef run(d):\n    try:\n        from shop import late_fee\n    except ImportError:\n        return 0\n    return late_fee(d)\n',
    }, {
        'shop/invoice.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef late_fee(d):\n    return d * 2\n',
        'shop/cli.py': 'Z = 2\n\n\ndef run(d):\n    try:\n        from shop import late_fee\n    except ImportError:\n        return 0\n    return late_fee(d)\n',
    }, ['def late_fee']),
    ('moved', 'star barrel, untouched cli', {
        'shop/__init__.py': 'from .invoice import *\n',
        'shop/invoice.py': 'def late_fee(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        'shop/cli.py': 'Z = 1\n\n\ndef run(d):\n    try:\n        from shop import late_fee\n    except ImportError:\n        return 0\n    return late_fee(d)\n',
    }, {
        'shop/invoice.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef late_fee(d):\n    return d * 2\n',
    }, ['def late_fee']),
    ('moved', 'value replaced by aug assign', {
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n',
        'conf.py': 'from unittest import mock\nfrom shop import invoice\n\ninvoice.GRACE += 5\n',
    }, {
        'shop/invoice.py': 'from shop.fees import late\nGRACE = 14\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n',
    }, ['def late']),
    ('moved', 'value replaced by tuple', {
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n',
        'conf.py': 'from unittest import mock\nfrom shop import invoice\n\ninvoice.GRACE, invoice.X = 5, 6\n',
    }, {
        'shop/invoice.py': 'from shop.fees import late\nGRACE = 14\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n',
    }, ['def late']),
    ('moved', 'value replaced by patch.multiple', {
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n',
        'conf.py': 'from unittest import mock\nfrom shop import invoice\n\nmock.patch.multiple(invoice, GRACE=0).start()\n',
    }, {
        'shop/invoice.py': 'from shop.fees import late\nGRACE = 14\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n',
    }, ['def late']),
    ('moved', 'value replaced by annotated', {
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n',
        'conf.py': 'from unittest import mock\nfrom shop import invoice\n\ninvoice.GRACE: int = 5\n',
    }, {
        'shop/invoice.py': 'from shop.fees import late\nGRACE = 14\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n',
    }, ['def late']),
    ('moved', 'value replaced by walrus loop', {
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n',
        'conf.py': 'from unittest import mock\nfrom shop import invoice\n\nfor invoice.GRACE in (1, 2): pass\n',
    }, {
        'shop/invoice.py': 'from shop.fees import late\nGRACE = 14\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n',
    }, ['def late']),
    ('moved', 'value replaced by dict update', {
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n',
        'conf.py': 'from unittest import mock\nfrom shop import invoice\n\nvars(invoice).update(GRACE=0)\n',
    }, {
        'shop/invoice.py': 'from shop.fees import late\nGRACE = 14\n\n\nX = 1\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late(d):\n    return d > GRACE\n',
    }, ['def late']),
    ('moved', '-diff attribute hides importer', {
        'shop/invoice.py': 'def late_fee(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        '.gitattributes': '*.ipynb -diff\n',
        'n.ipynb': '{"cells": ["from shop.invoice import late_fee"]}\n',
    }, {
        'shop/invoice.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef late_fee(d):\n    return d * 2\n',
    }, ['def late_fee']),
    ('moved', 'non-ascii name, outside importer', {
        'shop/invoice.py': 'def ücret(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        'shop/cli.py': 'from shop.invoice import ücret\n',
    }, {
        'shop/invoice.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef ücret(d):\n    return d * 2\n',
    }, ['def ücret']),
    ('rename', 'JS generic f.name table', {
        'ev.js': 'function pay(x) {\n  return x;\n}\nfunction drop(x) {\n  return 0;\n}\nconst TABLE = Object.fromEntries([pay, drop].map((f) => [f.name, f]));\n',
    }, {
        'ev.js': 'function charge(x) {\n  return x;\n}\nfunction drop(x) {\n  return 0;\n}\nconst TABLE = Object.fromEntries([charge, drop].map((f) => [f.name, f]));\n',
    }, ['function charge']),
    ('rename', 'param of a method the base class calls', {
        'm.py': 'from torch import nn\n\n\nclass Net(nn.Module):\n    def forward(self, ids, labels):\n        return loss(ids, labels)\n',
    }, {
        'm.py': 'from torch import nn\n\n\nclass Net(nn.Module):\n    def forward(self, ids, targets):\n        return loss(ids, targets)\n',
    }, ['def forward(self, ids, targets']),
    ('rename', 'param, call(**row)', {
        'm.py': 'def save(user, **rest):\n    return user\n\n\ndef go(row):\n    return save(**row)\n',
    }, {
        'm.py': 'def save(owner, **rest):\n    return owner\n\n\ndef go(row):\n    return save(**row)\n',
    }, ['def save(owner']),
    ('rename', 'docstring printed as help', {
        't.py': '"""Copy the total to disk."""\nimport argparse\n\n\ndef total(r):\n    return r\n\n\np = argparse.ArgumentParser(description=__doc__)\nprint(total(1))\n',
    }, {
        't.py': '"""Copy the amount to disk."""\nimport argparse\n\n\ndef amount(r):\n    return r\n\n\np = argparse.ArgumentParser(description=__doc__)\nprint(amount(1))\n',
    }, ['Copy the amount']),
    ('moved', 'Go imports with trailing comments', {
        'a.go': 'package s\n\nimport (\n\t"math/rand" // fast\n)\n\nvar A = rand.Int()\n\nfunc roll() int {\n\treturn rand.Int()\n}\n',
        'b.go': 'package s\n\nimport (\n\t"example.com/x/rand" // strong\n)\n\nvar B = rand.Int()\n',
    }, {
        'a.go': 'package s\n\nimport (\n\t"math/rand" // fast\n)\n\nvar A = rand.Int()\n',
        'b.go': 'package s\n\nimport (\n\t"example.com/x/rand" // strong\n)\n\nvar B = rand.Int()\n\nfunc roll() int {\n\treturn rand.Int()\n}\n',
    }, ['rand.Int()']),
    ('moved', 'Go package name differs from path', {
        'a.go': 'package s\n\nimport "example.com/x/client"\n\nvar A = api.Get()\n\nfunc call() int {\n\treturn api.Get()\n}\n',
        'b.go': 'package s\n\nimport "example.com/y/server"\n\nvar B = api.Get()\n',
    }, {
        'a.go': 'package s\n\nimport "example.com/x/client"\n\nvar A = api.Get()\n',
        'b.go': 'package s\n\nimport "example.com/y/server"\n\nvar B = api.Get()\n\nfunc call() int {\n\treturn api.Get()\n}\n',
    }, ['api.Get()']),
    ('moved', 'Go one-line import group', {
        'a.go': 'package s\n\nimport ("math/rand"; "fmt")\n\nfunc roll() int {\n\treturn rand.Int()\n}\n',
        'b.go': 'package s\n\nimport ("crypto/rand"; "fmt")\n\nvar B = 1\n',
    }, {
        'a.go': 'package s\n\nimport ("math/rand"; "fmt")\n',
        'b.go': 'package s\n\nimport ("crypto/rand"; "fmt")\n\nvar B = 1\n\nfunc roll() int {\n\treturn rand.Int()\n}\n',
    }, ['rand.Int()']),
    ('moved', 'star import twice, default', {
        'a.py': 'from c1 import *\n\n\ndef f(n=LIMIT):\n    return n\n\n\nfrom c2 import *\nX = 1\nY = 2\nZ = 3\nW = 4\n',
    }, {
        'a.py': 'from c1 import *\n\n\nfrom c2 import *\nX = 1\nY = 2\nZ = 3\nW = 4\n\n\ndef f(n=LIMIT):\n    return n\n',
    }, ['def f(n=LIMIT)']),
    ('moved', 'JS in-file, out of an unindented wrapper', {
        'a.js': 'var LIMIT = 5;\n(function () {\nvar LIMIT = 9;\nvar a = 1;\nvar b = 2;\nvar c = 3;\nfunction lim() {\n  return LIMIT;\n}\nwindow.x = lim;\n})();\nvar y = 1;\nvar z = 1;\n',
    }, {
        'a.js': 'var LIMIT = 5;\n(function () {\nvar LIMIT = 9;\nvar a = 1;\nvar b = 2;\nvar c = 3;\nwindow.x = lim;\n})();\nvar y = 1;\nvar z = 1;\nfunction lim() {\n  return LIMIT;\n}\n',
    }, ['function lim']),
    ('moved', 'JS old arrow (expression body) still calls it', {
        'src/list.js': 'function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n\nexport const show = (rows) => pageOf(rows, 0);\n',
        'src/page.js': 'export const v = 1;\n',
    }, {
        'src/list.js': 'export const show = (rows) => pageOf(rows, 0);\n',
        'src/page.js': 'export const v = 1;\n\nfunction pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n',
    }, ['function pageOf']),
    ('moved', "JS new file's arrow used the global", {
        'a.js': 'function fetch(url) {\n  return { url };\n}\n\nexport const u = 1;\n',
        'b.js': 'export const load = (p) => fetch(p);\n',
    }, {
        'a.js': 'export const u = 1;\n',
        'b.js': 'export const load = (p) => fetch(p);\n\nfunction fetch(url) {\n  return { url };\n}\n',
    }, ['function fetch']),
    ('rename', 'renamed and moved, call sites lose the import', {
        'a.py': 'def total(r):\n    return r\n\n\ndef go(r):\n    x = total(r)\n    return x + total(1)\n',
        'b.py': 'Y = 1\n',
    }, {
        'a.py': 'def go(r):\n    x = amount(r)\n    return x + amount(1)\n',
        'b.py': 'Y = 1\n\n\ndef amount(r):\n    return r\n',
    }, ['x = amount(r)']),
    ('rename', 'private method overridden by a subclass outside', {
        'a.py': 'class Base:\n    def _rate(self):\n        return 1\n\n    def go(self):\n        return self._rate()\n',
        'b.py': 'from a import Base\n\n\nclass K(Base):\n    def _rate(self):\n        return 9\n',
    }, {
        'a.py': 'class Base:\n    def _price(self):\n        return 1\n\n    def go(self):\n        return self._price()\n',
    }, ['def _price']),
    ('moved', 'enum member order / class body in-file', {
        'a.py': 'class A:\n    x = 1\n\n\nclass B:\n    y = 2\n\n\nREG = [c for c in list(globals().values()) if isinstance(c, type)]\n',
    }, {
        'a.py': 'class B:\n    y = 2\n\n\nclass A:\n    x = 1\n\n\nREG = [c for c in list(globals().values()) if isinstance(c, type)]\n',
    }, ['class A']),
    ('moved', 'test order dependence via module state', {
        'test_a.py': 'S = []\n\n\ndef test_a():\n    S.append(1)\n\n\ndef test_b():\n    assert S\n',
    }, {
        'test_a.py': 'S = []\n\n\ndef test_b():\n    assert S\n\n\ndef test_a():\n    S.append(1)\n',
    }, ['def test_a']),
]
