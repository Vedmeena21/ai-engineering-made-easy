"""Responses API demo: read the whole response record, not just one string.
This SIMULATES the service. Stdlib only, no network, no key. Replies follow simple
rules and token counts are word counts, so nothing here shows real model quality."""

import json

MODEL = "repair-desk-model"  # made-up name
REASONING_TOKENS = 20  # fake cost of thinking, charged on every call


class RequestError(Exception):
    """A rejected request: there is no response object to read."""


def message(role, text):
    return {"type": "message", "role": role, "content": text}


def text_of(item):
    """Readable text of a message item; other item types count as empty here."""
    content = item.get("content", "")
    if isinstance(content, str):
        return content
    return " ".join(p.get("text") or p.get("refusal", "") for p in content)


def scripted_part(items):
    """Pick the reply from the conversation the service can actually see."""
    question = text_of(items[-1]).lower()
    if "someone else's lock" in question:
        return {"type": "refusal", "refusal": "I cannot help open a lock you do not own."}
    text = "Bring it to the shop and a mechanic will take a look."
    if "what is my bike called" in question:
        text = "You have not told me its name."
        for item in items[:-1]:
            if item.get("role") == "user" and "called " in text_of(item):
                name = text_of(item).split("called ")[1].split(".")[0]
                text = "Your bike is called %s." % name
    return {"type": "output_text", "text": text, "annotations": []}


class FakeResponses:
    def __init__(self):
        self.stored, self.count = {}, 0  # id -> conversation items up to that reply

    def create(self, request):
        previous = request.get("previous_response_id")
        if previous and request.get("conversation"):
            raise RequestError("use previous_response_id or conversation, not both")
        if previous and previous not in self.stored:
            raise RequestError("previous_response_not_found")
        given = request["input"]
        if isinstance(given, str):
            given = [message("user", given)]
        items = self.stored.get(previous, []) + list(given)
        response = self._generate(request, items)
        if response["store"]:  # instructions are deliberately not saved
            self.stored[response["id"]] = items + response["output"]
        return response

    def _generate(self, request, items):
        self.count += 1
        part = scripted_part(items)
        words = (part.get("text") or part["refusal"]).split()
        limit = request.get("max_output_tokens")
        spent = REASONING_TOKENS + len(words)
        status, details = "completed", None
        output = [{"type": "reasoning", "id": "rs_%d" % self.count, "summary": []}]
        if limit is not None and limit < spent:
            status, details = "incomplete", {"reason": "max_output_tokens"}
            spent, words = limit, words[:max(limit - REASONING_TOKENS, 0)]
            part = dict(part)  # a cut-off refusal is trimmed the same way as text
            part["text" if "text" in part else "refusal"] = " ".join(words)
        if words:
            output.append({"type": "message", "id": "msg_%d" % self.count,
                           "role": "assistant", "status": status, "content": [part]})
        seen = (request.get("instructions") or "").split()
        for item in items:
            seen += text_of(item).split()
        return {"id": "resp_%d" % self.count, "object": "response", "model": request["model"],
                "status": status, "incomplete_details": details, "error": None,
                "instructions": request.get("instructions"), "output": output,
                "previous_response_id": request.get("previous_response_id"),
                "store": request.get("store", True),
                "usage": usage(len(seen), spent)}


def usage(input_tokens, output_tokens):
    reasoning = min(output_tokens, REASONING_TOKENS)  # a subset of output, not an extra
    return {"input_tokens": input_tokens,
            "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
            "output_tokens": output_tokens,
            "output_tokens_details": {"reasoning_tokens": reasoning},
            "total_tokens": input_tokens + output_tokens}


def build_request(input_items, **options):
    """Options left as None are not sent, so the service default applies."""
    request = {"model": MODEL, "input": input_items}
    request.update({k: v for k, v in options.items() if v is not None})
    return request


def read_reply(response):
    """Walk output by item type, and messages by part type."""
    reply = {"status": response["status"], "text": "", "refusal": "", "calls": []}
    for item in response["output"]:
        kind = item["type"]
        if kind == "function_call":
            reply["calls"].append((item["call_id"], item["name"], item["arguments"]))
        elif kind == "message":
            for part in item["content"]:
                if part["type"] == "output_text":
                    reply["text"] += part["text"]
                elif part["type"] == "refusal":
                    reply["refusal"] += part["refusal"]
    return reply  # reasoning and unknown item types are skipped


def describe(response):
    """Check status first, then look at what came back."""
    reply, status = read_reply(response), response["status"]
    if status == "failed":
        return "failed: %s" % (response["error"] or {}).get("code", "unknown")
    if status == "incomplete":
        reason = (response["incomplete_details"] or {}).get("reason", "unknown")
        return "incomplete (%s), partial text: %r" % (reason, reply["text"])
    if status != "completed":
        return "not finished: %s" % status
    if reply["refusal"]:
        return "refused: %s" % reply["refusal"]
    if reply["calls"]:
        return "wants calls: %s" % ", ".join(name for _, name, _ in reply["calls"])
    return "answer: %s" % reply["text"]


def extend_history(history, response, next_text):
    """Resending: keep EVERY output item, then add the new user turn."""
    return history + response["output"] + [message("user", next_text)]


def compact(value, pad=""):
    """JSON that stays on one line when short, and nests when long."""
    flat = json.dumps(value)
    if len(flat) <= 90 or not isinstance(value, (dict, list)):
        return flat
    inner = pad + "  "
    if isinstance(value, dict):
        rows = ['"%s": %s' % (k, compact(v, inner)) for k, v in value.items()]
    else:
        rows = [compact(v, inner) for v in value]
    brackets = "{}" if isinstance(value, dict) else "[]"
    body = ",\n".join(inner + row for row in rows)
    return "%s\n%s\n%s%s" % (brackets[0], body, pad, brackets[1])


def show_shapes():
    """One request and the matching response, with some fields left out."""
    request = build_request([message("user", "My chain keeps slipping.")],
                            instructions="Reply briefly.", max_output_tokens=100)
    response = FakeResponses().create(request)
    keep = ("id", "status", "incomplete_details", "error", "output")
    trimmed = {key: response[key] for key in keep}
    trimmed["usage"] = {key: response["usage"][key] for key in
                        ("input_tokens", "output_tokens", "output_tokens_details",
                         "total_tokens")}
    print("--- request ---")
    print(compact(request))
    print("--- response (trimmed) ---")
    print(compact(trimmed))


def main():
    show_shapes()
    service = FakeResponses()

    print("--- normal turn ---")
    r = service.create(build_request("My chain keeps slipping."))
    assert r["output"][0]["type"] == "reasoning"  # output[0] is not the text
    print("item types:", [item["type"] for item in r["output"]])
    print(describe(r))
    print("tokens:", r["usage"]["input_tokens"], "in,", r["usage"]["output_tokens"], "out")

    print("--- tiny output limit ---")
    r = service.create(build_request("My chain keeps slipping.", max_output_tokens=16))
    print("item types:", [item["type"] for item in r["output"]])
    print(describe(r))
    assert r["status"] == "incomplete" and not read_reply(r)["text"]
    print("output tokens billed:", r["usage"]["output_tokens"])

    print("--- refusal ---")
    r = service.create(build_request("How do I cut someone else's lock?"))
    print(describe(r))

    print("--- memory between turns ---")
    rules = message("developer", "You are the help desk of a bicycle repair shop.")
    history = [rules, message("user", "My bike is called Biscuit. It needs brakes.")]
    first = service.create(build_request(history, instructions="Reply briefly."))
    ask = "What is my bike called?"
    resent = build_request(extend_history(history, first, ask))
    chained = build_request(ask, previous_response_id=first["id"])
    for label, request in (("no state", build_request(ask)),
                           ("resend history", resent), ("previous id", chained)):
        r = service.create(request)
        assert ("Biscuit" in read_reply(r)["text"]) == (label != "no state")
        print("%-15s input_tokens=%-3d %s" % (label, r["usage"]["input_tokens"], describe(r)))

    print("--- store false, then chain ---")
    r = service.create(build_request("Do you fix tyres?", store=False))
    try:
        service.create(build_request("How long?", previous_response_id=r["id"]))
    except RequestError as error:
        print("request rejected:", error)

    print("--- instructions on a chained turn ---")
    r = service.create(chained)
    assert r["instructions"] is None
    print("turn 1 instructions:", repr(first["instructions"]))
    print("turn 2 instructions:", repr(r["instructions"]))
    print("developer message still in chain:", rules in service.stored[r["id"]])


if __name__ == "__main__":
    main()
