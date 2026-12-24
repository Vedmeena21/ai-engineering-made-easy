# API requests

## The idea in a paragraph

A script that talks to a web API does three things in order: it sends a message asking for something, waits for a reply, and interprets that reply. The sending part is an HTTP request: a method saying what kind of action this is, a URL saying where, optional headers carrying metadata, and sometimes a JSON body. The interpreting part is an HTTP response: a status code summarizing what happened, headers of its own, and usually a JSON body. Most of what trips people up here, timeouts, retries, waiting between attempts, exists for one reason: the network is unreliable in ways a plain function call never has to deal with. A function call either returns a value or raises an error right away. A network call can also hang, come back late, come back wrong, or tell the caller to wait and try again. What follows is about handling that range of outcomes without falling over or hammering a server that already said no.

## How it works

### The request, piece by piece

A method tells the server what kind of operation this is: fetching, creating, replacing, changing, or removing something. This matters for retry safety later: fetching the same thing twice is usually harmless, but creating it twice by accident might leave two copies behind.

The URL identifies the resource, and query parameters narrow what is asked for. Anything appended to a URL tends to end up in logs and proxies, so it belongs to non-secret filtering and paging, never credentials.

Headers are key and value pairs riding alongside a request or response, separate from the body, because some information, who is asking, what format the body is in, is about the exchange itself, not the data exchanged. The header a script sends to prove who it is usually looks like `Authorization: <scheme> <value>`. One common scheme treats mere possession of a token as proof of identity, like a physical ticket granting entry with no further questions. That is why such a token must never travel over a plain connection: anyone intercepting it can reuse it as the legitimate caller. A 401 usually means the server wanted a header it did not get.

The body is the actual payload. For an API it is almost always JSON, a text format mapping onto plain data shapes: objects, lists, strings, numbers, booleans. That is why most HTTP tools offer a call that hands back parsed data rather than making the caller split text by hand.

### The response and status codes

Every response carries a three-digit status code as a coarse verdict, grouped into five classes by the first digit. The class is worth memorizing; the exact number inside it is detail to look up when needed.

- 1xx, informational: the exchange is not finished yet; rare in everyday scripting.
- 2xx, success: received, understood and accepted, in several shades, all meaning nothing for the client to fix.
- 3xx, redirection: the thing asked for now lives elsewhere; most tools follow a redirect automatically.
- 4xx, client error: the request itself is the problem. The fix is to change the request, not resend it.
- 5xx, server error: the server, or something it depends on, failed on a request that looked fine; often worth just trying again shortly.

That split decides what is worth retrying, with two exceptions on the 4xx side: a too-many-requests status and a request-timeout status, neither of which is really a complaint about the request's content, just a signal to wait or reconnect. Every other 4xx is a judgment about this request, and resending it reliably gets the same judgment again. A 5xx, or a network failure like a dropped connection with no response at all, is evidence about the server's state at that moment, which can differ a second later.

A separate trap: a JSON body that parses cleanly is not the same as success. A server can return a well-formed JSON body describing an error, for example a 500 response with a small object naming the error. The status code, not whether the body parses, decides success.

### Timeouts: connect versus read

A single HTTP call has at least two separate waiting periods, and each can be given its own limit.

A connect timeout bounds how long to wait for the connection to get established, before any HTTP conversation has started; if it runs out, the caller never reached the server. A read timeout bounds how long to wait for data once the connection is open; usually a gap between pieces of the response arriving, not a cap on the whole download, so a slow but steady download can still finish. What a read timeout actually catches is silence after the connection opens.

This split matters because a connection can succeed instantly while the server has quietly stopped responding, or can stall for an unrelated reason before connecting. One combined timeout is fine for a quick script; separate ones let code stay patient about a slow server while staying strict about one that goes silent after connecting.

HTTP tools make different choices about what happens when no timeout is set at all, from waiting forever to a modest default that can change between versions. A script making network calls should always pass an explicit timeout, every time: with none, it is one dropped server away from hanging forever, with no error and no hint about what went wrong.

### Retries with backoff and jitter

Retrying means the first attempt failed, so the same request is sent again, hoping the failure was temporary. That makes sense for a dropped connection, a generic internal error, or a server asking for a fresh attempt, but not for a failure that is a verdict about the request itself; resending one with wrong credentials or a missing resource produces the identical rejection. Client errors generally should not be retried as sent, because the problem is the request; server errors, dropped connections, and the two 4xx codes that are really a wait hint rather than a verdict, generally are worth a retry, since the problem is more likely temporary.

When a retry happens matters too. Retrying instantly, in a tight loop, is close to useless against an overloaded server, since it adds load at the moment the server has least room to spare. Backing off means waiting longer between each attempt, growing with each try, up to a cap so it does not grow without bound. The exact starting delay and cap are choices each system makes for its own traffic, not a number to memorize.

Growing the wait alone is not quite enough. If many callers hit the same failure and all back off on an identical schedule, they will all try again at the identical later moment: the backoff delays one synchronized wave rather than spreading it out. Adding randomness to each caller's wait spreads a crowd of callers across a window instead of letting them fire in lockstep, desynchronizing independent callers rather than making any single caller's retries smarter. One way to size that randomness is to let it add up to another full delay's worth on top, so each attempt lands between one and two times the planned delay: enough spread without letting any single wait balloon further.

Some responses carry a header telling the caller how long to wait before trying again, instead of leaving it to guess. When present, the caller should honor it rather than apply a shorter self-computed delay, since the server knows better how long its own overload will last. A caller's own formula is only a fallback for when no hint is given.

None of the exact numbers that come up when reading about this, the starting delay, the cap, the attempt budget, carry over between systems; they are choices a service makes for its own traffic. What carries over is the shape: branch on why the attempt failed, grow the wait, add randomness, cap it, give up after a fixed budget, and honor a server's wait hint when given. Past enough sustained failure, many systems stop calling a struggling dependency for a while instead of retrying call by call, a pattern usually called a circuit breaker.

## A small version in code

The code in the `code/` folder needs only Python's own standard tools, no API key and no real network call. A small scripted stand-in hands back a fixed status code, and sometimes a header, instead of opening a socket, isolating the decision-making part, what to retry, how long to wait, when to honor a server hint, when to give up, from the mechanics of sending bytes, which an HTTP client's own request call already handles.

A `FakeResponse` just bundles a status code with optional headers:

```python
class FakeResponse:
    """Stand-in for an HTTP response: a status code plus optional headers."""

    def __init__(self, status, headers=None, body=None):
        self.status = status
        self.headers = headers or {}
        self.body = body
```

`make_scripted_transport` turns a plain list of status codes into something that behaves like a sequence of calls to a flaky server. A call can also be the `DROP` sentinel instead of a status, meaning that attempt raises `ConnectionError`, a dropped connection with no response at all:

```python
def make_scripted_transport(statuses, headers_by_call=None):
    """Return a transport that replays a fixed list of statuses in order,
    repeating the last once the list runs out. An entry can be the DROP
    sentinel instead of a status, meaning that call raises ConnectionError.
    headers_by_call: optional list of header dicts matching statuses.
    """
    call_count = [0]

    def transport():
        index = min(call_count[0], len(statuses) - 1)
        call_count[0] += 1
        status = statuses[index]
        if status == DROP:
            raise ConnectionError("connection dropped")
        headers = {}
        if headers_by_call is not None:
            hi = min(index, len(headers_by_call) - 1)
            headers = headers_by_call[hi] or {}
        return FakeResponse(status, headers=headers, body={"status": status})

    transport.call_count = call_count
    return transport
```

The actual retry logic lives in `call_with_retry`, which calls that fake transport instead of making a real request:

```python
def call_with_retry(transport, max_attempts=5, base_delay=0.01, max_delay=1.0,
                     sleep=time.sleep, rand=random.random):
    """Call transport() with retry, backoff and jitter.

    transport: returns a FakeResponse, or raises a connection error for a
    dropped connection with no response at all. Returns the FakeResponse
    on success (2xx); raises GiveUp if the attempt budget runs out, or
    re-raises a client error (4xx other than 429 and 408) immediately.
    response.waits lists the waits actually slept, for tests.
    """
    waits = []
    for attempt in range(1, max_attempts + 1):
        try:
            response = transport()
        except ConnectionError:
            # no response at all, but transient like a 5xx: back off and retry
            if attempt == max_attempts:
                break
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            jitter = delay * rand()
            wait = delay + jitter
            sleep(wait)
            waits.append(wait)
            continue

        status = response.status

        if 200 <= status < 300:
            response.waits = waits
            return response

        if status == 429 or status == 408:
            # both ask for the same request again, not a different one
            if attempt == max_attempts:
                break
            retry_after = response.headers.get("Retry-After", base_delay)
            sleep(retry_after)
            waits.append(retry_after)
            continue

        if 400 <= status < 500:
            # client error, not 429 or 408: retrying would get the same result
            raise RuntimeError(f"client error {status}, not retrying")

        # 5xx or anything else: treat as transient, back off and retry
        if attempt == max_attempts:
            break
        delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
        jitter = delay * rand()
        wait = delay + jitter
        sleep(wait)
        waits.append(wait)

    raise GiveUp(f"gave up after {max_attempts} attempts")
```

Each branch matches a point made above. A 2xx returns right away, with the waits attached for tests. A dropped connection has no status to read, so it is caught and treated like a 5xx. A 429 or 408 waits on the server's hint when given, falling back to `base_delay` otherwise, since both ask for the same request again, not a different one. Any other 4xx raises immediately, no sleep. Everything else, a 5xx or a dropped connection, doubles the wait each attempt, capped at `max_delay`, with randomness added so callers failing together do not all retry at once.

Five scripted scenarios exercise the branches above. Running the file prints something like this: the jitter means the exact decimals differ run to run, so treat the shape, growing waits for a 5xx or dropped connection, steady fallback waits for 429 and 408, as the point, not these numbers:

```text
Scenario 1: 500, 500, 200 -- recovers on the third call
  final status: 200, calls made: 3, waits: [0.0132, 0.0382]
Scenario 2: always 429 with Retry-After -- loop obeys the header
  final status: 200, waits used: [0.3, 0.3] (matches the server's Retry-After, not the loop's own backoff)
Scenario 3: always 404 -- no retry, stops on the first call
  stopped immediately: client error 404, not retrying, calls made: 1
Scenario 4: 408, 408, 200 -- a request timeout is retried, not rejected
  final status: 200, calls made: 3, waits: [0.01, 0.01]
Scenario 5: dropped connection, dropped connection, 200 -- caught and retried like a 5xx
  final status: 200, calls made: 3, waits: [0.0185, 0.0212]
```

Scenario one fails twice then succeeds, waits growing between attempts. Scenario two always reports too-many-requests with a hint of three tenths of a second; the waits match that hint, not the doubling formula. Scenario three always reports not-found and stops after one call, a verdict about the request, not a hiccup worth retrying. Scenario four always reports a request timeout; it takes the same branch as scenario two, so its waits hold at the fallback rather than growing, since no header was scripted this time. Scenario five drops the connection twice before succeeding; with no status to read for either dropped attempt, the loop backs off like a 5xx, growing the same way scenario one does.

A real script would replace `make_scripted_transport` with a function opening a connection with an explicit timeout, reusing `call_with_retry` unchanged. Nothing about the retry decision depends on how the bytes get sent.

## Where it goes wrong

- Treating a parsed JSON body as proof the call worked, when a failing response can carry a valid JSON body describing the failure.
- Making calls with no timeout, assuming a tool's default is reasonable; defaults differ and change between versions.
- Retrying every non-success result the same way, or the reverse: giving up on a request-timeout status like a plain 4xx, when it is really a hint to try again.
- Retrying in a tight loop with no growing wait, turning a brief hiccup into overload caused partly by the retrying itself.
- Adding a growing wait but no randomness, still letting callers that failed together retry together.
- Ignoring a server's own wait hint and retrying on a shorter self-computed schedule anyway.
- Putting credentials in a URL's query parameters instead of a header, since those tend to end up in logs.
- Sending identity information over a plain connection, when such a header is only as safe as that connection.
- Retrying an action with side effects, such as a payment, without checking whether it already took effect.

## Check yourself

1. A script parses a response body as JSON successfully. Does that mean the request succeeded?
2. What is the practical difference between a connect timeout and a read timeout?
3. Why is it risky to make HTTP calls without setting any timeout?
4. Should a script automatically retry a request that got back a not-found error?
5. Should a script automatically retry a request that got back a request-timeout error? Why does that differ from the not-found case?
6. What problem does randomness in a backoff schedule solve that a plain growing wait does not?
7. A response carries a header saying how long to wait before retrying. Should the caller's own backoff override that value?
8. Why must a header carrying proof of identity only ever be sent over an encrypted connection?

<details>
<summary>Answers</summary>

1. No. The status code, not whether the body parses, decides success. A server can return a well-formed JSON body describing an error.
2. A connect timeout bounds the wait for the connection to be established. A read timeout bounds the wait for data once open; a limit on silence between chunks, not a cap on total download time.
3. A call with no limit that never gets a reply can leave the program waiting indefinitely, with no error and no sign anything is wrong.
4. No. A not-found result is a judgment about the request itself, and resending gets the identical result. Retrying only makes sense for failures that might not repeat.
5. Yes. A request-timeout status is a 4xx by number, but it means the server wants a fresh attempt at the same request, not that the request was wrong, so it is retried like a too-many-requests status, not like a not-found or an authentication failure.
6. Randomness spreads retries from many callers that failed together, so they do not all try again at the same moment. A growing wait alone just delays one synchronized wave to a later one.
7. No. The caller should honor an explicit wait hint rather than substitute its own delay, since the server knows better how long its own condition will last.
8. Because such a header treats mere possession of its value as proof of identity; anyone who intercepts it over a plain connection can reuse it as the legitimate caller.

</details>
