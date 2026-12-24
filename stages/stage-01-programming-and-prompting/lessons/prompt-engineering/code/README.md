# Prompt engineering demo code

Stdlib only. No API key, no network call, no real model. `toy_model()` in
`prompt_demo.py` is a plain, deterministic Python function that fakes
"being a language model" through fixed string/regex rules, so the effect
of prompt wording can be shown by running code instead of describing it.

## The task the toy model does

A prompt embeds a list of integers after an `Input:` marker. The toy
model decides whether the count of negative numbers in that list is ODD
or EVEN. The real point isn't the task -- it's that the same function,
given different prompt text, parses the same input differently and
answers differently.

## What changes the toy model's behavior

- **Vague vs. clear instructions.** A vague prompt gives the toy model no
  format to rely on, so it falls back to a brittle parser that only
  understands plain comma-separated integers and silently drops anything
  else (`"-1, 2; -3 4"` becomes just `[-1]`). A clear prompt that says to
  extract every integer regardless of punctuation switches the toy model
  to a reliable parser that finds all four numbers.
- **Zero-shot vs. few-shot.** With no worked examples, a vague prompt
  still fails. Add a couple of `Example: ... -> ODD/EVEN` lines that can
  only be reproduced with the reliable parser, and the toy model copies
  that pattern onto the real input even though the instructions never
  changed -- a scripted analogue of in-context learning. Examples that
  don't actually need the reliable parser carry no such evidence and
  don't help.
- **Show your steps vs. direct answer.** Asking only for a final verdict
  returns a single word. Asking the toy model to show its steps returns
  a line for every number checked, then the verdict -- so a reader can
  see exactly where a wrong run went wrong, without any real reasoning
  happening underneath.

## Run it

```
python3 -B prompt_demo.py
```

Output:

```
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

The true answer for `-1, 2; -3 4` is always EVEN (two negatives). The
vague, zero-shot run gets it wrong; adding clear instructions or few-shot
examples fixes it, and the steps run shows the full working.

## Test it

```
python3 -B -m unittest
```

10 tests, covering the brittle/robust parsers directly and each of the
three prompt-feature effects above.
