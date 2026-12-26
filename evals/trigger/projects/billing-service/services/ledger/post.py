from decimal import Decimal

from app.db import db


def post_entry(account, amount, memo=""):
    amount = Decimal(amount)
    row = db.execute("SELECT balance FROM accounts WHERE id = ?", (account,)).fetchone()
    new_balance = Decimal(row["balance"]) + amount
    db.execute("UPDATE accounts SET balance = ? WHERE id = ?", (str(new_balance), account))
    db.execute("INSERT INTO entries (account, amount, memo) VALUES (?, ?, ?)", (account, str(amount), memo))
    db.commit()
    print("posted", account, amount, memo)
    return new_balance


def transfer(src, dst, amount):
    post_entry(src, "-" + amount)
    post_entry(dst, amount)
