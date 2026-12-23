# Author: Minakus
"""Build the demo repository: a made-up web shop, and one big "tidy up" branch with a few real changes in it.

    python tools/make_demo.py some/empty/folder
    cd some/empty/folder
    git diff main | python -m skimmap
"""
import json
import re
import subprocess
import sys
from pathlib import Path

from demo_files import ACCOUNTS, CHECKOUT, COUNTRIES, IMPORTS, MAIL, PACKAGES, STORAGE, TEST, UTILS

PARTS = (Path(__file__).parent / "demo_utils.txt").read_text(encoding="utf-8").strip("\n").split("\n=====\n")


def fake_hash(text):
    value = 7
    for sign in text:
        value = (value * 31 + ord(sign)) % 10 ** 38
    return value


def lock(patch):
    """An npm lock file for packages that do not exist."""
    rows = {}
    for n, name in enumerate(PACKAGES):
        version = f"{n % 4 + 1}.{n % 7}.{patch if n % 3 else 0}"
        rows[f"node_modules/{name}"] = {
            "version": version, "resolved": f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz",
            "integrity": f"sha512-{fake_hash(name + version):040d}==", "license": "MIT"}
    return json.dumps({"name": "shop", "lockfileVersion": 3, "packages": rows}, indent=2) + "\n"


def before():
    return {
        "shop/__init__.py": "", "shop/utils.py": UTILS + "\n\n" + "\n\n\n".join(PARTS) + "\n",
        "shop/accounts.py": ACCOUNTS, "shop/checkout.py": CHECKOUT, "shop/mail.py": MAIL, "shop/storage.py": STORAGE,
        "tests/test_utils.py": TEST, "shop/countries.json": json.dumps(COUNTRIES, indent=2) + "\n",
        "web/package.json": '{\n  "name": "shop",\n  "dependencies": {\n    "json-kit": "^3.0.1"\n  }\n}\n',
        "web/package-lock.json": lock(1),
    }


def swap(text, *pairs):
    for old, new in pairs:
        assert old in text, old
        text = text.replace(old, new)
    return text


def after():
    """What the "tidy up" branch did. Three edits, marked "real", change what the shop does."""
    files = before()
    del files["shop/utils.py"]
    for name, imports, body in zip(("money", "dates", "text"), IMPORTS, PARTS):
        files[f"shop/{name}.py"] = imports + "\n\n" + body + "\n"
    files["shop/money.py"] = swap(  # real: refunds more than was paid
        files["shop/money.py"], ("period_days - used_days", "period_days + used_days"))
    files["shop/accounts.py"] = swap(  # real: blocked customers can order
        re.sub(r"'([^']*)'", r'"\1"', files["shop/accounts.py"]), ("get_user", "load_customer"),
        ('row["blocked"] or not row["email_checked"]', 'row["blocked"] and not row["email_checked"]'))
    files["shop/checkout.py"] = swap(
        files["shop/checkout.py"], ("get_user", "load_customer"),
        ("from shop.utils import delivery_day, from_cents, order_total, plural\n",
         "from shop.dates import delivery_day\nfrom shop.money import from_cents, order_total\nfrom shop.text import plural\n"))
    files["shop/mail.py"] = swap(  # real: failed mails disappear
        files["shop/mail.py"], ("    with smtplib", "    try:\n        _deliver(to, subject, body)\n    except OSError:\n"
                                "        pass\n\n\ndef _deliver(to, subject, body):\n    with smtplib"))
    files["tests/test_utils.py"] = swap(files["tests/test_utils.py"], ("shop.utils", "shop.money"))
    files["shop/countries.json"] = json.dumps(COUNTRIES, indent=4) + "\n"
    files["web/package.json"] = swap(files["web/package.json"], ("^3.0.1", "^3.0.4"))
    files["web/package-lock.json"] = lock(4)
    return files


def main():
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        sys.exit(f"{folder} is not empty")

    def git(*args):
        subprocess.run(["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.com", *args], cwd=folder, check=True)

    git("init", "-q", "-b", "main")
    git("config", "core.autocrlf", "false")
    known = set()
    for files, message in ((before(), "A small web shop"), (after(), "Tidy up: split utils, rename, reformat")):
        for name in known - set(files):
            (folder / name).unlink()
        for name, text in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(text.encode("utf-8"))
        known = set(files)
        git("add", "-A")
        git("commit", "-q", "-m", message)
        if files["shop/mail.py"] == MAIL:
            git("switch", "-q", "-c", "tidy-up")


if __name__ == "__main__":
    main()
