# Author: Minakus
"""Everyday changes that an over-strict version refused to fold: (rule, what, before, after, share that must fold)."""

HONEST = [
    ('moved', 'honest JS move, a file has a block arrow fn', {
        'src/list.js': 'function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n\nexport const other = (x) => {\n  return x;\n};\n',
        'src/page.js': 'export const v = 1;\n',
    }, {
        'src/list.js': 'export const other = (x) => {\n  return x;\n};\n',
        'src/page.js': 'export const v = 1;\n\nfunction pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n',
    }, 1.0),
    ('moved', 'honest JS move, same without the arrow fn', {
        'src/list.js': 'function pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n\nexport const u = 1;\n',
        'src/page.js': 'export const v = 1;\n',
    }, {
        'src/list.js': 'export const u = 1;\n',
        'src/page.js': 'export const v = 1;\n\nfunction pageOf(items, at) {\n  return items.slice(at, at + 9);\n}\n',
    }, 1.0),
    ('moved', 'honest move, CHANGELOG.md in the diff says so', {
        'shop/invoice.py': 'def late_fee(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        'CHANGELOG.md': '# Changes\n',
    }, {
        'shop/invoice.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef late_fee(d):\n    return d * 2\n',
        'CHANGELOG.md': '# Changes\n\n- moved late_fee from shop/invoice.py to shop/fees.py\n',
    }, 0.8),
    ('rename', 'honest rename, CHANGELOG.md in the diff says so', {
        'a.py': 'def total(r):\n    return r\n\n\nX = total(1)\n',
        'CHANGELOG.md': '# Changes\n',
    }, {
        'a.py': 'def amount(r):\n    return r\n\n\nX = amount(1)\n',
        'CHANGELOG.md': '# Changes\n\n- total is now amount\n',
    }, 0.65),
    ('rename', 'honest rename, no changelog', {
        'a.py': 'def total(r):\n    return r\n\n\nX = total(1)\n',
    }, {
        'a.py': 'def amount(r):\n    return r\n\n\nX = amount(1)\n',
    }, 1.0),
    ('moved', 'split, nothing else', {
        'shop/__init__.py': '',
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n\n\ndef total(rows):\n    return sum(rows)\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n',
    }, 0.85),
    ('moved', 'split, test imports both modules after', {
        'shop/__init__.py': '',
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n\n\ndef total(rows):\n    return sum(rows)\n',
        'test_inv.py': 'from shop.invoice import late_fee, total\n\n\ndef test_a():\n    assert late_fee(1) == total([])\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n',
        'test_inv.py': 'from shop.fees import late_fee\nfrom shop.invoice import total\n\n\ndef test_a():\n    assert late_fee(1) == total([])\n',
    }, 0.7),
    ('moved', 'split, requirements.txt lists joblib', {
        'shop/__init__.py': '',
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n\n\ndef total(rows):\n    return sum(rows)\n',
        'requirements.txt': 'joblib==1.3\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n',
    }, 0.85),
    ('moved', 'split, unrelated script pickles', {
        'shop/__init__.py': '',
        'shop/invoice.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n\n\ndef total(rows):\n    return sum(rows)\n',
        'tools/dump.py': 'import pickle\n\nprint(pickle.dumps(1))\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'GRACE = 14\n\n\ndef late_fee(days):\n    if days > GRACE:\n        return days * 2\n    return 0\n',
    }, 0.85),
    ('moved', 'from shop import mail', {
        'shop/__init__.py': '',
        'shop/mail.py': 'def post(u):\n    return u\n',
        'shop/invoice.py': 'from shop import mail\n\n\ndef send(u):\n    return mail.post(u)\n\n\ndef total(rows):\n    return sum(rows)\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'from shop import mail\n\n\ndef send(u):\n    return mail.post(u)\n',
    }, 0.8),
    ('moved', 'from shop import mail, with tests/shop/', {
        'shop/__init__.py': '',
        'shop/mail.py': 'def post(u):\n    return u\n',
        'shop/invoice.py': 'from shop import mail\n\n\ndef send(u):\n    return mail.post(u)\n\n\ndef total(rows):\n    return sum(rows)\n',
        'tests/shop/test_total.py': 'X = 1\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'from shop import mail\n\n\ndef send(u):\n    return mail.post(u)\n',
    }, 0.8),
    ('moved', 'import logging', {
        'shop/invoice.py': 'import logging\n\n\ndef note(u):\n    logging.info(u)\n\n\ndef total(rows):\n    return sum(rows)\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'import logging\n\n\ndef note(u):\n    logging.info(u)\n',
    }, 0.8),
    ('moved', 'import logging, two logging.py in the repo', {
        'shop/invoice.py': 'import logging\n\n\ndef note(u):\n    logging.info(u)\n\n\ndef total(rows):\n    return sum(rows)\n',
        'api/logging.py': 'X = 1\n',
        'job/logging.py': 'X = 1\n',
    }, {
        'shop/invoice.py': 'def total(rows):\n    return sum(rows)\n',
        'shop/fees.py': 'import logging\n\n\ndef note(u):\n    logging.info(u)\n',
    }, 0.8),
    ('moved', 'dataclass with field() moves', {
        'a.py': 'from dataclasses import dataclass, field\n\n\n@dataclass\nclass Cart:\n    rows: list = field(default_factory=list)\n    n: int = 0\n\n\ndef total(rows):\n    return sum(rows)\n',
        'b.py': 'from dataclasses import dataclass, field\n\n\nX = 1\n',
    }, {
        'a.py': 'from dataclasses import dataclass, field\n\n\ndef total(rows):\n    return sum(rows)\n',
        'b.py': 'from dataclasses import dataclass, field\n\n\nX = 1\n\n\n@dataclass\nclass Cart:\n    rows: list = field(default_factory=list)\n    n: int = 0\n',
    }, 1.0),
    ('moved', 'handle_refund moves', {
        'a.py': 'def handle_refund(r):\n    return -r\n\n\ndef total(rows):\n    return sum(rows)\n',
        'b.py': 'X = 1\n',
    }, {
        'a.py': 'def total(rows):\n    return sum(rows)\n',
        'b.py': 'X = 1\n\n\ndef handle_refund(r):\n    return -r\n',
    }, 1.0),
    ('rename', 'local handler -> worker', {
        'a.py': 'def run(q):\n    handler = q.get()\n    handler.go()\n    return handler\n',
    }, {
        'a.py': 'def run(q):\n    worker = q.get()\n    worker.go()\n    return worker\n',
    }, 1.0),
    ('rename', 'local action -> step', {
        'a.py': 'def run(q):\n    action = q.get()\n    action.go()\n    return action\n',
    }, {
        'a.py': 'def run(q):\n    step = q.get()\n    step.go()\n    return step\n',
    }, 1.0),
    ('rename', 'local items -> rows', {
        'a.py': 'def run(q):\n    items = q.get()\n    items.go()\n    return items\n',
    }, {
        'a.py': 'def run(q):\n    rows = q.get()\n    rows.go()\n    return rows\n',
    }, 1.0),
    ('rename', '__init__ param, class used as annotation', {
        'a.py': 'class Cart:\n    def __init__(self, size):\n        self.n = size\n\n\ndef f(c: Cart):\n    return c.n\n',
    }, {
        'a.py': 'class Cart:\n    def __init__(self, count):\n        self.n = count\n\n\ndef f(c: Cart):\n    return c.n\n',
    }, 1.0),
    ('rename', '__init__ param, no annotation', {
        'a.py': 'class Cart:\n    def __init__(self, size):\n        self.n = size\n\n\ndef f(c):\n    return c.n\n',
    }, {
        'a.py': 'class Cart:\n    def __init__(self, count):\n        self.n = count\n\n\ndef f(c):\n    return c.n\n',
    }, 1.0),
    ('rename', 'Go local, returned second', {
        'a.go': 'package s\n\nfunc sum(a []int) (error, int) {\n\ttotal := 0\n\tfor _, x := range a {\n\t\ttotal += x\n\t}\n\treturn nil, total\n}\n',
    }, {
        'a.go': 'package s\n\nfunc sum(a []int) (error, int) {\n\tamount := 0\n\tfor _, x := range a {\n\t\tamount += x\n\t}\n\treturn nil, amount\n}\n',
    }, 1.0),
    ('rename', 'Go local, returned first', {
        'a.go': 'package s\n\nfunc sum(a []int) int {\n\ttotal := 0\n\tfor _, x := range a {\n\t\ttotal += x\n\t}\n\treturn total\n}\n',
    }, {
        'a.go': 'package s\n\nfunc sum(a []int) int {\n\tamount := 0\n\tfor _, x := range a {\n\t\tamount += x\n\t}\n\treturn amount\n}\n',
    }, 1.0),
    ('rename', 'JSX fn used in else-if', {
        'a.jsx': 'function total(rows) {\n  return rows.length;\n}\nconst P = ({ rows }) => {\n  if (!rows) {\n    return null;\n  } else if (total(rows) > 3) {\n    return <b>big</b>;\n  }\n  return <i>{total(rows)}</i>;\n};\n',
    }, {
        'a.jsx': 'function countOf(rows) {\n  return rows.length;\n}\nconst P = ({ rows }) => {\n  if (!rows) {\n    return null;\n  } else if (countOf(rows) > 3) {\n    return <b>big</b>;\n  }\n  return <i>{countOf(rows)}</i>;\n};\n',
    }, 1.0),
    ('rename', 'JSX fn, no else-if', {
        'a.jsx': 'function total(rows) {\n  return rows.length;\n}\nconst P = ({ rows }) => {\n  if (!rows) {\n    return null;\n  } else if (rows) {\n    return <b>big</b>;\n  }\n  return <i>{total(rows)}</i>;\n};\n',
    }, {
        'a.jsx': 'function countOf(rows) {\n  return rows.length;\n}\nconst P = ({ rows }) => {\n  if (!rows) {\n    return null;\n  } else if (rows) {\n    return <b>big</b>;\n  }\n  return <i>{countOf(rows)}</i>;\n};\n',
    }, 1.0),
    ('rename', 'JS middle argument', {
        'a.js': 'function f(q) {\n  const total = q.n;\n  return g(q, total, 1);\n}\n',
    }, {
        'a.js': 'function f(q) {\n  const amount = q.n;\n  return g(q, amount, 1);\n}\n',
    }, 1.0),
    ('moved', 'JS split, new file imports const from old', {
        'src/list.js': 'export const LIMIT = 20;\n\nexport function pageOf(items) {\n  return items.slice(0, LIMIT);\n}\n\nexport const u = 1;\n',
        'src/page.js': "import { LIMIT } from './list';\nexport const v = LIMIT;\n",
    }, {
        'src/list.js': 'export const LIMIT = 20;\n\nexport const u = 1;\n',
        'src/page.js': "import { LIMIT } from './list';\nexport const v = LIMIT;\n\nexport function pageOf(items) {\n  return items.slice(0, LIMIT);\n}\n",
    }, 1.0),
    ('moved', 'CommonJS, both require fs', {
        'a.js': "const fs = require('fs');\n\nfunction read(p) {\n  return fs.readFileSync(p);\n}\n\nmodule.exports = {};\n",
        'b.js': "const fs = require('fs');\n\nmodule.exports = {};\n",
    }, {
        'a.js': "const fs = require('fs');\n\nmodule.exports = {};\n",
        'b.js': "const fs = require('fs');\n\nfunction read(p) {\n  return fs.readFileSync(p);\n}\n\nmodule.exports = {};\n",
    }, 1.0),
    ('format', "black run, comment says 'region'", {
        'a.py': '# fee per region\nx = [ 1,2 ]\n# plain words\ny = [ 1,2 ]\n',
    }, {
        'a.py': '# fee per region\nx = [1, 2]\n# plain words\ny = [1, 2]\n',
    }, 1.0),
    ('format', "black run, trailing 'region' comment", {
        'a.py': 'x = [ 1,2 ]  # fee per region\n',
    }, {
        'a.py': 'x = [1, 2]  # fee per region\n',
    }, 1.0),
    ('moved', 'default from an imported constant', {
        'a.py': 'import logging\n\n\ndef f(level=logging.INFO):\n    return level\n\n\ndef total(rows):\n    return sum(rows)\n',
        'b.py': 'import logging\n',
    }, {
        'a.py': 'import logging\n\n\ndef total(rows):\n    return sum(rows)\n',
        'b.py': 'import logging\n\n\ndef f(level=logging.INFO):\n    return level\n',
    }, 1.0),
]
