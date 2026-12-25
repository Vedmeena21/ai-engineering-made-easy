# Prompt caching

Assumes you have read [Context engineering](../../../stage-01-programming-and-prompting/lessons/context-engineering/README.md).

## The idea in a paragraph

Before replying, a model has to process every input token, and the state built for a token depends only on that token and the ones before it. So when a new request opens with exactly the same tokens as an earlier one, a service can reuse the state for that shared opening. This is prompt caching: it cuts the wait before the first output token, and hosted services often charge less for input read this way. What is stored is processed input, not an answer: the model still writes a fresh reply, and in the usual style you still send the full text on every call. Response caching and semantic caching instead return a stored reply.

## How it works

A **prefix** is the opening run of tokens, counted from the start of the input. An **entry** is one saved piece of processed state, stored under a key. A call is a **hit** if it reads something from the cache and a **miss** if it reads nothing.

### One sequence, matched from the start

A service flattens your request into a single token sequence in a fixed order, commonly tool definitions and standing instructions, then the conversation, then the newest input. The order and any hidden text vary.

Matching runs from the first token and stops at the first difference. Unchanged text after an edit does not help, because its state depended on the earlier text.

### Blocks and chained keys

One common design cuts the sequence into fixed-size blocks and names each block with a hash of its own tokens plus the name of the block before it. A name then stands for the whole opening up to that point, so finding one stored name proves everything before it matches too. In that design, only full blocks can be reused. Some servers hold a tree of shared openings instead.

### Minimum, lifetime and eviction

Hosted services set a minimum length. Falling below it is usually silent: no error, only zero cache counts.

Stored state takes scarce memory, so an entry expires or is evicted, often least recently used end first. Reading an entry often renews it. Some services promise a minimum lifetime, others only try their best, and some offer a longer lifetime at a higher write charge.

### Three kinds of input, and where the save points are

With caching on, each input token falls into one of three groups: **read** from the cache, **written** to it, or **plain** input that is neither. Reads cost less than plain input. Writes cost the same as plain input on some services and more on others. Report names vary.

Some services choose what to save. Others let or require you to mark a **breakpoint**: a position that says "cache up to here". A breakpoint decides where an entry is saved, and on some services only saved points can be matched later. Looking for a match may also be limited to a number of earlier save points or content pieces back.

Some also let you store content once and refer to it by name in later calls, so you do not send that text again. The referred text still occupies the context window, and the stored object has its own lifetime and sometimes its own charge for time held.

### Where the entry lives and who may read it

The state sits on particular machines, so a matching request routed elsewhere misses. Sending the same routing key with related calls, where offered, helps them land together. A new entry is also not readable the instant a request is sent, so identical calls fired together can all miss.

Every entry has a scope: a user, an account, a project, an organisation or something wider. A hit is measurably faster, so strangers sharing a cache can probe what others recently sent. A **tenant** is a customer whose data must stay apart from others'. Whoever runs the server can put a tenant id or a **salt** (a secret value) into the block keys. As a caller, you get separation mainly through what the service provides, such as a salt or tenant parameter or an account boundary.

## A small version in code

`code/prompt_cache_demo.py` **simulates the service**. No model or key is needed. It only counts read, written and plain tokens. A token is a whitespace-separated word, time is a fake clock, and every size, delay and rate is **invented**. Units are each token count times its rate, added up. Not money. Run it with `python3 -B prompt_cache_demo.py`.

The run starts by printing its settings. `TTL` and `LONG_TTL` are the short and long lifetimes in fake seconds. `WARMUP` is the delay before a new entry can be read; to warm up is to send a request that saves an entry before you first rely on it.

```text
SIMULATED provider service. Invented units, not any provider's prices.
BLOCK=4 MIN_PREFIX=8 TTL=100 LONG_TTL=1000 WARMUP=3
per token: PLAIN=100 WRITE=130 LONG_WRITE=200 READ=20
```

Inside `block_keys(tenant, tokens)`, the chained keys take only a few lines:

```python
    keys = []
    parent = ""
    full_length = len(tokens) // BLOCK * BLOCK
    for start in range(0, full_length, BLOCK):
        owner = tenant if start == 0 else None
        data = parent + repr((owner, tokens[start:start + BLOCK]))
        parent = hashlib.sha256(data.encode()).hexdigest()
        keys.append(parent)
    return keys
```

Changing the second of nine words changes both keys, although the second block's own words are identical. The `==` lines and column headers in output blocks come from the script:

```text
== chained block keys (first 8 hex digits) ==
first prompt -> ['83093ff2', '95f10b09']
word 2 changed -> ['fe8a2872', '194d7793']
9 tokens give 2 keys (full blocks only); one early change alters both
```

`send` then accounts for one request. It first builds `keys` up to `breakpoint` (by default the end), and if the `cacheable` tokens fall short of the minimum, all input is plain. Otherwise:

```python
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
```

Helpers: `longest_match` (shown below) counts the blocks in the longest usable saved opening, `refresh` renews the entries read, `save` records new ones and `cost_units` applies the rates. By default every full block up to the breakpoint is saved. The `store_only_at_breakpoint` switch saves only the last one, imitating a service where the marker is the save point.

### First call, second call

Token and block numbers start at 0. The first request here holds two tool definitions, standing instructions, four earlier turns and a question. The second changes only the question. The first writes its full blocks and leaves a short tail as plain input; the second reads almost all of them back:

```text
== cold call, then warm ==
call                                      read  written  plain   units
cold call                                    0       64      3    8620
same opening, new question                  60        4      2    1920
```

Below the minimum nothing is cached. Just above it, the two words that do not fill a block stay plain both times:

```text
== minimum prefix and part-blocks ==
call                                      read  written  plain   units
7 tokens (under), first                      0        0      7     700
7 tokens (under), again                      0        0      7     700
10 tokens (over), first                      0        8      2    1240
10 tokens (over), again                      8        0      2     360
```

Next, a 16-token prefix is sent repeatedly. Reading renews the entry, so calls 80 seconds apart keep hitting under a lifetime of 100. A gap of 101 seconds pays the write again:

```text
== lifetime and refresh ==
call                                      read  written  plain   units
t=0 first call                               0       16      0    2080
t=80 80s later                              16        0      0     320
t=160 80s later again                       16        0      0     320
t=261 101s later                             0       16      0    2080
```

Now send it four times, 300 seconds apart. With the short lifetime every call writes and none reads, which costs more than no caching. At this spacing the longer lifetime pays for itself:

```text
== 4 calls, 300s apart ==
no caching        6400
short lifetime    8320
long lifetime     4160
```

### Where the breakpoint sits

Each request here is the same fixed text followed by a `Time:` line that changes on every call. The two "marker" styles use `store_only_at_breakpoint`; the "every block" rows do not.

```text
== breakpoint and changing last line ==
call                                      read  written  plain   units
marker before the time, call 1               0       12      4    1960
marker before the time, call 2              12        0      4     640
marker before the time, call 3              12        0      4     640
marker at the end, call 1                    0       16      0    2080
marker at the end, call 2                    0       16      0    2080
marker at the end, call 3                    0       16      0    2080
every block, save to end, call 1             0       16      0    2080
every block, save to end, call 2            12        4      0     760
every block, save to end, call 3            12        4      0     760
```

With the marker before the time, later calls read the fixed part's full blocks. With it at the end and only that point saved, no call reads. Saving every full block rescues most of it.

### How far back the search goes

With a bounded look-back, the server checks only the last few block boundaries. In the demo the optional `lookback` argument sets how many, counting the end or breakpoint as the first:

```python
        lowest = 0
        if self.lookback is not None:
            lowest = max(len(keys) - self.lookback, 0)
        for count in range(len(keys), lowest, -1):
            if self.is_live(keys[count - 1]):
                return count
        return 0
```

Here 16 saved tokens are resent with new blocks after them:

```text
== bounded look-back (16 tokens saved first) ==
call                                      read  written  plain   units
adds 2 blocks, look-back 3                  16        8      0    1360
adds 5 blocks, look-back 3                   0       36      0    4680
adds 5 blocks, no limit                     16       20      0    2920
```

Nothing earlier changed. The middle one misses because all three boundaries checked fall inside the new material. Here one large addition is enough. Real services that limit the search count content pieces, messages or breakpoints, not fixed-size tokens, so many separate pieces are the usual cause. Where several breakpoints are allowed, one near the old end helps; the demo allows only one.

### What breaks reuse

Each changed request below is sent after the original has become readable. `first_divergence` finds where the two part, and the arrow shows the old token, then the new one:

```text
== invalidators (second call, after warm-up) ==
time at the front, t=0 then t=3: read 0 of 69
    token 1 (block 0): '0' -> '3'; at most 0 tokens reusable
two tools swapped: read 0 of 67
    token 1 (block 0): '"find' -> '"store'; at most 0 tokens reusable
JSON key order, unsorted: read 0 of 67
    token 0 (block 0): '{"name":' -> '{"description":'; at most 0 tokens reusable
JSON key order, sorted: read 64 of 67
    no change to the first 67 tokens; 0 added
early turn edited: read 32 of 67
    token 35 (block 8): 'twelve' -> 'thirteen'; at most 32 tokens reusable
late turn edited: read 56 of 67
    token 59 (block 14): 'ten' -> 'five'; at most 56 tokens reusable
turn appended instead: read 64 of 73
    no change to the first 67 tokens; 6 added
```

The first three lose everything, though a reader would call the content nearly the same. Sorting keys fixes the third. An early edit keeps less than a late one, and appending keeps every full block already there.

A late edit reuses something only if a full block or saved point precedes it and the entry is alive.

### Tenants and simultaneous calls

A second tenant sending the very same words reads nothing:

```text
== per-tenant scope ==
call                                      read  written  plain   units
tenant acme, first                           0       16      0    2080
tenant globex, same prompt                   0       16      0    2080
tenant acme again                           16        0      0     320
```

Five calls with the 16-token prefix arriving together on an empty cache all pay the write. The alternative is one call, a short wait, then the other four. The end of the first run and the start of the second:

```text
call 5                                       0       16      0    2080
total units: 10400

== 1 call, wait, then 4 ==
call                                      read  written  plain   units
call 1                                       0       16      0    2080
call 2                                      16        0      0     320
```

Later calls repeat call 2, for 3360 units in all against 10400.

On a real service, the equivalent is to send one request, wait until its first response begins, or longer where entries take time to build, then send the rest. Some services offer a feature that loads the cache ahead of real requests. Neither guarantees a hit.

### When it pays

Here a **use** is one request that includes the prefix, counting the first, which writes it. With later reads inside the lifetime, `break_even(write_rate)` compares one write plus reads with paying plain every time:

```python
    uses = 1
    while write_rate + (uses - 1) * READ >= uses * PLAIN:
        uses += 1
    return uses
```

```text
== break-even (16-token prefix) ==
uses needed, short lifetime: 2
uses needed, long lifetime:  3
uses    no cache   short    long
1           1600    2080    3200
2           3200    2400    3520
3           4800    2720    3840
4           6400    3040    4160
5           8000    3360    4480
```

A prefix used once is a loss whenever writes carry a premium. The sum leaves out charges for storage over time, which some explicit caches have. New input and output are still paid in full.

For a real system, use current rates, then measure. Log the counts on every call and work out the share of input read from cache: read / (read + written + plain). A service's "input" field may hold only the plain part, so you may need to add the cached counts to it. Compare cost and time to first token with caching on and off.

The demo leaves out routing, memory eviction, storage charges, stored-by-name content, several breakpoints, hidden tokens and reply quality.

## Where it goes wrong

- A current time, request id or user name sits near the start.
- Tool definitions are added, removed, reordered or reworded mid-session. They sit near the front. Keep the list fixed and, where the service allows, restrict which tools may be called without changing the prefix.
- The code that turns your data into text does not give identical output each time: key order or whitespace shifts between calls.
- Related calls are routed to different machines. Pass a routing key where one is offered.
- One turn adds as many pieces as the service searches back, or more, so the next call misses although nothing earlier changed.
- Earlier turns are pruned or summarised, which costs a rebuild from the first change.
- The model, or a setting rendered into the prompt, changes.
- A breakpoint is placed after content that changes every call.
- The prompt is too short or calls too far apart, and nobody reads the usage fields.
- Many copies start at once on a cold cache.
- Caching is assumed to free context window room. Cached tokens still fill it.
- Per-user or sensitive text is mixed into a widely shared opening. Put it after the shared part.
- Many cache reads are taken to mean savings, ignoring what repeated writes cost.

## Check yourself

1. What exactly is reused on a cache hit?
2. Why does changing one early word lose the unchanged text after it?
3. A prompt starts with the current time. What happens, and what is the fix?
4. Twenty identical requests are sent at once to a cold cache. Why might none hit, and what should you do?
5. When can caching cost more than not caching?
6. Why should two customers not share one cache without thought?
7. Caching is on but the read count stays at zero. Name three possible causes.
8. A breakpoint sits at the very end of a request whose last line changes every time. Only breakpoints are saved, and the changing line falls inside the saved blocks. What do the usage counts show?

<details>
<summary>Answers</summary>

1. The model's computed state for an identical opening run of tokens. No reply is reused.
2. The state for each later token depends on everything before it. In a chained design, every block name from the change onward differs.
3. Each call differs near the start, so little or nothing is reused. Move the time after the stable content, and after the breakpoint if you set one.
4. No entry is readable yet. Send one, wait until its response begins (longer if entries build slowly), then send the others.
5. When writes carry a premium and the entry is read too few times before it expires.
6. A faster reply can reveal that someone else already sent that opening. Separate them by tenant, salt or account boundary.
7. Any three of: below the minimum, changing early content, unstable ordering, expiry, routing, a different model or scope, a look-back limit.
8. A write on every call and no reads, because the only saved entry includes the changing line, and the next request does not contain that text.

</details>
