"""Estimate whether an open-weight model fits a memory budget.

Standard library only. No network, no key, deterministic.
Every model shape below is invented, and every figure printed is an estimate.
GB means 10^9 bytes. GiB means 2^30 bytes.
"""

GB = 10**9
GIB = 2**30
# Assumption, not a measurement: extra room for activations, buffers and the
# runtime, as a fraction of weights plus cache. Measure the real setup.
ASSUMED_HEADROOM = 0.20


def _positive_ints(**values):
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer, got {value!r}")


def weight_bytes(parameters, bits):
    """Bytes for the weights alone. Real files differ a little."""
    _positive_ints(parameters=parameters, bits=bits)
    return parameters * bits / 8


def kv_cache_bytes(layers, kv_heads, head_dim, tokens, requests, bytes_per_value):
    """Plain full cache: one key and one value per layer, head, token and request."""
    _positive_ints(layers=layers, kv_heads=kv_heads, head_dim=head_dim,
                   tokens=tokens, requests=requests, bytes_per_value=bytes_per_value)
    return 2 * layers * kv_heads * head_dim * tokens * requests * bytes_per_value


def fit(shape, budget_bytes, headroom=ASSUMED_HEADROOM):
    """Return each part, the total and a verdict. Uses total parameters only."""
    if budget_bytes <= 0:
        raise ValueError("budget_bytes must be positive")
    if headroom < 0:
        raise ValueError("headroom must not be negative")
    weights = weight_bytes(shape["parameters"], shape["bits"])
    cache = kv_cache_bytes(shape["layers"], shape["kv_heads"], shape["head_dim"],
                           shape["tokens"], shape["requests"], shape["bytes_per_value"])
    extra = (weights + cache) * headroom
    total = weights + cache + extra
    return {"weights": weights, "cache": cache, "headroom": extra,
            "total": total, "fits": total <= budget_bytes}


def quantise(values, bits):
    """Symmetric rounding to signed integers. Returns the integers and the scale."""
    _positive_ints(bits=bits)
    if bits < 2:
        raise ValueError("bits must be at least 2")
    if not values:
        raise ValueError("values must not be empty")
    top = 2 ** (bits - 1) - 1
    scale = max(abs(v) for v in values) / top or 1.0
    return [round(v / scale) for v in values], scale


def dequantise(integers, scale):
    return [i * scale for i in integers]


def mean_error(values, bits):
    """Average absolute difference after a round trip."""
    restored = dequantise(*quantise(values, bits))
    return sum(abs(a - b) for a, b in zip(values, restored)) / len(values)


def report(title, shape, budget_bytes):
    result = fit(shape, budget_bytes)
    print(f"\n{title} (invented shape, estimates)")
    print(f"  budget: {budget_bytes / GB:.2f} GB = {budget_bytes / GIB:.2f} GiB")
    for part in ("weights", "cache", "headroom", "total"):
        note = f" (assumed {ASSUMED_HEADROOM:.0%})" if part == "headroom" else ""
        size = result[part]
        print(f"  {part:<9}{size / GB:7.2f} GB {size / GIB:7.2f} GiB{note}")
    print(f"  verdict: {'fits' if result['fits'] else 'does not fit'}")


DENSE = {"parameters": 6_000_000_000, "bits": 4, "layers": 24, "kv_heads": 8,
         "head_dim": 128, "tokens": 8192, "requests": 1, "bytes_per_value": 2}
# Mixture of experts: only some parameters are active per token, but all of them
# must be held, so the estimate reads "parameters" (the total).
MOE = dict(DENSE, parameters=40_000_000_000, active_parameters=6_000_000_000)
# Made-up weights, chosen only to show rounding.
TOY_WEIGHTS = [0.91, -0.42, 0.07, -0.88, 0.33, 0.56, -0.13, 0.02]


def main():
    budget = 8 * GB
    report("Dense model, 1 request", DENSE, budget)
    report("Dense model, 4 requests", dict(DENSE, requests=4), budget)
    report("Mixture of experts, 1 request", MOE, budget)
    active = weight_bytes(MOE["active_parameters"], MOE["bits"])
    total = weight_bytes(MOE["parameters"], MOE["bits"])
    print(f"  active weights only would be {active / GB:.2f} GB (wrong for memory); "
          f"all weights are {total / GB:.2f} GB")
    print("\nRounding toy weights (mean absolute error)")
    for bits in (8, 4, 2):
        integers, _ = quantise(TOY_WEIGHTS, bits)
        print(f"  {bits} bits: error {mean_error(TOY_WEIGHTS, bits):.4f}  integers {integers}")


if __name__ == "__main__":
    main()
