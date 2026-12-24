## The idea in a paragraph

A model only sees the tokens placed in front of it for that one call. It does not remember a fact from an hour ago unless that fact is still sitting in the text it is given, and it does not know something true about the world unless that was written into its instructions, pulled from a document, or returned by a tool. Context engineering is the ongoing work of deciding, at every step of a task, exactly which tokens should be in front of the model and in what order. It is a repeated job, since the right mix changes step to step, and getting it wrong makes the model's answers worse even though the model itself has not changed.

## How it works

### What actually fills a context window

A context window is the full stretch of text a model reads for one call, rarely just the question someone typed. A call can carry standing instructions, the current request, history, memory, retrieved material, tool results, and output-format instructions, all competing for the same fixed token budget. Most are optional: a well-run system includes only the slice of each that helps right now.

### The window has a hard limit, and a softer one before it

Every model has a fixed cap on tokens per call. Go past it and the call fails outright, a loud, visible failure. A quieter problem sits well inside that limit: a model's ability to use what is in its context gets worse as the context grows, even with the needed fact in plain view and nothing truncated. This loss of usable attention, before the stated limit, is sometimes called context rot, since the model weighs every piece of text against every other, so a longer context gives it more to sort through, not more room to reason for free. Choosing matters more as the window grows, because nothing errors out when it goes wrong; the answer just gets quietly worse.

### Position inside the window matters too, not just volume

Volume is not the only thing that decides whether a model actually uses a fact in its context; where that fact sits matters on its own, apart from how much text surrounds it. Models tend to make better use of material placed near the start of a context or right near the end, close to the question, and worse use of the same material sitting somewhere in the middle of a long stretch. This differs from context rot: rot is about a call getting harder to use as total length grows, while this is about some positions in a context of any given length being read more carefully than others. A long document with the one fact that matters buried in its middle paragraphs can go badly even when it comfortably fits the window and nothing else competes for attention. The lever this gives: the most load-bearing instruction or fact is safer placed at the very front or very end than left to wherever it landed.

### Deciding what a step actually sees

A handful of moves recur across most discussions of managing what a model sees, usually combined rather than forming a fixed set unique to this lesson. Shrinking material that has grown large, such as collapsing a long back-and-forth into a running summary, is one. Pulling in only the right slice of stored material at the moment it is needed, instead of keeping everything that might someday matter in the window the whole time, is another. Anything not needed yet can simply be parked outside the window until it is, and a job too large for one context can be split so each part works in its own smaller context, with only a short result handed back to whatever coordinates the pieces.

None of this is free: a parked fact can fail to be found again when it is needed, the wrong slice can mislead instead of help, shrinking throws detail away, and splitting adds the cost of coordinating the pieces back together. Context engineering is choosing whichever combination fits the task, not reaching for all of them out of habit.

### Context also costs money and time, not only accuracy

Curation is not only about keeping a model's judgment sharp. Every token in a context has to be sent, processed and paid for, so material padded in without helping also makes the call slower and more expensive, independent of whether it confuses the model. This matters more once a system reuses context across repeated calls instead of resending the whole thing over again each time, since reuse generally pays off only while the earlier part of the context stays identical, token for token, to what was sent before. Edit something near the front of a long, reused context and the material that follows typically has to be treated as new again, even though most of it did not change, so an edit placed early can cost far more than the same edit near the end. A system that keeps stable material first and puts whatever changes often toward the end avoids paying that reprocessing cost on every call.

### How this is different from prompt engineering

Prompt engineering treats the problem as wording: given a fixed situation, what phrasing gets the best response, polishing a static block of text for one exchange. Context engineering treats wording as one ingredient inside a bigger, moving target: what should even be present, and does that change step to step. A system doing context engineering runs logic before any text is sent to decide what this call should contain; one doing only prompt engineering has a template fixed no matter what the moment needs. Good wording still matters, but becomes a smaller piece nested inside the larger job.

### What goes wrong when the mix is off

A few failures recur: a made-up detail entering the context gets treated as settled fact downstream, sheer bulk crowds out judgment, irrelevant material still gets weighed since a model cannot skip over it, and two pieces of context can flatly disagree with no built-in way to know which to trust. A bigger window makes all of this cheaper to trigger.

## A small version in code

This stand-in for a model is small enough to run in a few lines, so the mechanics above are visible without any real model call, using only Python's built-in tools: no network, no key, no installed package. Given a block of text and a question, it splits the text into sentences and returns the one that shares the most words with the question.

```python
def score(sentence, question_words):
    """Count how many question words also appear in the sentence."""
    return len(set(normalize(sentence)) & question_words)


def fake_model_answer(context, question):
    """Return the sentence in context with the highest word overlap with
    the question. Ties keep the earliest sentence found. This is the
    whole "model": no understanding, just a word-overlap vote.
    """
    question_words = set(normalize(question))
    sentences = split_sentences(context)
    if not sentences:
        return None
    best, best_score = sentences[0], score(sentences[0], question_words)
    for s in sentences[1:]:
        s_score = score(s, question_words)
        if s_score > best_score:
            best, best_score = s, s_score
    return best
```

There is no understanding here, only counting, which makes the effect of what is placed in the context visible on its own.

The setup is a short answer key about a made-up cafe, one sentence per topic, plus a second sentence stating a different, more recent value for the same topic as the first:

```python
FACTS = {
    "hours": "The cafe's hours are 8am to 6pm on weekdays.",
    "returns": "Returns are accepted within 30 days with a receipt.",
    "address": "The cafe is located at 12 Market Street.",
    "parking": "Parking is available in the lot behind the cafe.",
    "wifi": "The wifi password is posted next to the register.",
}

# A later, conflicting statement about the same topic ("hours").
CONFLICTING_HOURS = "The cafe's hours are now 7am to 5pm, updated this month."
```

A small generator produces filler sentences from an unrelated word list, mixed with a couple of words that also appear in the question, since real unrelated context sometimes overlaps a question by accident:

```python
def make_filler_sentence(rng, bias_words):
    """Build one unrelated filler sentence, mixing in a couple of the
    given words so some filler accidentally overlaps the question, the
    way real unrelated context sometimes does.
    """
    words = rng.sample(FILLER_WORDS, 4) + rng.sample(bias_words, 2)
    rng.shuffle(words)
    sentence = " ".join(words)
    return sentence[0].upper() + sentence[1:] + "."
```

The script asks "what time does the cafe open" against the true hours sentence plus a growing amount of filler. Here is what an actual run prints:

```text
=== context rot: growing filler ===
question: what time does the cafe open
true fact: The cafe's hours are 8am to 6pm on weekdays.
filler=   0  correct=True  answer=The cafe's hours are 8am to 6pm on weekdays.
filler=  10  correct=True  answer=The cafe's hours are 8am to 6pm on weekdays.
filler=  50  correct=False  answer=Music time traffic open window river.
filler= 200  correct=False  answer=Music time traffic open window river.
```

With no filler, and still with ten filler sentences added, the true sentence keeps winning: at that amount, no filler sentence has happened to pick up enough of the question's words by chance to outscore it. By fifty filler sentences, one has, and the wrong sentence keeps winning at two hundred too, since the scoring only cares which sentence scores highest, not how much filler surrounds it. Nothing was removed and nothing changed about the true fact itself; it simply stopped being the best-scoring line once enough competing text had piled up around it.

The second part appends the conflicting, more recent sentence right after the true one, with no filler at all:

```text
=== context clash: a conflicting fact appended later ===
stand-in answer (highest word overlap): The cafe's hours are 8am to 6pm on weekdays.
note: both sentences share words with the question, so overlap
alone cannot tell which of the two is the current one.
```

It is worth being exact here, since it is easy to misread this as the stand-in "getting it right." Both sentences share exactly one word with the question, so the two candidates tie on score, and the tie-break rule keeps whichever was found first: the older, true-at-the-time one. That is not the stand-in judging which fact is current; it is a tie resolved by position, closer to luck, and the winner could just as easily flip if the sentence order were swapped. Word overlap gives no way to tell which of two conflicting statements to trust, and a tie landing on the right answer once is not evidence the method solved the problem.

The fix is small: before scoring, keep only the sentences that mention the specific topic the question is about, and among those keep only the last one written.

```python
def select_relevant(context, topic_word):
    """Keep only sentences that mention the topic word, as a whole word.
    Everything else is dropped before it reaches scoring at all.
    """
    kept = [s for s in split_sentences(context) if topic_word in normalize(s)]
    return " ".join(kept)


def compress_latest(context, topic_word):
    """Walk the sentences that mention the topic word, in the order they
    appear, and keep only the last one. Models a dict that always holds
    the latest value for a key instead of an ever-growing list.
    """
    last = None
    for s in split_sentences(context):
        if topic_word in normalize(s):
            last = s
    return last
```

Running the same setup through this filter before scoring gives a stable answer no matter how much filler is added:

```text
=== fix: select by topic, then compress to the latest value ===
filler=   0  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
filler=  10  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
filler=  50  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
filler= 200  select+compress answer=The cafe's hours are now 7am to 5pm, updated this month.
```

The filler never gets a chance to compete, filtered out before scoring runs at all. The stale hours sentence is filtered out too, not because the fix understood which one was newer, but because it keeps only the last matching sentence by position, and the conflicting sentence happens to be written later. That is a narrow fix: it depends on knowing the right topic word and on the newer fact genuinely coming later in the text. A real system still has to find the right topic for an arbitrary question, and position is usually not a reliable signal for which statement is current.

## Where it goes wrong

- Assuming a bigger window means less need to choose what goes into it. The opposite is true: curation matters more as the window grows, because the failure is silent, not an error.
- Treating "context" as if it only meant the words someone typed, rather than instructions, history, retrieved text, memory and tool output together, all competing for the same space.
- Adding more tools or documents on the assumption that extra options can only help, when unneeded options make the model's choice harder simply by being there to weigh.
- Trusting a long, accumulating conversation as a clean record of truth, when it also accumulates anything that already went wrong, and a model leans on what is already in its context rather than questioning it.
- Letting two conflicting statements sit in the same context without a rule for which one wins. Overlap, recency, or "the longer one" are not reliable ways to resolve a contradiction.
- Fixing a narrow demonstration and assuming it generalizes: a select-and-compress step that works only because the right topic word and ordering were known in advance.
- Treating context engineering as separate from, and later than, writing a good prompt, rather than the larger job prompt wording sits inside of.
- Assuming that as long as a fact fits in the window, where it sits does not matter, when material in the middle of a long stretch is read less reliably than the same material near the start or end.
- Ignoring that context has a running cost in money and time, and that editing near the front of a long, reused context can force an expensive reprocessing of everything after it.

## Check yourself

1. Besides the current request, name three kinds of material that can fill a context window.
2. What is context rot, and why is it harder to notice than hitting the token limit?
3. In the filler-growing demo, why does the true fact eventually stop winning even though it is never removed?
4. In the conflicting-fact run, why is the stand-in returning the true-at-the-time sentence not the same as correctly judging which fact is current?
5. Name several common ways to decide what a step's context should include, and one cost of each.
6. Why can more available tools make an agent perform worse, even with a correct tool among them?
7. How does context engineering differ from prompt engineering?
8. Besides volume, what other property of a fact's position affects whether a model uses it, and why can editing near the front of a long, reused context cost more than editing near the end?

<details>
<summary>Answers</summary>

1. Any three of: standing instructions, conversation history, longer-lived memory, retrieved material, tool results, output-format instructions.
2. The gradual loss of ability to use what is already in context as it grows, before the token limit. Harder to notice because hitting the limit is a loud failure; this just makes answers quietly worse.
3. A filler sentence ends up sharing more words with the question than the true fact does, outscoring it even though it is still sitting unchanged in the text.
4. The two sentences tied on score, and the tie-break rule kept the earlier one: position deciding, not the stand-in recognizing which fact was current.
5. Any of: parking information until needed (may not be found again); pulling in the right slice at the right time (risks the wrong slice); shrinking what has grown large (loses detail); splitting work into separate contexts (adds coordination overhead). These recur across most discussions of the topic rather than being a fixed set unique to this lesson.
6. A model weighs everything in its context, including tools it will not use, so more options raise the chance it picks the wrong one.
7. Prompt engineering optimizes the wording of a fixed text for one exchange. Context engineering decides, at every step, what material should be present before any wording is applied.
8. Position: models use material near the start or end better than material buried in the middle. Reuse across calls only avoids reprocessing while the earlier part stays identical to what was sent before, so an edit near the front forces everything after it to be reprocessed, while the same edit near the end leaves most of the context untouched.

</details>
