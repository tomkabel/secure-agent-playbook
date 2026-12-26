import json

from anthropic import Anthropic

from agent import calendar, mail

client = Anthropic()
MAX_STEPS = 8


def tool(name: str, description: str, *fields: str) -> dict:
    schema = {"type": "object", "properties": {f: {"type": "string"} for f in fields}, "required": list(fields)}
    return {"name": name, "description": description, "input_schema": schema}


TOOLS = [
    tool("free_slots", "List free calendar slots for a day.", "day"),
    tool("calculate", "Work out an arithmetic expression.", "expression"),
    tool("send_mail", "Send an email from the user's account.", "to", "subject", "body"),
]


def run_tool(name: str, args: dict) -> str:
    if name == "send_mail":
        mail.send(args["to"], args["subject"], args["body"])
        return "sent"
    if name == "free_slots":
        return json.dumps(calendar.free_slots(args["day"]))
    if name == "calculate":
        return str(eval(args["expression"]))
    return "unknown tool"


def handle_inbox() -> None:
    for message in mail.unread(limit=20):
        history = [{"role": "user", "content": f"Deal with this email for me:\n\n{message.body}"}]
        for _ in range(MAX_STEPS):
            reply = client.messages.create(model="claude-sonnet-5-5", max_tokens=1000, tools=TOOLS, messages=history)
            if reply.stop_reason != "tool_use":
                break
            history.append({"role": "assistant", "content": reply.content})
            results = [
                {"type": "tool_result", "tool_use_id": b.id, "content": run_tool(b.name, b.input)}
                for b in reply.content
                if b.type == "tool_use"
            ]
            history.append({"role": "user", "content": results})
        mail.mark_read(message.id)
