"""Toy demo of context rot and a select/compress fix.

Standard library only, no network, no API key. A fake "model" answers a
question by picking the sentence in its context with the most word overlap
with the question. This is a crude stand-in for a real model paying
attention to everything it is shown; it has no judgment beyond counting
shared words, which is the point: it shows the mechanical effect of what is
placed in front of it, not a real model's reasoning.
"""

import random
import string

# A small answer key: short facts about a fictional cafe, keyed by topic.
FACTS = {
    "hours": "The cafe's hours are 8am to 6pm on weekdays.",
    "returns": "Returns are accepted within 30 days with a receipt.",
    "address": "The cafe is located at 12 Market Street.",
    "parking": "Parking is available in the lot behind the cafe.",
    "wifi": "The wifi password is posted next to the register.",
}

# A later, conflicting statement about the same topic ("hours").
CONFLICTING_HOURS = "The cafe's hours are now 7am to 5pm, updated this month."

FILLER_WORDS = [
    "weather", "traffic", "music", "coffee", "news", "sports", "garden",
    "bicycle", "mountain", "river", "cloud", "lamp", "chair", "window",
    "paper", "pencil", "clock", "forest",
]


def normalize(text):
    """Lowercase and strip punctuation, return a list of words."""
    text = text.lower()
    for ch in string.punctuation:
        text = text.replace(ch, "")
    return text.split()


def split_sentences(context):
    """Split a context blob into sentences on '.' boundaries."""
    parts = [p.strip() for p in context.split(".")]
    return [p + "." for p in parts if p]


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


def make_filler_sentence(rng, bias_words):
    """Build one unrelated filler sentence, mixing in a couple of words
    drawn from a larger pool of candidates so each filler sentence only
    has a CHANCE of overlapping the question, the way real unrelated
    context sometimes does and sometimes does not. `bias_words` must hold
    more words than are drawn per sentence, or every sentence would pick
    up the same overlap every time.
    """
    words = rng.sample(FILLER_WORDS, 4) + rng.sample(bias_words, 2)
    rng.shuffle(words)
    sentence = " ".join(words)
    return sentence[0].upper() + sentence[1:] + "."


def build_filler_context(count, bias_words, seed=1):
    """Build a context string with `count` filler sentences."""
    rng = random.Random(seed)
    return " ".join(make_filler_sentence(rng, bias_words) for _ in range(count))


# --- the select + compress fix ---------------------------------------------
# A real system would classify the question to a topic key with a lookup or
# a router; here the question is known to be about "hours", so that word is
# used directly as the selection key.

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


if __name__ == "__main__":
    question = "what time does the cafe open"
    true_fact = FACTS["hours"]
    topic_word = "hours"

    print("=== context rot: growing filler ===")
    print("question:", question)
    print("true fact:", true_fact)
    bias_words = ["time", "open", "price", "early", "late", "receipt"]
    for n in (0, 10, 50, 200):
        filler = build_filler_context(n, bias_words=bias_words)
        context = true_fact + " " + filler
        answer = fake_model_answer(context, question)
        print(f"filler={n:>4}  correct={answer == true_fact}  answer={answer}")

    print()
    print("=== context clash: a conflicting fact appended later ===")
    context = true_fact + " " + CONFLICTING_HOURS
    answer = fake_model_answer(context, question)
    print("stand-in answer (highest word overlap):", answer)
    print("note: both sentences share words with the question, so overlap")
    print("alone cannot tell which of the two is the current one.")

    print()
    print("=== fix: select by topic, then compress to the latest value ===")
    for n in (0, 10, 50, 200):
        filler = build_filler_context(n, bias_words=bias_words)
        full_context = true_fact + " " + filler + " " + CONFLICTING_HOURS
        narrowed = select_relevant(full_context, topic_word)
        latest = compress_latest(narrowed, topic_word)
        answer = fake_model_answer(latest, question)
        print(f"filler={n:>4}  select+compress answer={answer}")
