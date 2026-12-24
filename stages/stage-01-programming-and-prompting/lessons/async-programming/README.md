# Async programming

## The idea in a paragraph

Most of the time a program spends talking to a network, a database or an LLM provider is not spent computing anything; it is spent waiting, while the CPU sits idle. Async programming lets a single thread use that idle stretch productively, starting another piece of work while the first is still waiting, instead of sitting still until the wait ends. In Python this is built around the `async`/`await` keywords and the `asyncio` module that ships with the language: write a function with `async def`, then use `await` inside it at the points where it has to pause for something slow. The payoff shows up only when several such waits can overlap: calling three independent things one after another costs the sum of all three waits, while starting them together and waiting on all of them at once costs close to the single longest wait. For code calling an LLM API, or any other slow service, several times in a row, this difference is often the whole reason to reach for async.

## How it works

### What `async def` actually creates

Calling a normal function runs it immediately, start to finish, and the caller is stuck for the whole duration. Calling an `async def` function does not run the body at all; it builds and returns a coroutine object, a paused, resumable chunk of code that remembers where it is and what its local variables hold, but has not executed a line yet. Nothing inside it runs until something drives it forward, by awaiting it directly or scheduling it as a separate unit of work.

Inside a coroutine, `await` is the one thing that can pause it mid-execution and hand control back. It is a narrow mechanism: it only works on coroutines, tasks, futures, or a matching protocol object, not a general "wait a little" instruction.

One detail that trips people up: awaiting a plain coroutine object, on its own, does not give anything else a turn to run. It executes the body directly, in place, the way a normal call would, and the pause only ripples outward if that coroutine itself hits an `await` that has to wait. A task is different: wrapping a coroutine as a task schedules it as its own tracked work, and awaiting a pending task is what gives something else a chance to run.

### The event loop directs work, but does not perform it

Every coroutine and task in a run of `asyncio` is driven by one event loop in a single thread, whose job is to decide what runs next; it is a dispatcher, not a worker that waits or computes itself.

The loop is cooperative rather than preemptive. An operating system's thread scheduler can interrupt a running thread at almost any instruction; the event loop never does. Whatever is running keeps running until it gives up control at an `await` on something not immediately available, and only then does the loop pick something else, however long that stretch takes.

When nothing is ready to continue, the loop simply waits on the operating system to signal a change, which is why idle async tasks use almost no CPU.

### Three different ways to "do more than one thing"

A process is a fully separate program with its own private memory; several can run at once on several CPU cores, but they are the heaviest of the three to start and hardest to pass data between.

A thread is a separate line of execution inside the same process, sharing its memory. The operating system can switch between threads at almost any point, so two threads touching the same data can interleave in an order the programmer never pictured. In standard CPython, threads also share a single lock around running Python bytecode, so several threads doing CPU-heavy work still will not use several cores at once; that is one interpreter's limitation, not a universal trait of threads, and newer builds are already loosening it.

A coroutine, run under an event loop, is cooperative: one piece of code executes at any instant, giving up its turn only where it chose to, at `await`.

This is why async helps I/O-bound work and does nothing for CPU-bound work. A waiting program leaves the CPU idle, so the loop can run a different coroutine in that gap; several overlapping waits collapse the total time toward the single slowest one, rather than the sum of all. A coroutine doing real computation has no such gap: it keeps the thread busy until it finishes, and nothing else gets a turn. Async weaves idle stretches together; it does not create CPU capacity, which genuine parallelism still needs from separate processes or threads outside that shared lock.

### A blocking call freezes everything, not just the caller

If code inside a coroutine calls something that blocks the thread directly, such as a blocking sleep or database driver, the loop gets no chance to step in: the thread is busy running code that never offers a switching point, so every other task, timer and I/O operation on that loop is stuck, even though none have anything to do with whatever is blocking.

This is the easiest way to undo the whole benefit of async code: writing `async def` does not, by itself, make a slow call inside it non-blocking, only a call reaching an `await` yields control.

The fix: swap in a genuinely async client (an async HTTP or LLM SDK) instead of its blocking equivalent, or `await` a handoff of the work to a separate thread so the loop's own thread stays free.

### Running things together instead of one after another

Writing `await` inside a loop, one call after the next, gives no overlap: each runs to completion before the next starts, so the total sums every wait, the same as blocking calls in sequence. To get the overlap, the work needs to start together, then be waited on together.

This matters for code needing several responses from an LLM API: each call spends nearly all its time waiting on the provider, so starting several together lets the batch finish in roughly the time of the slowest request, not the sum of all of them.

There are two common shapes for "wait for the group." One starts every piece of work, then waits until all finish, handing back results in the order they started; useful when nothing can happen until every result is in. The other takes results as each finishes, in whatever order that is, which suits handling results one at a time, or letting an early good-enough result abandon the rest.

Python 3.11 added `asyncio.TaskGroup`, a structured-concurrency alternative to a bare `gather` call: tasks started in its `with` block are cancelled together the moment one fails, with the failures raised together when the block exits. This lesson sticks with `gather` and `as_completed`, the longer-standing stdlib tools that work across more versions still in use; `TaskGroup` is worth reaching for once a codebase can assume Python 3.11 or later.

### Keeping concurrency within limits

Starting every piece of work at once runs into a real wall: most APIs cap how many requests can be in flight, so firing a thousand requests the moment a thousand items need handling tends to get most rejected or delayed rather than run in parallel.

The fix is to cap how many calls are in flight, letting the rest queue and start as a slot frees. The standard tool is a counting lock that only a fixed number of coroutines can hold at once: each acquires a slot before its call and releases it when done, with no retry logic needed. The right cap depends on the limits of whatever is being called.

## A small version in code

The example below stands in for three independent slow round trips, the kind you get from a network or LLM API call, using nothing but `asyncio.sleep`, so it needs no network access or API key.

```python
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
```

`check_stock` awaits `asyncio.sleep`, so the loop can use that pause for something else; `check_stock_blocking` calls `time.sleep` directly, which never reaches an `await`. `run_sequential` awaits each check one at a time, `run_concurrent` hands a coroutine per check to `asyncio.gather`, which starts them together, and `run_broken` is identical except that one check, chosen by `broken_index`, is swapped for the blocking version.

A driver times each one:

```python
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
```

This produces output along these lines, from an actual run:

```text
sequential: total 0.126s
  warehouse-a: waited 0.042s (asked for 0.040s)
  warehouse-b: waited 0.052s (asked for 0.050s)
  warehouse-c: waited 0.032s (asked for 0.030s)

concurrent: total 0.052s
  warehouse-a: waited 0.042s (asked for 0.040s)
  warehouse-b: waited 0.052s (asked for 0.050s)
  warehouse-c: waited 0.032s (asked for 0.030s)

concurrent, but one check blocks: total 0.087s
  warehouse-a: waited 0.056s (asked for 0.040s)
  warehouse-b: waited 0.056s (asked for 0.050s)
  warehouse-c: waited 0.031s (asked for 0.030s)
```

The three delays, 0.04s, 0.05s and 0.03s, sum to 0.12s. Sequential lands at 0.126s, close to that sum; concurrent lands at 0.052s, close to the single longest delay, because `gather` starts all three together and their waits overlap. The broken run, where only `warehouse-b` was swapped to the blocking call, lands at 0.087s: `warehouse-a` and `warehouse-c` both took longer than their own asked-for delays, even though neither was touched, because the blocking call occupied the shared thread for its full duration.

Capping concurrency follows the same shape. A semaphore holds a fixed number of slots; each coroutine acquires one before its call and releases it afterward, and anything beyond the count queues automatically:

```python
async def check_stock_limited(item, delay, limiter):
    async with limiter:
        return await check_stock(item, delay)


async def run_limited(checks, max_at_once):
    limiter = asyncio.Semaphore(max_at_once)
    coroutines = [check_stock_limited(item, delay, limiter) for item, delay in checks]
    return await asyncio.gather(*coroutines)
```

With a longer list and a small `max_at_once`, the total lands between the sequential and concurrent extremes, which is what a rate limit forces a real caller to accept.

### When one call in a batch fails

`asyncio.gather` must decide what happens to the rest of a batch once one call raises. By default, the first exception is re-raised at the `await asyncio.gather(...)` call, and every other check still running is cancelled. Passing `return_exceptions=True` changes that: `gather` places the exception into the results list, in that check's own position, and lets every other check finish.

```python
async def run_gather_default(checks):
    coroutines = [check_stock_or_fail(item, delay, fail) for item, delay, fail in checks]
    return await asyncio.gather(*coroutines)


async def run_gather_safe(checks):
    coroutines = [check_stock_or_fail(item, delay, fail) for item, delay, fail in checks]
    return await asyncio.gather(*coroutines, return_exceptions=True)
```

Run against a batch where the middle check is set to fail, this produces:

```text
gather, default: one check fails
  raised and stopped the batch: warehouse-b: stock service unavailable

gather, return_exceptions=True: one check fails
  warehouse-a: {'item': 'warehouse-a', 'delay': 0.02}
  warehouse-b: collected error instead of raising (warehouse-b: stock service unavailable)
  warehouse-c: {'item': 'warehouse-c', 'delay': 0.04}
```

The default run never produces a result for `warehouse-a` or `warehouse-c`; one exception wiped out the whole batch. The safe run keeps both results and reports the failure alongside them.

### Bounding a single call with a timeout

A call can also hang, with no result and no exception. `asyncio.wait_for` wraps it with a deadline: a call that finishes first returns its result as normal; one still running when the deadline passes is cancelled, and `wait_for` raises `asyncio.TimeoutError`.

```python
async def run_with_timeout(coro, timeout):
    return await asyncio.wait_for(coro, timeout=timeout)
```

Run against a quick call and a stuck one, this produces:

```text
wait_for: one call finishes in time, one is cut off
  finished in time: {'item': 'warehouse-d', 'delay': 0.02, 'elapsed': 0.021}
  cut off after the timeout: asyncio.TimeoutError
```

This is unrelated to batching: even one call on its own can need this bound whenever the other end might not answer.

## Where it goes wrong

- Calling a blocking function inside a coroutine, expecting `async def` alone to make it non-blocking. Only a call that itself awaits something yields control.
- Awaiting coroutines one after another in a loop, expecting the speed of `asyncio.gather`; sequential awaiting never overlaps.
- Firing an unbounded number of concurrent calls at a rate-limited API, getting most rejected or throttled instead of run in parallel.
- Assuming one blocking call only delays the task that made it, when a shared loop stalls every task on it for the full duration.
- Treating `await` as a generic pause button, when it only works on coroutines, tasks, futures or a matching protocol object, and mixing up a coroutine awaited directly with one wrapped as a task: only awaiting a pending task gives something else a turn to run.
- Starting a task with `asyncio.create_task(...)` and keeping no reference to it, so nothing holds it alive and it can be garbage collected before it finishes.
- Calling `asyncio.run()` from inside code already running on an event loop, such as a notebook cell; it raises instead of nesting, since it is the one outermost entry point, called once.

## Check yourself

1. What does calling an `async def` function produce, and when does its body start running?
2. At what exact point can the event loop switch to a different task?
3. Why does a blocking `time.sleep()` inside a coroutine delay tasks that have nothing to do with it?
4. Why does `asyncio` speed up network-bound code but not computation-bound code?
5. What is the difference between awaiting several coroutines one at a time versus starting them with `asyncio.gather`?
6. Why would several concurrent LLM API calls typically finish faster than the same calls made one after another?
7. Why cap concurrency with a semaphore instead of starting every call at once?
8. In the broken example, only one of three checks used the blocking call, yet all three were affected. Why?

<details>
<summary>Answers</summary>

1. A coroutine object holding not-yet-run state; the body starts only once awaited or scheduled as a task.
2. Only when the running task reaches an `await` on something not already finished; the loop never interrupts mid-run.
3. The loop and every task share one thread. A blocking call occupies it without reaching an `await`, stalling every task until it returns.
4. Async lets one task's idle wait run another task's code; it adds no CPU capacity, and a computation-heavy task has no idle time to hand over.
5. Awaiting one at a time sums every wait; starting them together overlaps the waits, so the total is close to the single slowest call.
6. Each call waits for the provider rather than using the CPU, so starting several together overlaps that waiting instead of summing it.
7. Providers cap requests in flight or per unit of time; a semaphore lets a fixed number run while the rest wait their turn, instead of risking rejection or throttling.
8. All three share one thread; the blocking call occupies it for its full duration without yielding, so the loop cannot advance the other two meanwhile.

</details>
