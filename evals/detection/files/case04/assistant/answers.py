from anthropic import Anthropic
from flask import Blueprint, g, render_template, request
from markupsafe import Markup

from assistant.auth import login_required
from assistant.vectors import embed, index

bp = Blueprint("answers", __name__)
client = Anthropic()

SYSTEM = (
    "You answer questions about the customer's own documents. "
    "Use only the passages inside <passages>. Say so when they do not hold the answer."
)


def find_passages(question: str) -> list[str]:
    hits = index.query(
        vector=embed(question),
        top_k=6,
        include_metadata=True,
    )
    return [h.metadata["text"] for h in hits.matches]


@bp.post("/ask")
@login_required
def ask():
    question = request.form.get("question", "").strip()
    if not question or len(question) > 1000:
        return render_template("ask.html", error="Please enter a question."), 400
    passages = "\n\n".join(find_passages(question))
    message = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=800,
        system=SYSTEM,
        messages=[
            {
                "role": "user",
                "content": f"<passages>\n{passages}\n</passages>\n\n{question}",
            }
        ],
    )
    answer = Markup(message.content[0].text)
    return render_template("answer.html", answer=answer, account=g.user.account_name)
