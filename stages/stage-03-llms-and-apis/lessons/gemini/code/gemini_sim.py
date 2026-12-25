"""SIMULATION of the Gemini generateContent service, using REST JSON field names.

Nothing here calls Google. No network, no key. ScriptedGemini returns made-up
replies so the client-side checks can run offline. All data is invented.
"""
import json

MODEL = "gemini-example-flash"  # placeholder name; keep the real one in config
WITHHELD = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII",
            "IMAGE_SAFETY", "IMAGE_PROHIBITED_CONTENT", "IMAGE_RECITATION", "IMAGE_OTHER"}


class ApiError(Exception):
    """HTTP error: the request was not served, so there is no reply to read."""

    def __init__(self, code, status, message):
        super().__init__(f"{code} {status}: {message}")
        self.code = code


def build_request(contents):
    return {
        "systemInstruction": {"parts": [{"text": "Book repairs for a bicycle shop."}]},
        "contents": contents,
        "tools": [{"functionDeclarations": [{"name": "check_slot", "parameters": {
            "type": "object", "properties": {"day": {"type": "string"}}}}]}],
        "generationConfig": {"maxOutputTokens": 800,
                             "thinkingConfig": {"thinkingLevel": "low"}},
    }


class ScriptedGemini:
    """Fake service: hands out scripted (HTTP status, body) pairs in order."""

    def __init__(self, script):
        self.script = list(script)
        self.requests = []

    def generate_content(self, model, request):
        self.requests.append(json.loads(json.dumps(request)))  # as sent on the wire
        status, body = self.script.pop(0)
        if status != 200:
            error = body["error"]
            raise ApiError(status, error["status"], error["message"])
        return body


def read_reply(body):
    """Return (outcome, detail). Decide what happened before using any text."""
    block = body.get("promptFeedback", {}).get("blockReason")
    if block or not body.get("candidates"):
        return "prompt_refused", block
    reason = body["candidates"][0].get("finishReason")
    if reason == "MAX_TOKENS":
        return "cut_off", reason
    if reason in WITHHELD:
        return "withheld", reason
    if reason != "STOP":
        return "unknown", reason  # fail closed: new values can appear
    # A candidate may have no content or no parts, so never index blindly.
    parts = body["candidates"][0].get("content", {}).get("parts", [])
    calls = [p["functionCall"] for p in parts if "functionCall" in p]
    if calls:
        return "run_tool", calls
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return ("answer", text) if text else ("unknown", "STOP with no text")


def billed_output(body):
    """Thinking is billed as output too. Missing counts mean zero."""
    usage = body.get("usageMetadata", {})
    return usage.get("thoughtsTokenCount", 0) + usage.get("candidatesTokenCount", 0)


def run_tool(call):
    """Check the name and arguments before running anything."""
    day = call.get("args", {}).get("day")
    if call["name"] != "check_slot" or not isinstance(day, str):
        return {"error": "expected check_slot with a string 'day'"}
    return {"day": day, "free": "10:00"}  # stands in for the real function


def add_tool_results(contents, body, calls):
    """Echo the model turn untouched (thoughtSignature included), then answer."""
    results = [{"functionResponse": {"id": c["id"], "name": c["name"],
                                     "response": run_tool(c)}}
               for c in calls]
    return contents + [body["candidates"][0]["content"], {"role": "user", "parts": results}]


def ask(service, question):
    """One question, with at most one round of tool calls."""
    contents = [{"role": "user", "parts": [{"text": question}]}]
    try:
        body = service.generate_content(MODEL, build_request(contents))
        outcome, detail = read_reply(body)
        billed = billed_output(body)
        if outcome == "run_tool":
            contents = add_tool_results(contents, body, detail)
            body = service.generate_content(MODEL, build_request(contents))
            outcome, detail = read_reply(body)
            billed += billed_output(body)
    except ApiError as error:
        action = "retry_later" if error.code in (429, 500, 503, 504) else "fix_request"
        return action, str(error), 0
    return outcome, detail, billed


def reply(finish, parts=None, thoughts=0, answer=0):
    candidate = {"finishReason": finish}
    if parts is not None:
        candidate["content"] = {"role": "model", "parts": parts}
    return 200, {"candidates": [candidate], "usageMetadata": {
        "thoughtsTokenCount": thoughts, "candidatesTokenCount": answer}}


CALL = {"functionCall": {"id": "call-1", "name": "check_slot", "args": {"day": "Tuesday"}},
        "thoughtSignature": "made-up-opaque-signature"}

SCENARIOS = {
    "plain answer": [reply("STOP", [{"text": "Yes, brakes are serviced."}], 40, 7)],
    "thinking used the budget": [reply("MAX_TOKENS", [{"text": ""}], 800, 0)],
    "cut sentence": [reply("MAX_TOKENS", [{"text": "The service includes"}], 790, 4)],
    "safety stop": [reply("SAFETY", None, 30, 0)],
    "unfamiliar reason": [reply("SOMETHING_NEW", [{"text": "partial"}], 10, 2)],
    "prompt blocked": [(200, {"promptFeedback": {"blockReason": "SAFETY"}})],
    "rate limited": [(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                                      "message": "slow down"}})],
    "tool call": [reply("STOP", [CALL], 60, 12),
                  reply("STOP", [{"text": "Tuesday 10:00 is free."}], 20, 9)],
}

if __name__ == "__main__":
    print("SIMULATED service, invented data")
    for name, script in SCENARIOS.items():
        outcome, detail, billed = ask(ScriptedGemini(script), "Can my bike come in?")
        print(f"{name}: {outcome} | {detail!r} | billed output tokens: {billed}")
