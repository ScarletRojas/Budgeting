from flask import Flask, render_template, request, redirect
import sqlite3
from datetime import date

app = Flask(__name__)
DB = "money.db"

#       BACK DATA, STARTING, SPLIT AND CATEGORIES
TRACKING_START = date(2026, 12, 1)   # the day you start using the app
START_DEBIT = 855.64                   # money in debit on that day
START_CREDIT_OWED = 65.19             # what you owe on your credit card that day
START_BUCKETS = {"Emergency Fund": 9628.78, "Car": 0.00, "Vacation": 1444.32,
                 "Gifts": 962.87, "Fidelity": 251.64}   # money already in each savings bucket
SAVINGS_PCT = 0.70                   # 70% of each check is for savings, 30% stays personal
# How the 70% is divided (must add up to 1.0). Emergency fund is the biggest.
SPLIT = {"Emergency Fund": 0.50, "Car": 0.30, "Vacation": 0.15, "Gifts": 0.05}
FIDELITY_AMOUNT = 50.00              # fixed amount, taken from debit on the 24th
FIDELITY_DAY = 24
CATEGORIES = ["Food", "Gas", "Subscriptions", "Shopping", "School", "Fun", "Credit Card Payment", "Other"]

# Which columns each table has (used to add and edit rows with the same code)
FIELDS = {"income": ["date", "amount", "note"],
          "expenses": ["date", "amount", "category", "paid_from", "note"],
          "goals": ["name", "bucket", "target", "deadline"]}

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row          # lets us use row["amount"]
    return con

def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS income(id INTEGER PRIMARY KEY, date TEXT, amount REAL, note TEXT);
    CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY, date TEXT, amount REAL, category TEXT, note TEXT,
                                        paid_from TEXT DEFAULT 'Debit');
    CREATE TABLE IF NOT EXISTS goals(id INTEGER PRIMARY KEY, name TEXT, bucket TEXT, target REAL, deadline TEXT);
    """)
    # Older databases don't have the paid_from column yet, so add it (old expenses become 'Debit').
    columns = [r[1] for r in con.execute("PRAGMA table_info(expenses)")]
    if "paid_from" not in columns:
        con.execute("ALTER TABLE expenses ADD COLUMN paid_from TEXT DEFAULT 'Debit'")
    con.commit(); con.close()

def fidelity_deposits():
    """How many 24ths have passed since TRACKING_START (the $50 happens automatically)."""
    today, count = date.today(), 0
    y, m = TRACKING_START.year, TRACKING_START.month
    while date(y, m, FIDELITY_DAY) <= today:
        if date(y, m, FIDELITY_DAY) >= TRACKING_START:
            count += 1
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return count

def total_of(con, sql):
    return con.execute(sql).fetchone()[0] or 0

def split_income(amount):
    """The suggestion shown for each check: how much to move, and where."""
    savings = amount * SAVINGS_PCT
    parts = {name: round(savings * share, 2) for name, share in SPLIT.items()}
    return {"savings": round(savings, 2), "personal": round(amount - savings, 2), "parts": parts}

def balances(con):
    income = total_of(con, "SELECT SUM(amount) FROM income")
    # Only expenses paid from debit lower the debit balance
    spent = total_of(con, "SELECT SUM(amount) FROM expenses WHERE paid_from = 'Debit' OR paid_from IS NULL")
    card_paid = total_of(con, "SELECT SUM(amount) FROM expenses WHERE category='Credit Card Payment'")
    fidelity = fidelity_deposits() * FIDELITY_AMOUNT
    buckets = {n: START_BUCKETS.get(n, 0) + income * SAVINGS_PCT * SPLIT.get(n, 0) for n in START_BUCKETS}
    buckets["Fidelity"] += fidelity
    # Expenses paid from a savings bucket (like Gifts) come out of that bucket instead
    for row in con.execute("SELECT paid_from, SUM(amount) AS t FROM expenses "
                           "WHERE paid_from != 'Debit' GROUP BY paid_from"):
        if row["paid_from"] in buckets:
            buckets[row["paid_from"]] -= row["t"]
    savings = sum(buckets.values())
    # All income lands in debit, then the 70% moves out, so debit keeps the 30%.
    debit = START_DEBIT + income * (1 - SAVINGS_PCT) - spent - fidelity
    owed = START_CREDIT_OWED - card_paid
    total = debit + savings - owed       # card debt is subtracted from your total
    return buckets, savings, debit, owed, total

def months_left(deadline):
    d = date.fromisoformat(deadline)
    return max(1, (d.year - date.today().year) * 12 + d.month - date.today().month)

@app.route("/")
def index():
    con = db()
    buckets, savings, debit, owed, total = balances(con)
    incomes = [dict(r, **split_income(r["amount"])) for r in con.execute("SELECT * FROM income ORDER BY date DESC")]
    expenses = con.execute("SELECT * FROM expenses ORDER BY date DESC").fetchall()
    by_category = con.execute("SELECT category, SUM(amount) AS t FROM expenses GROUP BY category ORDER BY t DESC").fetchall()
    goals = []
    for g in con.execute("SELECT * FROM goals ORDER BY deadline"):
        current = buckets.get(g["bucket"], total)   # bucket name, or "Total" = whole balance
        left = max(0, g["target"] - current)
        goals.append(dict(g, current=current, pct=min(100, current / g["target"] * 100) if g["target"] else 0,
                          monthly=left / months_left(g["deadline"])))
    con.close()
    return render_template("index.html", buckets=buckets, savings=savings, debit=debit, owed=owed,
                           total=total, incomes=incomes, expenses=expenses, by_category=by_category,
                           goals=goals, categories=CATEGORIES, today=date.today().isoformat(),
                           max_cat=(by_category[0]["t"] if by_category else 1))

@app.route("/add/<table>", methods=["POST"])
def add(table):
    if table in FIELDS:
        cols = FIELDS[table]
        con = db()
        con.execute(f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})",
                    [request.form[c] for c in cols])
        con.commit(); con.close()
    return redirect("/")

@app.route("/edit/<table>/<int:id>", methods=["GET", "POST"])
def edit(table, id):
    if table not in FIELDS:
        return redirect("/")
    con = db()
    if request.method == "POST":
        sets = ", ".join(f"{c}=?" for c in FIELDS[table])
        con.execute(f"UPDATE {table} SET {sets} WHERE id=?", [request.form[c] for c in FIELDS[table]] + [id])
        con.commit(); con.close()
        return redirect("/")
    row = con.execute(f"SELECT * FROM {table} WHERE id=?", [id]).fetchone()
    con.close()
    return render_template("edit.html", table=table, row=row, fields=FIELDS[table])

@app.route("/delete/<table>/<int:id>", methods=["POST"])
def delete(table, id):
    if table in FIELDS:
        con = db()
        con.execute(f"DELETE FROM {table} WHERE id=?", [id])
        con.commit(); con.close()
    return redirect("/")

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
