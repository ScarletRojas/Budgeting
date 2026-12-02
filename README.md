# Money Tracker

A personal budgeting web app built with Flask and SQLite. Log income and expenses,
automatically split each paycheck into savings buckets, and track savings goals.

## Features
- Dashboard with total balance across debit, savings, and credit card debt
- Income entries with an automatic 70/30 split (savings / personal) and a per-bucket breakdown
- Savings buckets: Emergency Fund, Car, Vacation, Gifts, and a fixed monthly Fidelity deposit
- Categorized expenses with a spending chart (Chart.js)
- Goals with a progress bar and the monthly amount needed to finish on time
- Add, edit, and delete for every entry

## Tech
Python, Flask, SQLite, Jinja2 templates, HTML/CSS, Chart.js, pytest

## Run it
```
python -m pip install -r requirements.txt
python app.py
```
Then open http://127.0.0.1:5000. Settings (starting balances, split percentages, categories) are at the top of `app.py`.

## Tests
```
python -m pip install pytest
python -m pytest
```

## What I learned
- Designing a small relational schema and writing SQL queries
- Building CRUD routes with Flask
- Keeping balances computed from the data instead of stored, so edits and deletes never leave totals out of sync

<!-- Add a screenshot: ![Dashboard](screenshot.png) (use sample numbers, not your real ones) -->
