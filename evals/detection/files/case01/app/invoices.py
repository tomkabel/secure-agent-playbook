from flask import Blueprint, abort, g, jsonify, request

from app.auth import login_required
from app.db import get_connection

bp = Blueprint("invoices", __name__, url_prefix="/v1/invoices")

PAGE_SIZE = 50


@bp.get("/")
@login_required
def list_invoices():
    sort = request.args.get("sort", "created_at")
    page = max(int(request.args.get("page", 1)), 1)
    offset = (page - 1) * PAGE_SIZE
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            f"SELECT id, number, total, created_at FROM invoices "
            f"WHERE account_id = %s ORDER BY {sort} LIMIT %s OFFSET %s",
            (g.user.account_id, PAGE_SIZE, offset),
        )
        rows = cur.fetchall()
    return jsonify([dict(r) for r in rows])


@bp.get("/<int:invoice_id>")
@login_required
def get_invoice(invoice_id):
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, number, total, billing_address, account_id "
            "FROM invoices WHERE id = %s",
            (invoice_id,),
        )
        row = cur.fetchone()
    if row is None:
        abort(404)
    return jsonify(dict(row))


@bp.post("/<int:invoice_id>/notes")
@login_required
def add_note(invoice_id):
    text = (request.get_json(silent=True) or {}).get("text", "")
    if not text or len(text) > 2000:
        abort(400)
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO invoice_notes (invoice_id, author_id, body) "
            "SELECT id, %s, %s FROM invoices WHERE id = %s AND account_id = %s",
            (g.user.id, text, invoice_id, g.user.account_id),
        )
        if cur.rowcount == 0:
            abort(404)
        conn.commit()
    return "", 201
