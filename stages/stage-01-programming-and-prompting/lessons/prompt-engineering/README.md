# Prompt engineering

If this is your first lesson in this stage, welcome. This assumes ordinary Python (functions, loops, strings) but no prior call to a language model's API, and no API key is needed here. The goal is a mental model of why the text you hand a model changes what comes back, using code you can run yourself, so that once you do call a real model, you already know what to try first.

## The idea in a paragraph

A prompt is the text you give a language model before it produces anything: instructions, a question, background material, maybe a worked example. Prompt engineering is shaping that text so the output matches what you wanted, without changing anything about the model itself. Nothing about the model's weights moves between one prompt and the next; it is the same next-token predictor whether your prompt is sloppy or careful. Only the conditioning text changes, and that changes what the model treats as a likely continuation, so the same model can look sharp on one version of a prompt and useless on the exact same task worded differently.

It is not training, and not a fixed recipe: you are choosing words outside the model, not adjusting numbers inside it, and because output is not perfectly repeatable run to run, working with prompts is closer to an experiment than a formula: write a version, check it, change one thing, run again. There is also a boundary: prompt engineering only fixes problems reachable through the prompt. If a model genuinely cannot do a task, no phrasing fixes that; it earns its keep where the model can do the task but, by default, does not, because the request under-specified what "done" looks like.

## How it works

### The pieces a prompt is built from

Not every prompt needs every piece, but the more specific a task gets, the more of these you tend to reach for:

- **Instructions.** What you want, spelled out as you would to someone with none of the context in your head.
- **Role framing.** A short line on who the model is acting as, nudging tone and the kind of answer it gives.
- **Examples.** Input/output pairs showing a correct answer: zero is zero-shot, one is one-shot, more is few-shot.
- **Context or data.** The material the question is about: a document, a record, a snippet of code.
- **A nudge to reason first.** An instruction to work through the problem in stages before the final answer, commonly called chain-of-thought.
- **Delimiters.** Consistent markers separating one kind of content from another.
- **An output format.** The exact shape the answer must take: one word, a short list, plain prose.

Each exists for a reason, covered below: structure keeps parts of a prompt from bleeding together, format exists because a model left alone picks whatever shape its training suggests, and examples and reasoning nudges exist because plain instructions often leave room for many almost-right answers.

### Why wording changes the output

The model reads your whole prompt as one sequence; it does not inherently know which part is instruction and which is data except insofar as ordering and markers tell it so. It predicts the next token, then the next, conditioned on everything before it. Because it is predicting "what text plausibly continues this," it matches your prompt against the huge range of similar text it absorbed in training. A vague prompt matches an enormous, varied slice of that range, so the response lands somewhere generic; concrete instructions, an example, or a named role shrink the set of plausible continuations toward text that follows prompts shaped like yours.

Examples work the same way, more concretely: each worked example is itself conditioning text, so by the time the model reaches your real input, it is predicting what follows instructions plus a few demonstrations, a narrower target than bare instructions alone. This pattern-matching, with no weight changing, is usually called in-context learning.

A reasoning nudge changes what the model writes before the final answer: it writes intermediate steps first, then answers conditioned on both the prompt and that text, which tends to catch mistakes a single leap would have made, since each step only needs to follow the one before rather than the whole problem being solved at once.

### Clarity, as the baseline

Before reaching for examples or reasoning nudges, get the plain instruction right, since nothing else compensates for a genuinely vague one. State what you want including the parts a person would infer but a model might not: desired length, level of detail, what counts as finished. A rough test: if a colleague with none of your context would be confused reading your prompt cold, the model probably will be too.

### Examples and the pattern they establish

What a model locks onto is the pattern examples establish, not merely whether each label is correct: the input shape and output format steer it strongly, and it will often keep following that shape past an occasional wrong label, as long as the general structure stays intact. Consistent separators, order, and labeling help reproduce that shape on the real input; mixing conventions muddies it, and near-identical examples teach a narrow pattern tied to an incidental feature rather than the task. There is also a ceiling past which extra examples crowd the context window without buying much reliability.

Few-shot prompting has a real limit, though: on a task needing several dependent reasoning steps, piling on more pairs tends to plateau, since examples show the shape of a correct answer, not how to get there. That gap is what reasoning nudges close.

### Reasoning nudges, role framing, delimiters, and format

Two ways to get a model to show reasoning are easy to conflate: worked examples can include the reasoning steps themselves, so the model imitates reasoning-then-answering, or you can skip examples and simply ask it to reason before answering, cheaper to set up and still able to produce a large jump in reliability on problems that fail when answered directly. One caution: a model's visible reasoning is a generated trace, not a guarantee, and should be treated as something to check.

A short line on who the model is for this exchange, such as a careful editor or a patient tutor for beginners, shifts tone and scope, usually from one sentence, by narrowing plausible continuations toward text that sounds like that role. It is cheap, composes with everything else, and (unlike the parsing changes below) has no toy-model demo here, since string-matching has nothing to show for a shift in tone.

As a prompt grows more parts, the risk of the model misreading where one ends and the next begins grows too. Delimiters reduce that risk: consistent markers around each kind of content, picked once and kept throughout. The same logic applies to output: left alone, a model picks whatever shape its training suggests is typical, which might be a long explanation when you wanted one word. A positive target lands better than a negative one: "three short bullet points" gives something concrete to aim for, while "don't write a long answer" only rules something out. Showing the format through an example is often stronger still.

### Checking an answer more than once

The note above that output isn't perfectly repeatable points to a real technique: self-consistency. Run a costly reasoning prompt more than once, independently, and compare the answers instead of trusting the first one back. Agreement across runs is evidence worth trusting, since independent runs converging is less likely by chance than one confident run; disagreement flags a question worth checking by hand. This costs extra calls, so it is reserved for answers where being wrong matters.

### A note this lesson skips over: message roles

Everything above, and the toy model below, treats a prompt as one undifferentiated block, with no split between instructions and input beyond the order you impose. A real chat API differs: a conversation splits into messages with different roles, typically a system or developer message holding standing instructions and one or more user messages holding the actual request, kept apart rather than merged into one string. That split is covered properly in a later lesson; the ideas here still apply, just inside each message.

## A small version in code

None of the mechanics above need a real model. The code in this lesson's `code/` folder builds a tiny, deterministic stand-in for one: `toy_model()` is a plain Python function, no network call, no API key, that changes its own behavior based on features of the prompt text, with no language understanding underneath.

The task is small on purpose: a prompt embeds a list of integers after an `Input:` marker, and the job is to say whether the count of negative numbers is ODD or EVEN. The task does not matter; what matters is that the same function, fed different prompt text, parses and answers differently:

```python
def _naive_numbers(text):
    """Brittle parser: only understands plain comma-separated integers.
    Stands in for a model with no pattern to imitate and no explicit
    format instruction, falling back to the crudest default reading."""
    out = []
    for token in text.split(","):
        token = token.strip()
        try:
            out.append(int(token))
        except ValueError:
            pass  # anything that isn't a clean comma-separated int is dropped
    return out


def _robust_numbers(text):
    """Reliable parser: pulls every integer out of the text regardless of
    which punctuation separates them. Stands in for what a clear prompt,
    or a pattern copied from few-shot examples, lets the model do."""
    return [int(n) for n in re.findall(r"-?\d+", text)]
```

Worth stating plainly, not only in the docstrings above: a real model doesn't scan for literal trigger phrases the way these checks do; it responds to the overall statistical pattern the prompt sets up. The checks below make that mechanism visible, not a claim about how an actual model reads text.

`toy_model()` picks between these parsers based on what it finds in the prompt: whether the instructions explicitly ask for extracting every integer regardless of punctuation, or whether any worked examples can only be reproduced by the robust parser. Absent either signal, it falls back to the brittle one:

```python
def toy_model(prompt):
    """Deterministic rule-based stand-in for a language model. Reads
    features of the prompt text -- clarity of the format instructions,
    presence of worked examples, a request to show steps -- and changes
    its own parsing and output behavior accordingly. No real language
    understanding happens here; every decision is a fixed string rule."""
    examples = EXAMPLE_LINE.findall(prompt)
    input_match = INPUT_LINE.search(prompt)
    input_text = input_match.group(1).strip() if input_match else prompt

    is_clear = bool(CLEAR_HINTS.search(prompt))
    wants_steps = bool(STEPS_HINTS.search(prompt))
    few_shot_helps = bool(examples) and _examples_teach_robust_pattern(examples)

    if is_clear or few_shot_helps:
        numbers = _robust_numbers(input_text)
    else:
        numbers = _naive_numbers(input_text)

    negatives, parity = _parity(numbers)

    if not wants_steps:
        return parity

    steps = []
    for i, n in enumerate(numbers, 1):
        sign = "negative" if n < 0 else "non-negative"
        steps.append(f"{i}: {n} is {sign}")
    steps.append(f"negative count = {len(negatives)} -> {parity}")
    return "\n".join(steps)
```

The four prompts the script runs differ only in wording, never in the underlying input `-1, 2; -3 4`, which has two negatives and is always truly EVEN:

```python
    vague_zero_shot = "Check the numbers below and tell me the answer.\nInput: -1, 2; -3 4"
    clear_zero_shot = (
        "Count the negative numbers below. Extract every integer, regardless of "
        "punctuation. Answer with exactly one word: ODD or EVEN.\n"
        "Input: -1, 2; -3 4"
    )
    vague_few_shot = (
        "Check the numbers below and tell me the answer.\n"
        "Example: 1; -2, 3 -> ODD\n"
        "Example: -5, -6; 7 -> EVEN\n"
        "Input: -1, 2; -3 4"
    )
    clear_with_steps = (
        "Count the negative numbers below. Extract every integer, regardless of "
        "punctuation. Show your steps, then give the final verdict.\n"
        "Input: -1, 2; -3 4"
    )
```

Running `python3 -B prompt_demo.py` prints:

```text
vague, zero-shot  -> 'ODD'
clear, zero-shot  -> 'EVEN'
vague, few-shot   -> 'EVEN'
clear, show steps ->
1: -1 is negative
2: 2 is non-negative
3: -3 is negative
4: 4 is non-negative
negative count = 2 -> EVEN
```

The vague, zero-shot prompt gets the wrong answer: the brittle parser splits only on commas, so the semicolon in `-3 4` trips it up and drops a number it needed. The clear instruction fixes it with no examples at all, by switching the toy model to its reliable parser. Two worked examples instead fix the same vague instruction without touching its wording: those examples only come out right under the robust parser, so the toy model copies that pattern onto the real input. Neither path changed what was being asked, only how; in a real model the mechanism is the same, phrasing and examples both narrowing what a good answer should look like before the model commits to one.

The fourth run shows what asking for steps buys you: the verdict is still EVEN, but the output gives something to check line by line. On a messier input, that trace is where you would spot a parsing mistake a bare word would hide. Nothing about the toy model's internals changed; only the prompt text did.

Try changing one piece of a prompt string yourself: swap the numbers, drop an example, or weaken the clear instruction while keeping the examples. Watching the answer flip, or not, is a smaller version of the loop you will use once prompting a real model. A plain way to judge whether an edit helped: keep a small, fixed set of test inputs, run every prompt version against them, and check whether the edit fixes the cases it targeted without breaking ones that already worked.

## Where it goes wrong

- **Treating an instruction as obvious because the task feels obvious to you.** The model only has the text on the page, not the context in your head.
- **Assuming more examples always helps.** Near-duplicate examples latch onto an incidental feature rather than the task, and each one eats context-window space.
- **Expecting examples alone to fix a reasoning failure.** Several dependent steps plateau on more pairs with no shown reasoning; the fix is a reasoning nudge, not more examples.
- **Inconsistent formatting across your own examples.** Changing the separator, order, or labeling muddies the pattern few-shot prompting depends on.
- **Only ever saying what not to do.** A purely negative instruction leaves the space of acceptable answers wide open.
- **Mixing structural conventions inside one prompt.** It becomes harder to tell instruction from example from data.
- **Mistaking a visible reasoning trace for a guarantee of correctness.** Shown reasoning is generated text, not a verified account of how the answer was reached.
- **Assuming one phrasing carries over unchanged to a different model.** What counts as clear enough is worth re-checking.

## Check yourself

1. Why doesn't prompt engineering change what a model is capable of doing?
2. What distinguishes zero-shot prompting from one-shot and from few-shot prompting?
3. In the toy model demo, two different changes both turn the wrong answer right without changing the input. What are they, and why does each work?
4. What kind of task tends to make few-shot prompting alone plateau, and what is usually reached for instead?
5. Why does the risk of the model misreading your prompt's structure grow as a prompt gets more distinct parts, and what reduces that risk?
6. Why does "respond in short, flowing sentences" tend to work better than "do not write a long answer"?
7. If a model shows its reasoning steps before a final answer, does that guarantee the answer is correct? Why or why not?
8. The toy model's "show your steps" output did not change the final verdict in this lesson's example. What would that trace still be useful for on a different input?

<details>
<summary>Answers</summary>

1. It only changes the conditioning text the model predicts from; the weights, and so the capabilities, stay the same between prompts.
2. The number of worked examples before the real input: zero, one, or more than one.
3. A clear instruction about extracting every integer regardless of punctuation, and separately two examples only reproducible by the robust parser; the first switches the parsing rule directly, the second works because the toy model copies the examples' pattern.
4. Tasks needing several dependent reasoning steps; a reasoning nudge, via examples or a short instruction, is usually reached for instead.
5. More parts give more chances to misjudge where one ends and the next begins; consistent delimiters reduce that risk.
6. The first gives a concrete, positive target; the second only rules something out.
7. No. Shown reasoning is generated text, not a verified account of how the answer was reached, and can look thorough while still being wrong.
8. On a messier input it would show which numbers were extracted and why, letting you spot a parsing mistake instead of a bare wrong answer.

</details>
