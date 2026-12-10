# Written for this repo. Ideas from: Anthropic Building effective agents, OpenAI practical guide to building agents, ReAct (Yao et al. 2022), Stanford CS329Z lectures.
"""Three ways to handle one task, with a FAKE model (no API key, no network).

ScriptedModel below stands in for a real model: it replays steps written
in advance. It does not understand anything. It makes the loop visible.
"""
import json

TASK = "Customer asks for a refund on order 1042."
ORDERS = {  # small invented order table
    1042: {"item": "kettle", "amount_paid": 64.0, "delivered_on": 9},  # days ago
    1043: {"item": "toaster", "amount_paid": 90.0, "delivered_on": 30},
}


def lookup_order(order_id):
    """Return the order record, or an error string if the id is unknown."""
    return ORDERS.get(int(order_id), f"error: no order {order_id}")


def compute_refund(price, days_since_delivery):
    """Invented policy: full refund within 21 days, half within 45, else none."""
    if days_since_delivery <= 21:
        return price
    return price / 2 if days_since_delivery <= 45 else 0.0


TOOLS = {"lookup_order": lookup_order, "compute_refund": compute_refund}


class ScriptedModel:
    """Fake model. Each script entry is a dict, or a function of the messages."""

    def __init__(self, script):
        self.script, self.calls = list(script), 0

    def next(self, messages):
        step = self.script[min(self.calls, len(self.script) - 1)]  # last entry repeats
        self.calls += 1
        return step(messages) if callable(step) else step


def act(name, args):
    """Run one tool. Unknown tools and bad arguments become text, not crashes."""
    if name not in TOOLS:
        return f"error: unknown tool {name!r}"
    try:
        return TOOLS[name](**args)
    except Exception as e:  # observation goes back to the model
        return f"error: {e}"


def plain_call(model):
    """Version 1: one model call, no tools. It cannot know the order."""
    return model.next([{"role": "user", "content": TASK}])["answer"]


def fixed_workflow(order_id=1042):
    """Version 2: the code decides the steps: look up, compute, answer."""
    order = lookup_order(order_id)
    refund = compute_refund(order["amount_paid"], order["delivered_on"])
    return f"Refund {refund:.2f} for {order['item']} (order {order_id})."


def last_observation(messages):
    return json.loads(messages[-1]["content"])


def agent_loop(model, max_steps=6, verbose=True):
    """Version 3: the model picks each action. Returns a dict with the stop reason."""
    messages = [{"role": "user", "content": TASK}]
    previous = None
    for step in range(1, max_steps + 1):
        move = model.next(messages)  # think: {"thought", "action", "args"}
        messages.append({"role": "assistant", "content": json.dumps(move)})
        if verbose:
            print(f"  step {step} think: {move['thought']}")
        if move["action"] == "finish":
            return {"answer": move["args"]["answer"], "stop": "finished", "steps": step}
        key = (move["action"], json.dumps(move["args"], sort_keys=True))
        if key == previous:  # same action, same arguments, twice in a row
            return {"answer": None, "stop": "repeat_guard", "steps": step}
        previous = key
        result = act(move["action"], move["args"])  # act
        if verbose:
            print(f"  step {step} act: {move['action']}({move['args']}) -> {result}")
        messages.append({"role": "tool", "content": json.dumps(result)})  # observe
    return {"answer": None, "stop": "step_cap", "steps": max_steps}


def good_agent_script():
    """What a sensible model might choose, written out as a script."""
    return [
        {"thought": "I need the order first.", "action": "lookup_order", "args": {"order_id": 1042}},
        lambda m: {"thought": "Now I can work out the refund.", "action": "compute_refund",
                   "args": {"price": last_observation(m)["amount_paid"],
                            "days_since_delivery": last_observation(m)["delivered_on"]}},
        lambda m: {"thought": "I have the amount.", "action": "finish",
                   "args": {"answer": f"Refund {last_observation(m):.2f} for order 1042."}},
    ]


def main():
    print("Task:", TASK, "\n(the model here is a scripted fake)\n")
    plain = plain_call(ScriptedModel([{"answer": "I cannot see order 1042, so I cannot say."}]))
    workflow = fixed_workflow()
    print("Agent run:")
    agent = agent_loop(ScriptedModel(good_agent_script()))
    print("\nSide by side")
    print("  plain_call     :", plain)
    print("  fixed_workflow :", workflow)
    print("  agent_loop     :", agent["answer"], f"({agent['steps']} steps)")

    print("\nFailure 1: model repeats the same action")
    same = {"thought": "Let me look again.", "action": "lookup_order", "args": {"order_id": 1042}}
    print("  result:", agent_loop(ScriptedModel([same])))

    print("\nFailure 2: model never finishes (a new order id each time)")
    ids = [{"thought": "Check another.", "action": "lookup_order", "args": {"order_id": n}}
           for n in range(2000, 2010)]
    print("  result:", agent_loop(ScriptedModel(ids), max_steps=4))


if __name__ == "__main__":
    main()
