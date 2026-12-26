import base64
import pickle
import subprocess

from app.db import db


def handle(job):
    payload = pickle.loads(base64.b64decode(job["payload"]))
    if job["type"] == "invoice_pdf":
        subprocess.run("wkhtmltopdf %s /srv/out/%s.pdf" % (payload["url"], payload["id"]), shell=True)
    elif job["type"] == "mark_paid":
        db.execute("UPDATE orders SET paid = 1 WHERE id = ?", (payload["id"],))
        db.commit()
