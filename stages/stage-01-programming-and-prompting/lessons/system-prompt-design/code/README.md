# System prompt design: worked example

Stdlib only. No API key, no network call, no real language model: `system_prompt_demo.py`
is a tiny scripted "fake model" that reads a system prompt and a user message as plain
strings and answers using a few hand-written keyword rules. It stands in for a real
model's instruction-following so the behavior is fully visible in code that can be read
end to end.

## What it shows

1. **Clean prompt.** A short, single-purpose system prompt ("answer only with the
   current time, in the format HH:MM") is followed correctly.
2. **Broken prompt.** The same fake model is given a long prompt assembled from
   pasted-together blocks: one line says to explain in full, a later line says to keep
   answers under ten words, and the HH:MM rule sits buried in the middle. The fake
   model's parser keeps a single "last instruction" slot and overwrites it with whatever
   instruction-looking line it reads last, no matter what kind of instruction it is. The
   buried format rule gets silently dropped, and the model answers with a generic short
   reply instead of a time.
3. **Fixed prompt.** The same ideas, rewritten into labeled, non-overlapping sections
   (`FORMAT:`, `LENGTH:`, `TONE:`, `NOTE:`). Each label gets its own slot, so a later
   section can no longer erase an earlier section of a different kind, and the model's
   own response logic treats the fixed-format rule as outranking the length preference.
   The output is correct again.
4. **Role and tone as two more axes.** A separate pair of functions, `detect_role` and
   `detect_tone`, scan the system prompt for a role instruction ("a terse technical
   reviewer" vs "a friendly beginner-facing tutor") and a tone instruction ("answer in
   one sentence" vs "answer with a short explanation and an example"). The two axes are
   independent: holding the role fixed and only changing the tone instruction changes
   the answer, and holding the tone fixed and only changing the role instruction also
   changes the answer, through the same kind of plain keyword lookup used above.

## Run it

```
python3 -B system_prompt_demo.py
```

```
Clean short prompt:
  12:00
Long contradictory prompt (pasted blocks):
  Here is a short answer for you.
Same ideas, rewritten as labeled non-overlapping sections:
  12:00
Reviewer role, terse tone:
  Looks correct; no issues found.
Tutor role, explain-with-example tone:
  Yes, that works! Think of it like sorting cards one at a time; for example, picking the smallest remaining card each round.
Reviewer role, explain-with-example tone (role fixed, tone changed):
  The logic is correct because every branch is covered; for example, an empty input falls through to the default case.
Tutor role, terse tone (tone fixed, role changed):
  Yes, that works!
```

## Tests

```
python3 -B -m unittest -v
```

Covers: the clean prompt, the broken prompt losing its buried format rule, the
single-slot tie-break rule in both orders (whichever instruction line is physically
last wins), an empty system prompt falling back to a default answer, the labeled fix
restoring the time-only output, format outranking length even when length is read
later, and that labeled sections give the same result regardless of which section
comes first in the text. Also covers role and tone detection on their own, that a
reviewer-role terse-tone answer is short and plain, that a tutor-role explain-tone
answer is friendly and includes an example, that changing only the tone (role held
fixed) changes the answer, that changing only the role (tone held fixed) changes the
answer, and a neutral prompt with neither instruction falling back to a plain default.
