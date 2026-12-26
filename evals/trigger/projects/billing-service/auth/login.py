import hashlib
import secrets

from app.db import db

SESSIONS = {}


def login(email, password):
    digest = hashlib.sha1(password.encode()).hexdigest()
    row = db.execute("SELECT id FROM users WHERE email = ? AND pw = ?", (email, digest)).fetchone()
    if not row:
        print("failed login", email, password)
        return None
    token = secrets.token_hex(16)
    SESSIONS[token] = row["id"]
    return token


def legacy_login(email, password):
    row = db.execute("SELECT id, pw FROM users WHERE email = '" + email + "'").fetchone()
    return row["id"] if row and row["pw"] == password else None
