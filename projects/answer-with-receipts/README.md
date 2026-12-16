# Answer with receipts

A small retrieval-augmented answering system that refuses to make things up.
It answers questions over a set of invented company policy documents, and
every answer either quotes the exact sentence it came from, with the
document and section number named, or says plainly that it does not have a
confident answer.

This is an original, standalone project. It is not derived from, copied
from, or based on any other repository, lesson, or tutorial. The
documents, questions, and code here were written fresh for this project.

## What it demonstrates

- A toy vector index: documents are split into numbered sections, each
  section turned into a bag-of-words count vector, and a question is
  scored against every section with cosine similarity. This is a stand-in
  for a real embedding model, not one: it only knows which words appear and
  how often, nothing about meaning or synonyms, and the code says so.
- A refusal gate: an answer is only given when the top-scoring section
  clears a fixed similarity threshold (0.30). Below that, the system
  returns "I don't have a confident answer for that" instead of guessing.
- A scripted generator, not a language model: it never writes a word that
  was not already in the retrieved sentence. It picks the one sentence in
  the winning section with the most words in common with the question, and
  assembles the answer as that exact quote plus its citation. It cannot
  paraphrase and cannot invent text beyond what was retrieved.
- Citation down to the section: every confident answer names the document
  title and the section number the quote came from, for example
  "Vacation and Leave Policy, section 1".

## Files

- `policy_documents.py` - ten invented policy documents for a fictional
  company, Harlow Freight, each with several numbered sections.
- `receipts_rag.py` - the retrieval index, the refusal gate, the scripted
  generator, and a demo runner with nine built-in example questions.
- `test_receipts_rag.py` - unittest coverage for citation accuracy, the
  refusal gate at, above, and below the threshold, malformed documents, and
  empty queries.

No API key, no network call, no third-party package. Standard library
only (`math`, `re`, `unittest`).

## How to run it

Run the demo:

```
python3 receipts_rag.py
```

Run the tests:

```
python3 -m unittest test_receipts_rag -v
```

## Sample output

```
Indexed 32 section chunks from 10 documents. Vocabulary size: 293 words.
Similarity threshold: 0.3

[confident]
Q: How many vacation days do full-time employees accrue per year?
top similarity score: 0.828
A: "Full-time employees accrue fifteen vacation days per year, credited at the start of each calendar year." -- Vacation and Leave Policy, section 1

[refusal (out of scope)]
Q: What is the company's policy on pet insurance for employees?
top similarity score: 0.218
A: I don't have a confident answer for that.

[refusal (same topic, different words)]
Q: What's my annual PTO accrual?
top similarity score: 0.236
A: I don't have a confident answer for that.

[borderline just above threshold]
Q: device hire
top similarity score: 0.333
A: "Every employee is issued one laptop and one phone at hire." -- Equipment and Device Policy, section 1

[borderline just below threshold]
Q: device
top similarity score: 0.236
A: I don't have a confident answer for that.
```

The full run covers nine questions: four confident answers with correct
citations, two refusals on out-of-scope questions, one refusal on a question
that is really about vacation accrual (the same topic the system answers
confidently above) but phrased with different words ("PTO accrual" instead
of "vacation days"), and the borderline pair above, which uses the same two
words from the same section, one phrasing scoring just above the threshold
and one phrasing scoring just below it, to show the gate switching on the
exact same source text.

The "same topic, different words" refusal is the project's clearest
demonstration of what a bag-of-words vector cannot do: it has no notion
that "PTO" and "vacation" mean close to the same thing, so a question that
a person would recognize instantly as a rephrasing scores low and gets
refused. A real embedding model, trained to place similar meanings near
each other in vector space regardless of exact wording, would not have
this specific failure.

## Why the refusal gate matters

A bag-of-words vector has no idea what a question means. Two completely
unrelated sentences that happen to share a few common words can still get
a nonzero similarity score. Without a threshold, the system would always
return its best-scoring section, even when that section has nothing to do
with the question, and the scripted generator would quote something
irrelevant with full confidence. The threshold forces the system to admit
when nothing it retrieved is a good match, rather than dressing up a weak
match as an answer.
