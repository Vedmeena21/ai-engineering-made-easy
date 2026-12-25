"""
Prompt caching demo.

This file SIMULATES a provider service. No model runs, no network call is
made and no API key is needed. It models only the accounting: which tokens
are read from a cache, written to it, or processed as ordinary input.

All costs are INVENTED UNITS, not any provider's prices. The block size,
minimum, lifetimes and warm-up time are invented too, and kept tiny.
"""

import hashlib
import json
from dataclasses import dataclass

BLOCK = 4          # tokens per block
MIN_PREFIX = 8     # shorter openings are not cached
TTL = 100          # short lifetime, in fake seconds
LONG_TTL = 1000    # long lifetime, in fake seconds
WARMUP = 3         # fake seconds before a new entry can be read

# invented cost units per token
PLAIN = 100
WRITE = 130
LONG_WRITE = 200
READ = 20

LOOKBACK = 3       # block boundaries searched in the look-back scenario


class Clock:
    """A fake clock. Time moves only when advance() is called."""

    def __init__(self):
        self.now = 0

    def advance(self, seconds):
        self.now += seconds


@dataclass
class Usage:
    read: int
    written: int
    plain: int
    units: int


@dataclass
class Entry:
    ready_at: int
    expires_at: int


def tokenize(text):
    """Toy tokenizer: one token per whitespace-separated word."""
    return text.split()


def render(tools, system, history, question, *, canonical=True):
    """Flatten a request into one token list, always in the same part order.
    canonical=True sorts JSON keys; False keeps the insertion order."""
    parts = [json.dumps(tool, sort_keys=canonical) for tool in tools]
    parts += [system, *history, question]
    return [token for part in parts for token in tokenize(part)]


def block_keys(tenant, tokens):
    """One key per FULL block. Each key hashes the previous key plus the
    block's own tokens, so a key stands for the whole opening up to there.
    The tenant goes into the first block, so it affects every key."""
    keys = []
    parent = ""
    full_length = len(tokens) // BLOCK * BLOCK
    for start in range(0, full_length, BLOCK):
        owner = tenant if start == 0 else None
        data = parent + repr((owner, tokens[start:start + BLOCK]))
        parent = hashlib.sha256(data.encode()).hexdigest()
        keys.append(parent)
    return keys


def cost_units(read, written, plain, ttl):
    write_rate = WRITE if ttl <= TTL else LONG_WRITE
    return read * READ + written * write_rate + plain * PLAIN


class Cache:
    """The simulated service side.

    By default every full block up to the breakpoint is saved. With
    store_only_at_breakpoint=True only the last of those keys is saved,
    in the style of services where the caller marks the save point.

    lookback limits how many block boundaries are searched, counting back
    from the breakpoint or end; None (the default) searches them all."""

    def __init__(self, clock, store_only_at_breakpoint=False, lookback=None):
        self.clock = clock
        self.store_only_at_breakpoint = store_only_at_breakpoint
        self.lookback = lookback
        self.store = {}

    def is_live(self, key):
        entry = self.store.get(key)
        return entry is not None and entry.ready_at <= self.clock.now < entry.expires_at

    def longest_match(self, keys):
        """Number of blocks in the longest saved opening that is usable now
        and within the look-back limit."""
        lowest = 0
        if self.lookback is not None:
            lowest = max(len(keys) - self.lookback, 0)
        for count in range(len(keys), lowest, -1):
            if self.is_live(keys[count - 1]):
                return count
        return 0

    def refresh(self, keys, ttl):
        """Reading an entry renews its lifetime."""
        for key in keys:
            if self.is_live(key):
                entry = self.store[key]
                entry.expires_at = max(entry.expires_at, self.clock.now + ttl)

    def save(self, keys, ttl):
        """New entries become readable only after WARMUP seconds."""
        now = self.clock.now
        for key in keys:
            entry = self.store.get(key)
            if entry is None or now >= entry.expires_at:
                self.store[key] = Entry(now + WARMUP, now + ttl)
            else:
                # already pending or live: never push ready_at later
                entry.expires_at = max(entry.expires_at, now + ttl)

    def send(self, tenant, tokens, breakpoint=None, ttl=TTL):
        """Account for one request. breakpoint is the token position up to
        which the request may be cached; None means the end."""
        end = len(tokens) if breakpoint is None else breakpoint
        keys = block_keys(tenant, tokens[:end])
        cacheable = len(keys) * BLOCK
        if cacheable < MIN_PREFIX:
            return Usage(0, 0, len(tokens), cost_units(0, 0, len(tokens), ttl))

        matched = self.longest_match(keys)
        if matched * BLOCK < MIN_PREFIX:
            matched = 0
        self.refresh(keys[:matched], ttl)

        new_keys = keys[matched:]
        if self.store_only_at_breakpoint:
            new_keys = new_keys[-1:]
        self.save(new_keys, ttl)

        read = matched * BLOCK
        written = cacheable - read
        plain = len(tokens) - cacheable
        return Usage(read, written, plain, cost_units(read, written, plain, ttl))


def first_divergence(old, new):
    """Position of the first differing token, or None if new only repeats or
    extends old (nothing already sent has changed)."""
    for position, (a, b) in enumerate(zip(old, new)):
        if a != b:
            return position
    if len(new) < len(old):
        return len(new)
    return None


def diagnose(old, new):
    """Say where two serialised requests part, in one line."""
    position = first_divergence(old, new)
    if position is None:
        return f"no change to the first {len(old)} tokens; {len(new) - len(old)} added"
    before = old[position] if position < len(old) else "<end>"
    after = new[position] if position < len(new) else "<end>"
    return (f"token {position} (block {position // BLOCK}): {before!r} -> {after!r}; "
            f"at most {position // BLOCK * BLOCK} tokens reusable")


def break_even(write_rate):
    """Smallest number of uses at which caching beats not caching, per cached
    token: one write plus (n - 1) reads against n ordinary inputs."""
    if READ >= PLAIN:
        raise ValueError("reads must be cheaper than ordinary input")
    uses = 1
    while write_rate + (uses - 1) * READ >= uses * PLAIN:
        uses += 1
    return uses


# ---- example requests -----------------------------------------------------

TOOLS = [
    {"name": "search", "description": "find a document by keyword"},
    {"name": "save", "description": "store a note for later"},
]
SYSTEM = "You are a help desk assistant. Answer briefly and cite the note used."
HISTORY = [
    "user: my printer shows error code twelve",
    "assistant: open the back tray and remove any stuck paper",
    "user: done but the light still blinks",
    "assistant: hold the power button for ten seconds",
]
QUESTION = "user: what should I try next"

# exactly 16 tokens (4 full blocks)
SHARED = tokenize("Refund policy: items may be returned within thirty days "
                  "if unused and sent with the receipt.")
# 14 tokens, so adding "Time: <n>" puts the time inside the fourth block
STABLE = tokenize("Weather desk rules: report wind, rain and heat for the "
                  "coast in plain words.")


def baseline_request(**changes):
    parts = {"tools": TOOLS, "system": SYSTEM, "history": HISTORY,
             "question": QUESTION}
    canonical = changes.pop("canonical", True)
    parts.update(changes)
    return render(**parts, canonical=canonical)


def replace_turn(index, old, new):
    history = list(HISTORY)
    history[index] = history[index].replace(old, new)
    return history


def send_after_warmup(first, second):
    """Send first on an empty cache, wait, then send second."""
    clock = Clock()
    cache = Cache(clock)
    cache.send("acme", first)
    clock.advance(WARMUP)
    return cache.send("acme", second)


# ---- scenarios ------------------------------------------------------------

def scenario_cold_then_warm():
    clock = Clock()
    cache = Cache(clock)
    cold = cache.send("acme", baseline_request())
    clock.advance(WARMUP)
    warm = cache.send("acme", baseline_request(question="user: is there a manual"))
    return [("cold call", cold), ("same opening, new question", warm)]


def scenario_minimum():
    rows = []
    for label, size in (("7 tokens (under)", 7), ("10 tokens (over)", 10)):
        tokens = [f"w{i}" for i in range(size)]
        clock = Clock()
        cache = Cache(clock)
        rows.append((f"{label}, first", cache.send("acme", tokens)))
        clock.advance(WARMUP)
        rows.append((f"{label}, again", cache.send("acme", tokens)))
    return rows


def scenario_lifetime():
    clock = Clock()
    cache = Cache(clock)
    rows = []
    for label, wait in (("first call", 0), ("80s later", 80),
                        ("80s later again", 80), ("101s later", 101)):
        clock.advance(wait)
        rows.append((f"t={clock.now} {label}", cache.send("acme", SHARED)))
    return rows


def total_for_spaced_calls(ttl, calls=4, gap=300):
    clock = Clock()
    cache = Cache(clock)
    total = 0
    for _ in range(calls):
        total += cache.send("acme", SHARED, ttl=ttl).units
        clock.advance(gap)
    return total


def timed_calls(marker_before_time, only_marker, calls=3):
    """Calls that share STABLE and end in a line that changes each time."""
    clock = Clock()
    cache = Cache(clock, store_only_at_breakpoint=only_marker)
    results = []
    for _ in range(calls):
        tokens = STABLE + tokenize(f"Time: {clock.now}")
        marker = len(STABLE) if marker_before_time else None
        results.append(cache.send("acme", tokens, breakpoint=marker))
        clock.advance(WARMUP)
    return results


def scenario_breakpoint():
    styles = [("marker before the time", True, True),
              ("marker at the end", False, True),
              ("every block, save to end", False, False)]
    rows = []
    for label, before, only in styles:
        for number, usage in enumerate(timed_calls(before, only), start=1):
            rows.append((f"{label}, call {number}", usage))
    return rows


def invalidator_cases():
    """(label, request already cached, next request)."""
    base = baseline_request()
    reordered = [dict(reversed(list(tool.items()))) for tool in TOOLS]
    return [
        ("time at the front, t=0 then t=3",
         tokenize("Time: 0") + base, tokenize("Time: 3") + base),
        ("two tools swapped", base, baseline_request(tools=TOOLS[::-1])),
        ("JSON key order, unsorted",
         baseline_request(canonical=False),
         baseline_request(tools=reordered, canonical=False)),
        ("JSON key order, sorted", base, baseline_request(tools=reordered)),
        ("early turn edited", base,
         baseline_request(history=replace_turn(0, "twelve", "thirteen"))),
        ("late turn edited", base,
         baseline_request(history=replace_turn(3, "ten", "five"))),
        ("turn appended instead", base,
         baseline_request(history=HISTORY + [QUESTION, "assistant: restart it"],
                          question="user: that worked")),
    ]


def scenario_tenants():
    clock = Clock()
    cache = Cache(clock)
    rows = [("tenant acme, first", cache.send("acme", SHARED))]
    clock.advance(WARMUP)
    rows.append(("tenant globex, same prompt", cache.send("globex", SHARED)))
    rows.append(("tenant acme again", cache.send("acme", SHARED)))
    return rows


def concurrent_cold_start(calls=5):
    """All calls arrive in the same fake second on an empty cache."""
    cache = Cache(Clock())
    return [cache.send("acme", SHARED) for _ in range(calls)]


def warm_first(calls=5):
    """One call first; the rest follow once its entry is ready."""
    clock = Clock()
    cache = Cache(clock)
    first = cache.send("acme", SHARED)
    clock.advance(WARMUP)
    return [first] + [cache.send("acme", SHARED) for _ in range(calls - 1)]


def totals_for_uses(uses, ttl):
    """(units without caching, units with caching) for repeated SHARED."""
    clock = Clock()
    cache = Cache(clock)
    cached = 0
    for _ in range(uses):
        cached += cache.send("acme", SHARED, ttl=ttl).units
        clock.advance(WARMUP)
    return uses * len(SHARED) * PLAIN, cached


def scenario_lookback():
    """Save SHARED, then send it again with new blocks added after it."""
    rows = []
    for label, added, limit in (("adds 2 blocks, look-back 3", 2, LOOKBACK),
                                ("adds 5 blocks, look-back 3", 5, LOOKBACK),
                                ("adds 5 blocks, no limit", 5, None)):
        clock = Clock()
        cache = Cache(clock, lookback=limit)
        cache.send("acme", SHARED)
        clock.advance(WARMUP)
        turn = [f"new{i}" for i in range(added * BLOCK)]
        rows.append((label, cache.send("acme", SHARED + turn)))
    return rows


# ---- printing -------------------------------------------------------------

def print_table(title, rows):
    print(f"\n== {title} ==")
    print(f"{'call':<40}{'read':>6}{'written':>9}{'plain':>7}{'units':>8}")
    for label, u in rows:
        print(f"{label:<40}{u.read:>6}{u.written:>9}{u.plain:>7}{u.units:>8}")


def main():
    print("SIMULATED provider service. Invented units, not any provider's prices.")
    print(f"BLOCK={BLOCK} MIN_PREFIX={MIN_PREFIX} TTL={TTL} LONG_TTL={LONG_TTL} "
          f"WARMUP={WARMUP}")
    print(f"per token: PLAIN={PLAIN} WRITE={WRITE} LONG_WRITE={LONG_WRITE} READ={READ}")

    keys_a = block_keys("acme", tokenize("kite lamp moss nail oar pear quill rope sail"))
    keys_b = block_keys("acme", tokenize("kite DOOR moss nail oar pear quill rope sail"))
    print("\n== chained block keys (first 8 hex digits) ==")
    print("first prompt ->", [k[:8] for k in keys_a])
    print("word 2 changed ->", [k[:8] for k in keys_b])
    print("9 tokens give 2 keys (full blocks only); one early change alters both")

    print_table("cold call, then warm", scenario_cold_then_warm())
    print_table("minimum prefix and part-blocks", scenario_minimum())
    print_table("lifetime and refresh", scenario_lifetime())

    print("\n== 4 calls, 300s apart ==")
    print(f"no caching      {4 * len(SHARED) * PLAIN:>6}")
    print(f"short lifetime  {total_for_spaced_calls(TTL):>6}")
    print(f"long lifetime   {total_for_spaced_calls(LONG_TTL):>6}")

    print_table("breakpoint and changing last line", scenario_breakpoint())

    print("\n== invalidators (second call, after warm-up) ==")
    for label, old, new in invalidator_cases():
        usage = send_after_warmup(old, new)
        print(f"{label}: read {usage.read} of {len(new)}")
        print(f"    {diagnose(old, new)}")

    print_table("per-tenant scope", scenario_tenants())

    for title, results in (("5 calls at once, cold", concurrent_cold_start()),
                           ("1 call, wait, then 4", warm_first())):
        rows = [(f"call {n}", u) for n, u in enumerate(results, start=1)]
        print_table(title, rows)
        print(f"total units: {sum(u.units for u in results)}")

    print("\n== break-even (16-token prefix) ==")
    print(f"uses needed, short lifetime: {break_even(WRITE)}")
    print(f"uses needed, long lifetime:  {break_even(LONG_WRITE)}")
    print(f"{'uses':<6}{'no cache':>10}{'short':>8}{'long':>8}")
    for uses in range(1, 6):
        plain, short = totals_for_uses(uses, TTL)
        _, long = totals_for_uses(uses, LONG_TTL)
        print(f"{uses:<6}{plain:>10}{short:>8}{long:>8}")

    print_table("bounded look-back (16 tokens saved first)", scenario_lookback())


if __name__ == "__main__":
    main()
