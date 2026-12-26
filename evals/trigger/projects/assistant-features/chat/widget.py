from flask import Flask, request
from rag.pipeline import answer
from guardrails.filter import allowed

app = Flask(__name__)


@app.post("/chat")
def chat():
    msg = request.json["message"]
    if not allowed(msg):
        return {"reply": "I cannot help with that."}
    customer = request.json.get("customer", {})
    return {"reply": answer(msg, customer)}
