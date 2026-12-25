"""Messages API demo: build, validate, read, append, branch on stop_reason.
Stdlib only. No network, no key. FakeService is a scripted SIMULATION, not the real API."""
import copy
import json

MODEL = "placeholder-model"  # not a real model id
MODEL_MAX_TOKENS = 1000  # made-up output maximum for the placeholder model


def build_request(history, system, max_tokens, container=None):
    # system is a top-level field, not an entry in messages
    request = {"model": MODEL, "max_tokens": max_tokens, "system": system,
               "messages": copy.deepcopy(history)}
    if container:  # same server-side workspace as the earlier reply
        request["container"] = container
    return request


def turn_start(messages):
    """Index of the latest question: a user message that is not tool results."""
    for i in range(len(messages) - 1, -1, -1):
        content = messages[i]["content"]
        if messages[i]["role"] == "user" and not (
                isinstance(content, list) and content[0]["type"] == "tool_result"):
            return i
    return 0


def validate(request, issued=()):
    """Return why the request would be refused, or None. Covers a few mistakes only."""
    for field in ("model", "max_tokens", "messages"):
        if not request.get(field):
            return "missing required field: " + field
    messages = request["messages"]
    last = messages[-1]
    # an issued turn may come last (pause_turn); a hand-written one is a prefill
    if last["role"] == "assistant" and last["content"] not in issued:
        return "prefill: the last message is a half-written assistant turn"
    # inside a tool loop the current turn must go back as issued; thinking in
    # finished turns may be left out
    start = turn_start(messages)
    if last["role"] == "user" and start < len(messages) - 1:
        for message in messages[start:]:
            if message["role"] == "assistant" and message["content"] not in issued:
                return "assistant turn in the active tool loop was changed"
    return None


class FakeService:
    """SIMULATED service: replays scripted replies in order."""

    def __init__(self, script):
        self.script, self.issued, self.requests = list(script), [], []

    def send(self, request):
        self.requests.append(copy.deepcopy(request))
        problem = validate(request, self.issued)
        if problem:
            return 400, {"error": {"type": "invalid_request_error", "message": problem}}
        reply = self.script.pop(0)
        self.issued.append(copy.deepcopy(reply["content"]))
        return 200, copy.deepcopy(reply)


def blocks(reply, kind):
    return [b for b in reply["content"] if b["type"] == kind]


def visible_text(reply):
    # pick by type: the first block may be thinking, and content may be empty
    return "".join(b["text"] for b in blocks(reply, "text"))


ACTIONS = {
    "end_turn": "done", "stop_sequence": "done", "tool_use": "run_tools",
    "pause_turn": "resend", "max_tokens": "retry_bigger", "refusal": "stop_and_tell",
    "model_context_window_exceeded": "shorten", "schema_enforcement_failed": "discard",
}


def next_step(reply):
    """Return (action, visible_text). Unknown stop reasons are not safe to use."""
    action = ACTIONS.get(reply.get("stop_reason"), "discard")
    if reply.get("stop_reason") == "end_turn" and not reply["content"]:
        action = "ask_to_continue"
    return action, visible_text(reply)


def append_assistant(history, reply):
    # the whole content, unchanged: thinking blocks included
    history.append({"role": "assistant", "content": reply["content"]})


def run_tool(tools, call):
    result = {"type": "tool_result", "tool_use_id": call["id"]}
    try:
        result["content"] = str(tools[call["name"]](**call["input"]))
    except Exception as error:  # report it to the model, do not crash
        result.update(content="tool failed: %r" % error, is_error=True)
    return result


def converse(service, history, system, tools, max_tokens=200, max_calls=5):
    """Call until something other than a tool run, pause or cut-off happens."""
    container, so_far = None, ""
    for _ in range(max_calls):  # cap, so a repeating pause cannot loop forever
        status, reply = service.send(
            build_request(history, system, max_tokens, container))
        if status != 200:  # an error is not a reply
            return "error", reply["error"]["message"]
        action, text = next_step(reply)
        print("  stop_reason=%s -> %s  usage=%s"
              % (reply["stop_reason"], action, reply.get("usage")))
        container = (reply.get("container") or {}).get("id", container)
        if action == "retry_bigger":  # cut-off reply is dropped, tools never run
            if max_tokens >= MODEL_MAX_TOKENS:
                return "incomplete", so_far + text
            max_tokens = min(max_tokens * 2, MODEL_MAX_TOKENS)
            continue
        so_far += text  # keeps text written before a pause or a tool call
        if action in ("done", "run_tools", "resend"):
            append_assistant(history, reply)
        if action == "run_tools":
            history.append({"role": "user", "content": [
                run_tool(tools, call) for call in blocks(reply, "tool_use")]})
        elif action != "resend":
            if action in ("stop_and_tell", "discard"):
                del history[turn_start(history):]  # drop the whole exchange
            return action, so_far
    return "gave_up", so_far


def reply_of(stop_reason, *content):
    return {"role": "assistant", "content": list(content), "stop_reason": stop_reason,
            "usage": {"input_tokens": 50, "output_tokens": 20}}  # made-up counts


THINK = {"type": "thinking", "thinking": "", "signature": "opaque-made-up"}
SCRIPT = [
    reply_of("tool_use", THINK,
             {"type": "tool_use", "id": "t1", "name": "next_bus", "input": {"stop": "Library"}}),
    reply_of("end_turn", THINK, {"type": "text", "text": "The next bus leaves at 14:10."}),
    reply_of("max_tokens", THINK),
    reply_of("end_turn", {"type": "text", "text": "The one after that is at 14:40."}),
    reply_of("some_new_reason", {"type": "text", "text": "Maybe 15:10"}),
]
TOOLS = {"next_bus": lambda stop: "14:10 from " + stop}


def main():
    service, history = FakeService(SCRIPT), []
    system = "Answer bus timetable questions briefly."
    print("SIMULATED service, scripted replies")
    for question in ("When is the next bus from Library?", "And the one after?",
                     "And the third?"):
        history.append({"role": "user", "content": question})
        print("user:", question)
        print("  result:", converse(service, history, system, TOOLS))
        print("  messages sent in last request:", len(service.requests[-1]["messages"]))
    # drop the thinking block from the first tool turn, mid-loop and afterwards
    for label, end in (("inside the tool loop", 3), ("finished turn", 5)):
        edited = copy.deepcopy(history[:end])
        edited[1]["content"] = edited[1]["content"][1:]
        problem = validate(build_request(edited, system, 200), service.issued)
        print("thinking dropped, %s:" % label,
              json.dumps(problem) if problem else "accepted")


if __name__ == "__main__":
    main()
