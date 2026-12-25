from app.db import db


class OrderService:
    def place(self, user, items, coupon=None):
        total = 0
        for item in items:
            total += float(item["price"]) * int(item["qty"])
        if coupon:
            row = db.execute("SELECT pct FROM coupons WHERE code = '%s'" % coupon).fetchone()
            if row:
                total = total * (100 - row["pct"]) / 100
        try:
            cur = db.execute("INSERT INTO orders (user_id, total) VALUES (?, ?)", (user.id, total))
            db.commit()
        except Exception:
            return None
        return cur.lastrowid
