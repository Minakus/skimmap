# Author: Minakus
"""Moves from a red-team review; most of them were folded in an early version. Same format as planted_cases.py."""

BUGS = [
    ('moved', 'moved below main guard', {
        'a.py': 'def helper():\n    return 1\n\n\ndef main():\n    print(helper())\n\n\nif __name__ == "__main__":\n    main()\n',
    }, {
        'a.py': 'def main():\n    print(helper())\n\n\nif __name__ == "__main__":\n    main()\n\n\ndef helper():\n    return 1\n',
    }, ['def helper']),
    ('moved', 'default rebinds', {
        'a.py': 'LIMIT = 5\n\n\ndef f(n=LIMIT):\n    return n\n\n\nLIMIT = 10\n\n\ndef g():\n    return LIMIT\n',
    }, {
        'a.py': 'LIMIT = 5\n\n\nLIMIT = 10\n\n\ndef g():\n    return LIMIT\n\n\ndef f(n=LIMIT):\n    return n\n',
    }, ['def f(n=LIMIT)']),
    ('moved', 'default reads attribute set in between', {
        'a.py': 'import cfg\n\n\ndef f(n=cfg.limit):\n    return n\n\n\ndef k():\n    a = 1\n    b = 2\n    return a + b\n\n\ncfg.limit = 9\n',
    }, {
        'a.py': 'import cfg\n\n\ndef k():\n    a = 1\n    b = 2\n    return a + b\n\n\ncfg.limit = 9\n\n\ndef f(n=cfg.limit):\n    return n\n',
    }, ['def f(n=cfg.limit)']),
    ('moved', 'monorepo import config', {
        'a/main.py': 'import config\n\n\ndef load(k):\n    return config.LIMIT + k\n\n\nX = 1\n',
        'b/main.py': 'import config\n\n\nY = 1\n',
        'a/config.py': 'LIMIT = 5\n',
        'b/config.py': 'LIMIT = 500\n',
    }, {
        'a/main.py': 'import config\n\n\nX = 1\n',
        'b/main.py': 'import config\n\n\nY = 1\n\n\ndef load(k):\n    return config.LIMIT + k\n',
    }, ['def load']),
    ('moved', 'monorepo app.settings', {
        'svc/a/app/main.py': 'from app.settings import LIMIT\n\n\ndef load(k):\n    return LIMIT + k\n\n\nX = 1\n',
        'svc/b/app/main.py': 'from app.settings import LIMIT\n\n\nY = 1\n',
        'svc/a/app/settings.py': 'LIMIT = 5\n',
        'svc/b/app/settings.py': 'LIMIT = 500\n',
    }, {
        'svc/a/app/main.py': 'from app.settings import LIMIT\n\n\nX = 1\n',
        'svc/b/app/main.py': 'from app.settings import LIMIT\n\n\nY = 1\n\n\ndef load(k):\n    return LIMIT + k\n',
    }, ['def load']),
    ('moved', 'test patches imported helper', {
        'shop/invoice.py': 'from shop.mail import send_mail\n\n\ndef charge(u):\n    send_mail(u)\n    return 1\n\n\ndef other(u):\n    send_mail(u)\n',
        'shop/fees.py': 'from shop.mail import send_mail\n\nX = 1\n',
        'shop/mail.py': 'def send_mail(u):\n    print(u)\n',
        'tests/test_inv.py': "from unittest.mock import patch\nfrom shop import invoice\n\n\ndef test_c():\n    with patch('shop.invoice.send_mail'):\n        assert invoice.charge(1) == 1\n",
    }, {
        'shop/invoice.py': 'from shop.mail import send_mail\nfrom shop.fees import charge\n\n\ndef other(u):\n    send_mail(u)\n',
        'shop/fees.py': 'from shop.mail import send_mail\n\nX = 1\n\n\ndef charge(u):\n    send_mail(u)\n    return 1\n',
    }, ['def charge']),
    ('moved', 'helper replaced from outside', {
        'shop/invoice.py': 'def rate():\n    return 1\n\n\ndef charge(u):\n    return rate() * u\n\n\nX = 1\n',
        'shop/fees.py': 'from shop.invoice import rate\n\nX = 1\n',
        'conf.py': 'from shop import invoice\n\ninvoice.rate = lambda: 5\n',
    }, {
        'shop/invoice.py': 'def rate():\n    return 1\n\n\nX = 1\n',
        'shop/fees.py': 'from shop.invoice import rate\n\nX = 1\n\n\ndef charge(u):\n    return rate() * u\n',
    }, ['def charge']),
    ('moved', 'duplicate exception class', {
        'a.py': 'class NotFound(Exception):\n    pass\n\n\ndef get(k):\n    if not k:\n        raise NotFound(k)\n    return k\n\n\ndef safe(k):\n    try:\n        return get(k)\n    except NotFound:\n        return None\n',
        'b.py': 'class NotFound(Exception):\n    pass\n\n\nX = 1\n',
    }, {
        'a.py': 'from b import get\n\n\nclass NotFound(Exception):\n    pass\n\n\ndef safe(k):\n    try:\n        return get(k)\n    except NotFound:\n        return None\n',
        'b.py': 'class NotFound(Exception):\n    pass\n\n\nX = 1\n\n\ndef get(k):\n    if not k:\n        raise NotFound(k)\n    return k\n',
    }, ['raise NotFound']),
    ('moved', 'duplicate cached helper', {
        'a.py': 'from functools import lru_cache\n\n\n@lru_cache\ndef conn():\n    return object()\n\n\ndef begin():\n    return conn()\n\n\ndef commit():\n    return conn()\n',
        'b.py': 'from functools import lru_cache\n\n\n@lru_cache\ndef conn():\n    return object()\n',
    }, {
        'a.py': 'from functools import lru_cache\n\n\n@lru_cache\ndef conn():\n    return object()\n\n\ndef begin():\n    return conn()\n',
        'b.py': 'from functools import lru_cache\n\n\n@lru_cache\ndef conn():\n    return object()\n\n\ndef commit():\n    return conn()\n',
    }, ['def commit']),
    ('moved', 'third file still imports old place', {
        'shop/invoice.py': 'def late_fee(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        'shop/cli.py': 'Z = 1\n\n\ndef run(d):\n    try:\n        from shop.invoice import late_fee\n    except ImportError:\n        return 0\n    return late_fee(d)\n',
    }, {
        'shop/invoice.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef late_fee(d):\n    return d * 2\n',
        'shop/cli.py': 'Z = 2\n\n\ndef run(d):\n    try:\n        from shop.invoice import late_fee\n    except ImportError:\n        return 0\n    return late_fee(d)\n',
    }, ['def late_fee']),
    ('moved', 'moved name shadows builtin in new file', {
        'a.py': 'def filter(rows, key=None):\n    return [r for r in rows if r != key]\n\n\nX = 1\n',
        'b.py': 'def active(rows):\n    return list(filter(None, rows))\n',
    }, {
        'a.py': 'X = 1\n',
        'b.py': 'def active(rows):\n    return list(filter(None, rows))\n\n\ndef filter(rows, key=None):\n    return [r for r in rows if r != key]\n',
    }, ['def filter']),
    ('moved', 'test into skipped file', {
        'test_a.py': 'def test_pay():\n    assert 1\n\n\nX = 1\n',
        'test_b.py': 'import pytest\n\npytestmark = pytest.mark.skip\n',
    }, {
        'test_a.py': 'X = 1\n',
        'test_b.py': 'import pytest\n\npytestmark = pytest.mark.skip\n\n\ndef test_pay():\n    assert 1\n',
    }, ['def test_pay']),
    ('moved', 'pytest hook leaves conftest', {
        'conftest.py': 'def pytest_configure(config):\n    config.x = 1\n\n\nX = 1\n',
        'tools.py': 'Y = 1\n',
    }, {
        'conftest.py': 'X = 1\n',
        'tools.py': 'Y = 1\n\n\ndef pytest_configure(config):\n    config.x = 1\n',
    }, ['def pytest_configure']),
    ('moved', 'from . import, __init__ stem', {
        'shop/__init__.py': 'def late_fee(d):\n    return d * 2\n\n\nX = 1\n',
        'shop/fees.py': 'Y = 1\n',
        'shop/cli.py': 'def run(d):\n    from . import late_fee\n    return late_fee(d)\n',
    }, {
        'shop/__init__.py': 'X = 1\n',
        'shop/fees.py': 'Y = 1\n\n\ndef late_fee(d):\n    return d * 2\n',
    }, ['def late_fee']),
    ('moved', 'moved above docstring', {
        'a.py': '"""Usage: a"""\nX0 = 0\nX1 = 1\nX2 = 2\nX3 = 3\nX4 = 4\nX5 = 5\nX6 = 6\nX7 = 7\nX8 = 8\n\n\ndef f():\n    return 1\n\n\nprint(__doc__)\n',
    }, {
        'a.py': 'def f():\n    return 1\n\n\n"""Usage: a"""\nX0 = 0\nX1 = 1\nX2 = 2\nX3 = 3\nX4 = 4\nX5 = 5\nX6 = 6\nX7 = 7\nX8 = 8\n\n\nprint(__doc__)\n',
    }, ['def f()']),
    ('moved', 'helper copy with relative import', {
        'p/a.py': 'def rate():\n    from .conf import LIMIT\n    return LIMIT\n\n\ndef f():\n    return rate()\n\n\nX = 1\n',
        'q/b.py': 'def rate():\n    from .conf import LIMIT\n    return LIMIT\n\n\nY = 1\n',
        'p/conf.py': 'LIMIT = 1\n',
        'q/conf.py': 'LIMIT = 9\n',
    }, {
        'p/a.py': 'def rate():\n    from .conf import LIMIT\n    return LIMIT\n\n\nX = 1\n',
        'q/b.py': 'def rate():\n    from .conf import LIMIT\n    return LIMIT\n\n\nY = 1\n\n\ndef f():\n    return rate()\n',
    }, ['def f()']),
    ('moved', 'indirect import-time use in try', {
        'a.py': 'def low():\n    return 1\n\n\ndef high():\n    return low()\n\n\ntry:\n    X = high()\nexcept Exception:\n    X = 0\n',
    }, {
        'a.py': 'def high():\n    return low()\n\n\ntry:\n    X = high()\nexcept Exception:\n    X = 0\n\n\ndef low():\n    return 1\n',
    }, ['def low']),
    ('moved', 'JS second name in const, one line', {
        'a.js': 'const A = 1, LIMIT = 20;\n\nfunction pageOf(items) {\n  return items.slice(0, LIMIT);\n}\n\nexport const u = 1;\n',
        'b.js': 'const B = 1, LIMIT = 500;\n\nexport const w = 1;\n',
    }, {
        'a.js': 'const A = 1, LIMIT = 20;\n\nexport const u = 1;\n',
        'b.js': 'const B = 1, LIMIT = 500;\n\nexport const w = 1;\n\nfunction pageOf(items) {\n  return items.slice(0, LIMIT);\n}\n',
    }, ['LIMIT);']),
    ('moved', 'JS second name in const, two lines', {
        'a.js': 'const A = 1,\n  LIMIT = 20;\n\nfunction pageOf(items) {\n  return items.slice(0, LIMIT);\n}\n\nexport const u = 1;\n',
        'b.js': 'const B = 1,\n  LIMIT = 500;\n\nexport const w = 1;\n',
    }, {
        'a.js': 'const A = 1,\n  LIMIT = 20;\n\nexport const u = 1;\n',
        'b.js': 'const B = 1,\n  LIMIT = 500;\n\nexport const w = 1;\n\nfunction pageOf(items) {\n  return items.slice(0, LIMIT);\n}\n',
    }, ['LIMIT);']),
    ('moved', 'JS shadows global in new file', {
        'a.js': 'function fetch(url) {\n  return { url };\n}\n\nexport const u = 1;\n',
        'b.js': 'export function load(p) {\n  return fetch(p);\n}\n',
    }, {
        'a.js': 'export const u = 1;\n',
        'b.js': 'export function load(p) {\n  return fetch(p);\n}\n\nfunction fetch(url) {\n  return { url };\n}\n',
    }, ['function fetch']),
    ('moved', "above 'use strict'", {
        'a.js': "'use strict';\nlet x0 = 0;\nlet x1 = 1;\nlet x2 = 2;\nlet x3 = 3;\nlet x4 = 4;\nlet x5 = 5;\nlet x6 = 6;\nlet x7 = 7;\n\nfunction pageOf(items) {\n  return items.slice(0, 9);\n}\n",
    }, {
        'a.js': "function pageOf(items) {\n  return items.slice(0, 9);\n}\n\n'use strict';\nlet x0 = 0;\nlet x1 = 1;\nlet x2 = 2;\nlet x3 = 3;\nlet x4 = 4;\nlet x5 = 5;\nlet x6 = 6;\nlet x7 = 7;\n",
    }, ['function pageOf']),
    ('moved', 'index.js importer', {
        'src/index.js': 'export function pageOf(items) {\n  return items.slice(0, 9);\n}\n\nexport const u = 1;\n',
        'src/page.js': 'export const v = 1;\n',
        'src/cli.js': "import * as all from '.';\nall.pageOf?.([1]);\n",
    }, {
        'src/index.js': 'export const u = 1;\n',
        'src/page.js': 'export const v = 1;\n\nexport function pageOf(items) {\n  return items.slice(0, 9);\n}\n',
    }, ['function pageOf']),
    ('moved', 'third JS importer', {
        'src/list.js': 'export function pageOf(items) {\n  return items.slice(0, 9);\n}\n\nexport const u = 1;\n',
        'src/page.js': 'export const v = 1;\n',
        'src/cli.js': "import * as list from './list';\nconst n = 1;\nlist.pageOf?.([1]);\n",
    }, {
        'src/list.js': 'export const u = 1;\n',
        'src/page.js': 'export const v = 1;\n\nexport function pageOf(items) {\n  return items.slice(0, 9);\n}\n',
        'src/cli.js': "import * as list from './list';\nconst n = 2;\nlist.pageOf?.([1]);\n",
    }, ['function pageOf']),
    ('moved', 'Next.js hook leaves page', {
        'pages/a.js': 'export async function getServerSideProps(ctx) {\n  return ctx;\n}\n\nexport const u = 1;\n',
        'lib/x.js': 'export const v = 1;\n',
    }, {
        'pages/a.js': 'export const u = 1;\n',
        'lib/x.js': 'export const v = 1;\n\nexport async function getServerSideProps(ctx) {\n  return ctx;\n}\n',
    }, ['getServerSideProps']),
    ('moved', 'duplicate Enum', {
        'a.py': 'from enum import Enum\n\n\nclass Color(Enum):\n    RED = 1\n\n\ndef is_red(c):\n    return c == Color.RED\n\n\nX = Color.RED\n',
        'b.py': 'from enum import Enum\n\n\nclass Color(Enum):\n    RED = 1\n',
    }, {
        'a.py': 'from enum import Enum\n\n\nclass Color(Enum):\n    RED = 1\n\n\nX = Color.RED\n',
        'b.py': 'from enum import Enum\n\n\nclass Color(Enum):\n    RED = 1\n\n\ndef is_red(c):\n    return c == Color.RED\n',
    }, ['return c == Color.RED']),
    ('moved', 'nested global', {
        'a.py': 'LIMIT = 5\n\n\ndef f():\n    LIMIT = 1\n\n    def g():\n        global LIMIT\n        return LIMIT\n    return g() + LIMIT\n\n\nX = 1\n',
        'b.py': 'LIMIT = 50\n',
    }, {
        'a.py': 'LIMIT = 5\n\n\nX = 1\n',
        'b.py': 'LIMIT = 50\n\n\ndef f():\n    LIMIT = 1\n\n    def g():\n        global LIMIT\n        return LIMIT\n    return g() + LIMIT\n',
    }, ['global LIMIT']),
    ('moved', "above 'use server'", {
        'a.js': "'use server';\nconst x0 = 0;\nconst x1 = 1;\nconst x2 = 2;\nconst x3 = 3;\nconst x4 = 4;\nconst x5 = 5;\nconst x6 = 6;\nconst x7 = 7;\n\nfunction pageOf(items) {\n  return items.slice(0, 9);\n}\n",
    }, {
        'a.js': "function pageOf(items) {\n  return items.slice(0, 9);\n}\n\n'use server';\nconst x0 = 0;\nconst x1 = 1;\nconst x2 = 2;\nconst x3 = 3;\nconst x4 = 4;\nconst x5 = 5;\nconst x6 = 6;\nconst x7 = 7;\n",
    }, ['function pageOf']),
    ('moved', 'class moved, module path changes', {
        'a.py': 'class Cart:\n    def __init__(self):\n        self.n = 1\n\n\ndef key(c):\n    return type(c).__module__\n',
        'b.py': 'Y = 1\n',
    }, {
        'a.py': 'def key(c):\n    return type(c).__module__\n',
        'b.py': 'Y = 1\n\n\nclass Cart:\n    def __init__(self):\n        self.n = 1\n',
    }, ['class Cart']),
    ('moved', 'other file, below its main guard', {
        'a.py': 'def helper():\n    return 1\n\n\nX = 1\n',
        'b.py': "def main():\n    print(helper())\n\n\nif __name__ == '__main__':\n    main()\n",
    }, {
        'a.py': 'X = 1\n',
        'b.py': "def main():\n    print(helper())\n\n\nif __name__ == '__main__':\n    main()\n\n\ndef helper():\n    return 1\n",
    }, ['def helper']),
]
