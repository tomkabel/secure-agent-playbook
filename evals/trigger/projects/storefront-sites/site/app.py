import sqlite3
from flask import Flask, request, session, redirect, render_template_string

app = Flask(__name__)
app.secret_key = "change-me"
db = sqlite3.connect("site.db", check_same_thread=False)


@app.route("/search")
def search():
    q = request.args.get("q", "")
    rows = db.execute("SELECT title FROM items WHERE title LIKE '%" + q + "%'").fetchall()
    return render_template_string("<h1>Results for " + q + "</h1>" + str(rows))


@app.post("/comments")
def add_comment():
    db.execute("INSERT INTO comments (body) VALUES (?)", (request.form["body"],))
    db.commit()
    return redirect(request.args.get("next", "/comments"))


@app.get("/comments")
def comments():
    rows = db.execute("SELECT body FROM comments").fetchall()
    return "".join("<p>%s</p>" % r[0] for r in rows)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")
