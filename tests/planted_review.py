# Author: Minakus
"""Renames, layout and comments from a red-team review; most of them were folded in an early version. Same format as planted_cases.py."""

BUGS = [
    ('rename', 'class __name__', {
        'ev.py': 'class PayEvent:\n    pass\n\n\ndef send(bus):\n    e = PayEvent()\n    bus.put(type(e).__name__, e)\n',
    }, {
        'ev.py': 'class ChargeEvent:\n    pass\n\n\ndef send(bus):\n    e = ChargeEvent()\n    bus.put(type(e).__name__, e)\n',
    }, ['class ChargeEvent']),
    ('rename', 'func __name__ table', {
        'ev.py': 'def pay(x):\n    return x\n\n\ndef drop(x):\n    return 0\n\n\nTABLE = {f.__name__: f for f in (pay, drop)}\n',
    }, {
        'ev.py': 'def charge(x):\n    return x\n\n\ndef drop(x):\n    return 0\n\n\nTABLE = {f.__name__: f for f in (charge, drop)}\n',
    }, ['def charge']),
    ('rename', 'JS constructor.name', {
        'ev.js': 'class PayEvent {\n  go() {\n    return 1;\n  }\n}\nfunction send(bus) {\n  const e = new PayEvent();\n  bus.put(e.constructor.name, e);\n}\n',
    }, {
        'ev.js': 'class ChargeEvent {\n  go() {\n    return 1;\n  }\n}\nfunction send(bus) {\n  const e = new ChargeEvent();\n  bus.put(e.constructor.name, e);\n}\n',
    }, ['class ChargeEvent']),
    ('rename', 'JS shorthand, last on line', {
        'a.js': 'function load(q) {\n  const total = q.n;\n  const id = q.id;\n  return res.json({\n    id, total\n  });\n}\n',
    }, {
        'a.js': 'function load(q) {\n  const amount = q.n;\n  const id = q.id;\n  return res.json({\n    id, amount\n  });\n}\n',
    }, ['    id, amount']),
    ('rename', 'JS shorthand, first on line', {
        'a.js': 'function make(q) {\n  const total = q.n;\n  const id = q.id;\n  return {\n    total, id\n  };\n}\n',
    }, {
        'a.js': 'function make(q) {\n  const amount = q.n;\n  const id = q.id;\n  return {\n    amount, id\n  };\n}\n',
    }, ['    amount, id']),
    ('rename', 'module.exports', {
        'list.js': 'function loadRows(q) {\n  return q;\n}\nfunction saveRows(q) {\n  return loadRows(q);\n}\nmodule.exports = {\n  loadRows, saveRows\n};\n',
    }, {
        'list.js': 'function fetchRows(q) {\n  return q;\n}\nfunction saveRows(q) {\n  return fetchRows(q);\n}\nmodule.exports = {\n  fetchRows, saveRows\n};\n',
    }, ['  fetchRows, saveRows']),
    ('rename', 'data- attribute', {
        'a.jsx': "const label = 'x';\nconst b = <div data-label={label} />;\n",
    }, {
        'a.jsx': "const caption = 'x';\nconst b = <div data-caption={caption} />;\n",
    }, ['data-caption']),
    ('rename', 'aria attribute', {
        'a.jsx': "const label = 'x';\nconst b = <button aria-label={label}>ok</button>;\n",
    }, {
        'a.jsx': "const caption = 'x';\nconst b = <button aria-caption={caption}>ok</button>;\n",
    }, ['aria-caption']),
    ('rename', 'JSX visible text', {
        'a.jsx': 'function total(rows) {\n  return rows.length;\n}\nconst b = <p>your total is {total(rows)}</p>;\n',
    }, {
        'a.jsx': 'function amount(rows) {\n  return rows.length;\n}\nconst b = <p>your amount is {amount(rows)}</p>;\n',
    }, ['your amount is']),
    ('rename', '$prefixed property', {
        'a.js': 'function watch(x) {\n  return x;\n}\nscope.$watch = watch(1);\n',
    }, {
        'a.js': 'function observe(x) {\n  return x;\n}\nscope.$observe = observe(1);\n',
    }, ['$observe']),
    ('rename', 'FastAPI dependency param', {
        'api.py': "from fastapi import Depends, FastAPI\n\napp = FastAPI()\n\n\ndef current(token: str):\n    return check(token)\n\n\n@app.get('/me')\ndef me(user=Depends(current)):\n    return user\n",
    }, {
        'api.py': "from fastapi import Depends, FastAPI\n\napp = FastAPI()\n\n\ndef current(secret: str):\n    return check(secret)\n\n\n@app.get('/me')\ndef me(user=Depends(current)):\n    return user\n",
    }, ['def current(secret']),
    ('rename', 'middleware process_exception', {
        'mw.py': 'class Guard:\n    def process_exception(self, r, e):\n        return None\n\n    def again(self, r):\n        return self.process_exception(r, None)\n',
    }, {
        'mw.py': 'class Guard:\n    def on_failure(self, r, e):\n        return None\n\n    def again(self, r):\n        return self.on_failure(r, None)\n',
    }, ['def on_failure']),
    ('rename', 'close protocol', {
        'w.py': 'class Body:\n    def __iter__(self):\n        return iter(())\n\n    def close(self):\n        self.f.stop()\n\n    def __del__(self):\n        self.close()\n',
    }, {
        'w.py': 'class Body:\n    def __iter__(self):\n        return iter(())\n\n    def release(self):\n        self.f.stop()\n\n    def __del__(self):\n        self.release()\n',
    }, ['def release']),
    ('rename', '__class__.__name__ cache key', {
        'm.py': "class Cart:\n    def key(self):\n        return f'{self.__class__.__name__}:1'\n\n\nc = Cart()\n",
    }, {
        'm.py': "class Basket:\n    def key(self):\n        return f'{self.__class__.__name__}:1'\n\n\nc = Basket()\n",
    }, ['class Basket']),
    ('rename', 'dataclass repr', {
        'm.py': 'from dataclasses import dataclass\n\n\n@dataclass\nclass Cart:\n    n: int\n\n\ndef key(n):\n    return str(Cart(n))\n',
    }, {
        'm.py': 'from dataclasses import dataclass\n\n\n@dataclass\nclass Basket:\n    n: int\n\n\ndef key(n):\n    return str(Basket(n))\n',
    }, ['class Basket']),
    ('comment', 'databricks MAGIC', {
        'n.py': '# Databricks notebook source\nx = 1\n\n# COMMAND ----------\n\n# MAGIC %sql\n# MAGIC DELETE FROM pay WHERE day < 30\n',
    }, {
        'n.py': '# Databricks notebook source\nx = 1\n\n# COMMAND ----------\n\n# MAGIC %sql\n# MAGIC DELETE FROM pay\n',
    }, ['# MAGIC DELETE FROM pay']),
    ('comment', 'header above shebang', {
        's.py': '#!/usr/bin/env python3\nprint(1)\n',
    }, {
        's.py': '# Copyright Example\n\n#!/usr/bin/env python3\nprint(1)\n',
    }, ['# Copyright']),
    ('format', 'blank above shebang', {
        's.py': '#!/usr/bin/env python3\nprint(1)\n',
    }, {
        's.py': '\n#!/usr/bin/env python3\nprint(1)\n',
    }, ['']),
    ('comment', 'header pushes coding cookie', {
        's.py': "# -*- coding: latin-1 -*-\nx = 'abc'\n",
    }, {
        's.py': "# Copyright Example\n# All rights reserved\n# -*- coding: latin-1 -*-\nx = 'abc'\n",
    }, ['# Copyright']),
    ('format', 'blank in script block', {
        's.py': '# /// script\n# dependencies = []\n# ///\nx = 1\n',
    }, {
        's.py': '# /// script\n# dependencies = []\n\n# ///\nx = 1\n',
    }, ['']),
    ('format', 'cgo preamble detached', {
        's.go': 'package s\n\n/*\n#cgo CFLAGS: -DSAFE=1\n#include <stdlib.h>\n*/\nimport "C"\n',
    }, {
        's.go': 'package s\n\n/*\n#cgo CFLAGS: -DSAFE=1\n#include <stdlib.h>\n*/\n\nimport "C"\n',
    }, ['']),
    ('comment', 'comment inside C macro', {
        'm.c': 'int f(int a) {\n#define STEP if (a) \\\n  return 0;\n  STEP\n  return 1;\n}\n',
    }, {
        'm.c': 'int f(int a) {\n#define STEP if (a) \\\n// leave early\n  return 0;\n  STEP\n  return 1;\n}\n',
    }, ['// leave early']),
    ('comment', 'nosemgrep', {
        's.js': '// run it\neval(x);\n',
    }, {
        's.js': '// nosemgrep\neval(x);\n',
    }, ['nosemgrep']),
    ('comment', 'Go nosec', {
        's.go': 'package s\n\n// run it\nvar x = y()\n',
    }, {
        's.go': 'package s\n\n// nosec G404\nvar x = y()\n',
    }, ['nosec']),
    ('format', 'JSX text opens fake comment', {
        'a.jsx': 'const a = (\n  <p>\n    Any image/* file\n  </p>\n);\nconst q = `\n  a\n  b`;\n',
    }, {
        'a.jsx': 'const a = (\n  <p>\n    Any image/* file\n  </p>\n);\nconst q = `\n  a\n      b`;\n',
    }, ['      b`;']),
    ('format', 'JSX url hides a tick', {
        'a.jsx': 'const a = <p>http://x.io {f(`\n  a\n  b`)}</p>;\n',
    }, {
        'a.jsx': 'const a = <p>http://x.io {f(`\n  a\n      b`)}</p>;\n',
    }, ['      b`']),
    ('comment', 'jupytext magic', {
        'n.py': '# + \n# !echo left\nx = 1\n',
    }, {
        'n.py': '# + \n# !echo right\nx = 1\n',
    }, ['echo right']),
    ('comment', 'airflow marker', {
        'd.py': '# airflow dag\nfrom f import make\nmake()\n',
    }, {
        'd.py': 'from f import make\nmake()\n',
    }, ['# airflow dag']),
    ('rename', 'rename, entry_points.txt', {
        'pay.py': 'def start():\n    return 1\n\n\nX = start()\n',
        'entry_points.txt': '[console_scripts]\npay = pay:start\n',
    }, {
        'pay.py': 'def launch():\n    return 1\n\n\nX = launch()\n',
    }, ['def launch']),
    ('rename', 'JS inline method', {
        'a.js': 'function total(q) {\n  return q.n;\n}\nexport default { id: 2, total() { return total(1); } };\n',
    }, {
        'a.js': 'function amount(q) {\n  return q.n;\n}\nexport default { id: 2, amount() { return amount(1); } };\n',
    }, ['amount() {']),
    ('rename', 'JS export list', {
        'a.js': 'function loadRows(q) {\n  return q;\n}\nfunction saveRows(q) {\n  return loadRows(q);\n}\nexport {\n  loadRows, saveRows\n};\n',
    }, {
        'a.js': 'function fetchRows(q) {\n  return q;\n}\nfunction saveRows(q) {\n  return fetchRows(q);\n}\nexport {\n  fetchRows, saveRows\n};\n',
    }, ['  fetchRows, saveRows']),
    ('rename', 'data- attribute with call', {
        'a.jsx': 'function label(x) {\n  return x;\n}\nconst b = <div data-label={label(1)} />;\n',
    }, {
        'a.jsx': 'function caption(x) {\n  return x;\n}\nconst b = <div data-caption={caption(1)} />;\n',
    }, ['data-caption']),
    ('rename', 'aria-label with call', {
        'a.jsx': 'function label(x) {\n  return x;\n}\nconst b = <button aria-label={label(1)}>ok</button>;\n',
    }, {
        'a.jsx': 'function caption(x) {\n  return x;\n}\nconst b = <button aria-caption={caption(1)}>ok</button>;\n',
    }, ['aria-caption']),
]
