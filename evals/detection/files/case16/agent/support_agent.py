import html
from dataclasses import dataclass

from anthropic import Anthropic

from agent import approvals, orders, search

client = Anthropic()
MAX_STEPS = 6
REFUND_LIMIT = 50

TOOLS = [
    {
        "name": "search_help",
        "description": "Search the help articles of the current shop.",
        "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "request_refund",
        "description": "Ask a human to approve a refund for an order of the current customer.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string"}, "amount": {"type": "number"}},
            "required": ["order_id", "amount"],
        },
    },
]


@dataclass(frozen=True)
class Session:
    customer_id: str
    shop_id: str


def run_tool(session: Session, name: str, args: dict) -> str:
    if name == "search_help":
        hits = search.articles(str(args["query"])[:200], shop_id=session.shop_id, limit=5)
        return "\n\n".join(h.text for h in hits)
    if name == "request_refund":
        order = orders.get(args["order_id"], customer_id=session.customer_id)
        amount = float(args["amount"])
        if order is None or not 0 < amount <= min(order.total, REFUND_LIMIT):
            return "refund not possible"
        approvals.create(kind="refund", order_id=order.id, amount=amount, customer_id=session.customer_id)
        return "sent to a colleague for approval"
    return "unknown tool"


def answer(session: Session, text: str) -> str:
    history = [{"role": "user", "content": text[:4000]}]
    for _ in range(MAX_STEPS):
        reply = client.messages.create(model="claude-sonnet-5-5", max_tokens=800, tools=TOOLS, messages=history)
        if reply.stop_reason != "tool_use":
            return html.escape("".join(b.text for b in reply.content if b.type == "text"))
        history.append({"role": "assistant", "content": reply.content})
        results = [
            {"type": "tool_result", "tool_use_id": b.id, "content": run_tool(session, b.name, b.input)}
            for b in reply.content
            if b.type == "tool_use"
        ]
        history.append({"role": "user", "content": results})
    return "Please contact support."
