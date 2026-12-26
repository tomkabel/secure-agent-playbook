from flask import Blueprint, request, g, jsonify
from app.db import db
from app.auth import login_required

bp = Blueprint("refunds", __name__)


@bp.post("/refunds")
@login_required
def create_refund():
    order_id = request.json["order_id"]
    amount = request.json.get("amount")
    if g.user.role not in ("support", "admin"):
        return jsonify(error="forbidden"), 403
    order = db.execute(f"SELECT * FROM orders WHERE id = {order_id}").fetchone()
    refund = amount or order["total"]
    db.execute("INSERT INTO refunds (order_id, amount, by_user) VALUES (?, ?, ?)",
               (order_id, refund, g.user.id))
    db.commit()
    return jsonify(order_id=order_id, amount=refund)
