# Author: Minakus
"""Source text of the made-up web shop used by make_demo.py."""

UTILS = '''import re
from calendar import monthrange
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from unicodedata import normalize

HOME_COUNTRY = "NL"
REFUND_FEE = 150
TAX_RATE = 21
'''
IMPORTS = [
    'from decimal import ROUND_HALF_UP, Decimal\n\nHOME_COUNTRY = "NL"\nREFUND_FEE = 150\nTAX_RATE = 21\n',
    "import re\nfrom calendar import monthrange\nfrom datetime import date, timedelta\n",
    "import re\nfrom unicodedata import normalize\n",
]
ACCOUNTS = '''from shop.storage import read_row, write_row


def get_user(user_id):
    row = read_row('customers', user_id)
    if row is None:
        raise KeyError(user_id)
    return row


def rename(user_id, name):
    row = get_user(user_id)
    row['name'] = name.strip()
    write_row('customers', user_id, row)


def set_address(user_id, street, city):
    row = get_user(user_id)
    row['address'] = {'street': street, 'city': city}
    write_row('customers', user_id, row)


def can_order(user_id):
    row = get_user(user_id)
    if row['blocked'] or not row['email_checked']:
        return False
    return row['open_invoices'] < 3


def close(user_id):
    row = get_user(user_id)
    if row['open_invoices'] > 0:
        raise ValueError('pay the open invoices first')
    row['closed'] = True
    write_row('customers', user_id, row)
'''
CHECKOUT = '''from shop.accounts import can_order, get_user
from shop.mail import send
from shop.storage import write_row
from shop.utils import delivery_day, from_cents, order_total, plural


def place_order(user_id, items, today, coupon=None):
    if not can_order(user_id):
        raise PermissionError("this customer cannot order")
    user = get_user(user_id)
    total = order_total(items, coupon)
    order = {"user": user_id, "items": items, "total": total, "arrives": str(delivery_day(today))}
    write_row("orders", order["arrives"] + str(user_id), order)
    send(user["email"], "Your order", f"{plural(len(items), 'item')}, {from_cents(total)}")
    return order


def reorder(user_id, order, today):
    user = get_user(user_id)
    if user["closed"]:
        raise PermissionError("this account is closed")
    return place_order(user_id, order["items"], today)
'''
MAIL = '''import smtplib


def send(to, subject, body):
    with smtplib.SMTP("localhost") as server:
        server.sendmail("shop@example.com", [to], f"Subject: {subject}\\n\\n{body}")
'''
STORAGE = '''TABLES = {}


def read_row(table, key):
    return TABLES.get(table, {}).get(key)


def write_row(table, key, row):
    TABLES.setdefault(table, {})[key] = row
'''
TEST = '''from shop.utils import refund_amount, split_evenly


def test_split_adds_up():
    assert sum(split_evenly(1000, 3)) == 1000


def test_refund_after_the_end():
    assert refund_amount(3000, 30, 30) == 0
'''
COUNTRIES = {code: {"name": name, "tax": 21 + n % 3, "days": 2 + n % 4} for n, (code, name) in enumerate((
    ("NL", "Netherlands"), ("BE", "Belgium"), ("DE", "Germany"), ("FR", "France"), ("ES", "Spain"), ("IT", "Italy"),
    ("PL", "Poland"), ("SE", "Sweden"), ("AT", "Austria"), ("DK", "Denmark"), ("FI", "Finland"), ("PT", "Portugal"),
    ("IE", "Ireland"), ("GR", "Greece"), ("CZ", "Czechia"), ("HU", "Hungary")))}
PACKAGES = sorted(f"{a}-{b}" for a in "ansi base bytes cache color deep event fast glob json line path".split()
                  for b in "kit lite walk parts pipe view".split())
