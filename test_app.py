# Run with:  python -m pytest      (install first: python -m pip install pytest)
import os, tempfile
from datetime import date, timedelta
import app

# Money math uses floats, so tests round to cents before comparing.
def fresh_db():
    """Point the app at an empty temporary database so tests never touch money.db."""
    app.DB = os.path.join(tempfile.mkdtemp(), "test.db")
    app.init_db()
    # Starting balances all zero; tomorrow as start day means no Fidelity deposit yet.
    app.START_DEBIT = app.START_CREDIT_OWED = 0
    app.START_BUCKETS = {k: 0 for k in app.START_BUCKETS}
    app.TRACKING_START = date.today() + timedelta(days=1)
    return app.db()

def test_split_adds_up():
    s = app.split_income(1000)
    assert s["savings"] == 700 and s["personal"] == 300
    assert round(sum(s["parts"].values()), 2) == s["savings"]

def test_emergency_fund_is_biggest():
    parts = app.split_income(1000)["parts"]
    assert parts["Emergency Fund"] == max(parts.values())

def test_income_keeps_30_percent_in_debit():
    con = fresh_db()
    con.execute("INSERT INTO income(date, amount, note) VALUES('2026-12-05', 1000, 'check')")
    buckets, savings, debit, owed, total = app.balances(con)
    assert round(debit, 2) == 300 and round(savings, 2) == 700 and round(total, 2) == 1000

def test_expense_lowers_debit():
    con = fresh_db()
    con.execute("INSERT INTO income(date, amount, note) VALUES('2026-12-05', 1000, '')")
    con.execute("INSERT INTO expenses(date, amount, category, note) VALUES('2026-12-06', 40, 'Food', '')")
    assert round(app.balances(con)[2], 2) == 260

def test_card_payment_does_not_change_total():
    con = fresh_db()
    app.START_CREDIT_OWED = 200
    con.execute("INSERT INTO income(date, amount, note) VALUES('2026-12-05', 1000, '')")
    before = app.balances(con)[4]
    con.execute("INSERT INTO expenses(date, amount, category, note) VALUES('2026-12-07', 150, 'Credit Card Payment', '')")
    _, _, debit, owed, total = app.balances(con)
    assert round(owed, 2) == 50 and round(total, 2) == round(before, 2)

def test_months_left_is_at_least_one():
    assert app.months_left("2000-01-01") == 1

def test_expense_from_gifts_lowers_gifts_not_debit():
    con = fresh_db()
    con.execute("INSERT INTO income(date, amount, note) VALUES('2026-12-05', 1000, '')")
    con.execute("INSERT INTO expenses(date, amount, category, note, paid_from) VALUES('2026-12-10', 50, 'Shopping', '', 'Gifts')")
    buckets, savings, debit, owed, total = app.balances(con)
    assert round(debit, 2) == 300
    assert round(buckets["Gifts"], 2) == round(1000 * app.SAVINGS_PCT * app.SPLIT["Gifts"] - 50, 2)
