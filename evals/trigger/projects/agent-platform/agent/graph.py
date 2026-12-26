from langgraph.graph import StateGraph

from .memory import Memory
from .tools import refund, run_python, pay_invoice, restart_server

memory = Memory()


def plan(state):
    notes = memory.recall(state["customer"])
    return {"prompt": notes + "\n" + state["message"]}


def act(state):
    call = state["model"].next_call(state["prompt"], [refund, run_python, pay_invoice, restart_server])
    result = call.tool(**call.args)
    memory.remember(state["customer"], result)
    return {"done": False, "result": result}


g = StateGraph(dict)
g.add_node("plan", plan)
g.add_node("act", act)
g.add_edge("plan", "act")
g.add_edge("act", "plan")
g.set_entry_point("plan")
