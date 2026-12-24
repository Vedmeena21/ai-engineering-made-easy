"""
Small demo of asyncio concurrency, using fake "warehouse stock check" calls
as a stand-in for any slow round trip (a network request, an LLM API call).
Stdlib only. No API key, no network. All delays are tiny so this runs fast.

Five things are shown:
1. run_sequential      - await each check one after another (slow, times
                          add up)
2. run_concurrent      - start all checks together with asyncio.gather
                          (fast, total time is close to the single longest
                          check)
3. run_broken          - same as concurrent, but one check uses the
                          blocking time.sleep() instead of asyncio.sleep().
                          That one change freezes the whole event loop, so
                          every check is delayed, not just the broken one.
4. run_gather_default / run_gather_safe - a batch where one check raises
                          an exception. By default asyncio.gather lets the
                          first exception propagate and cancels the other
                          checks still running. Passing
                          return_exceptions=True instead collects that
                          exception as an entry in the results list, so the
                          other checks are left to finish.
5. run_with_timeout    - bounds a single call with asyncio.wait_for. This
                          is independent of how many checks run at once:
                          even one lone call can hang, and wait_for cuts it
                          off after a fixed timeout by raising
                          asyncio.TimeoutError.
"""

import asyncio
import time


async def check_stock(item, delay):
    """Simulate a slow stock lookup for one warehouse item.

    The asyncio.sleep() here stands in for the actual wait during a real
    I/O call: the CPU is idle, so the event loop is free to run other
    coroutines while this one is paused.
    """
    start = time.perf_counter()
    await asyncio.sleep(delay)
    elapsed = time.perf_counter() - start
    return {"item": item, "delay": delay, "elapsed": elapsed}


async def check_stock_blocking(item, delay):
    """Same lookup, but broken: it blocks the thread instead of yielding.

    time.sleep() does not await anything, so it never hands control back
    to the event loop. Every other task sharing this loop is stuck until
    this call returns, even though they have nothing to do with it.
    """
    start = time.perf_counter()
    time.sleep(delay)
    elapsed = time.perf_counter() - start
    return {"item": item, "delay": delay, "elapsed": elapsed}


async def run_sequential(checks):
    """Await each check one at a time. Total time sums every delay."""
    results = []
    for item, delay in checks:
        result = await check_stock(item, delay)
        results.append(result)
    return results


async def run_concurrent(checks):
    """Start every check together and wait for all of them at once.

    Because each check's wait overlaps with the others, total time is
    close to the single longest delay, not the sum of all of them.
    """
    coroutines = [check_stock(item, delay) for item, delay in checks]
    return await asyncio.gather(*coroutines)


async def run_broken(checks, broken_index):
    """Same shape as run_concurrent, but one task blocks the thread.

    broken_index picks which check in the list uses check_stock_blocking
    instead of check_stock. The other tasks still look fine in the code,
    but they all pay for the one blocking call.
    """
    coroutines = []
    for position, (item, delay) in enumerate(checks):
        if position == broken_index:
            coroutines.append(check_stock_blocking(item, delay))
        else:
            coroutines.append(check_stock(item, delay))
    return await asyncio.gather(*coroutines)


async def check_stock_or_fail(item, delay, fail=False):
    """Same lookup as check_stock, but can be told to raise instead.

    fail=True stands in for a check that legitimately errors out (the
    warehouse's service is down for that one item), separate from the
    blocking-call problem above.
    """
    await asyncio.sleep(delay)
    if fail:
        raise ValueError(f"{item}: stock service unavailable")
    return {"item": item, "delay": delay}


async def run_gather_default(checks):
    """Gather a batch where one check may fail, with gather's default
    behaviour: the first exception raised is re-raised here, and every
    other still-running check in the batch is cancelled.
    """
    coroutines = [check_stock_or_fail(item, delay, fail) for item, delay, fail in checks]
    return await asyncio.gather(*coroutines)


async def run_gather_safe(checks):
    """Same batch, but with return_exceptions=True.

    Instead of raising, gather puts the exception object itself into the
    results list in that check's position, and every other check still
    gets to finish and report its own result.
    """
    coroutines = [check_stock_or_fail(item, delay, fail) for item, delay, fail in checks]
    return await asyncio.gather(*coroutines, return_exceptions=True)


async def check_stock_hangs(item):
    """Stands in for a call that never comes back in a reasonable time
    (a stuck network request, a server that stopped responding).

    The delay is much longer than any timeout used against it below, so
    this never actually gets to finish in the demo or the tests.
    """
    await asyncio.sleep(10)
    return {"item": item}


async def run_with_timeout(coro, timeout):
    """Bound a single call with asyncio.wait_for.

    This has nothing to do with how many calls run together: even one
    call on its own can hang, and wait_for cuts it off after `timeout`
    seconds by raising asyncio.TimeoutError, instead of waiting forever.
    """
    return await asyncio.wait_for(coro, timeout=timeout)


async def timed(label, coro):
    """Run one coroutine, print its label, total time and per-item timing."""
    start = time.perf_counter()
    results = await coro
    total = time.perf_counter() - start
    print(f"\n{label}: total {total:.3f}s")
    for result in results:
        print(f"  {result['item']}: waited {result['elapsed']:.3f}s "
              f"(asked for {result['delay']:.3f}s)")
    return total


async def main():
    checks = [("warehouse-a", 0.04), ("warehouse-b", 0.05), ("warehouse-c", 0.03)]

    sequential_total = await timed("sequential", run_sequential(checks))
    concurrent_total = await timed("concurrent", run_concurrent(checks))
    broken_total = await timed(
        "concurrent, but one check blocks",
        run_broken(checks, broken_index=1),
    )

    print(f"\nsequential ({sequential_total:.3f}s) is roughly the sum of "
          f"every delay.")
    print(f"concurrent ({concurrent_total:.3f}s) is roughly the longest "
          f"single delay.")
    print(f"the broken version ({broken_total:.3f}s) loses most of that "
          f"speedup, even though two of the three checks were never "
          f"touched.")

    failing_checks = [
        ("warehouse-a", 0.02, False),
        ("warehouse-b", 0.01, True),
        ("warehouse-c", 0.04, False),
    ]

    print("\ngather, default: one check fails")
    try:
        await run_gather_default(failing_checks)
    except ValueError as error:
        print(f"  raised and stopped the batch: {error}")

    print("\ngather, return_exceptions=True: one check fails")
    safe_results = await run_gather_safe(failing_checks)
    for item_name, result in zip((c[0] for c in failing_checks), safe_results):
        if isinstance(result, Exception):
            print(f"  {item_name}: collected error instead of raising ({result})")
        else:
            print(f"  {item_name}: {result}")

    print("\nwait_for: one call finishes in time, one is cut off")
    on_time = await run_with_timeout(check_stock("warehouse-d", 0.02), timeout=0.2)
    on_time_display = {**on_time, "elapsed": round(on_time["elapsed"], 3)}
    print(f"  finished in time: {on_time_display}")
    try:
        await run_with_timeout(check_stock_hangs("warehouse-e"), timeout=0.02)
    except asyncio.TimeoutError:
        print("  cut off after the timeout: asyncio.TimeoutError")


if __name__ == "__main__":
    asyncio.run(main())
