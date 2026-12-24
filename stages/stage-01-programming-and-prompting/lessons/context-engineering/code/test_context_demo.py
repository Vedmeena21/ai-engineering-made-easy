"""Tests for context_demo.py. Run with: python3 -B -m unittest"""

import unittest

from context_demo import (
    CONFLICTING_HOURS,
    FACTS,
    build_filler_context,
    compress_latest,
    fake_model_answer,
    normalize,
    score,
    select_relevant,
    split_sentences,
)


class TestBasics(unittest.TestCase):
    def test_normalize_strips_punctuation_and_lowercases(self):
        self.assertEqual(normalize("Hi, World."), ["hi", "world"])

    def test_split_sentences(self):
        self.assertEqual(
            split_sentences("One fact. Two facts."),
            ["One fact.", "Two facts."],
        )

    def test_split_sentences_ignores_empty_pieces(self):
        self.assertEqual(split_sentences("Only one."), ["Only one."])

    def test_score_counts_shared_words(self):
        self.assertEqual(score("the cafe opens early", {"cafe", "late"}), 1)

    def test_fake_model_picks_only_sentence(self):
        context = "The cafe is open."
        self.assertEqual(fake_model_answer(context, "is it open"), context)

    def test_fake_model_prefers_higher_overlap(self):
        context = "Totally unrelated filler text. The cafe is open now."
        answer = fake_model_answer(context, "is the cafe open")
        self.assertEqual(answer, "The cafe is open now.")


class TestContextRot(unittest.TestCase):
    # bias_words is deliberately larger than the 2 words drawn per filler
    # sentence (see make_filler_sentence), so each sentence only has a
    # chance of picking up a word that overlaps the question. With a
    # 2-word pool and a 2-word draw, every sentence would pick up both
    # words every time, and the true fact would lose on the very first
    # filler sentence instead of the loss growing with filler volume.
    BIAS_WORDS = ["time", "open", "price", "early", "late", "receipt"]

    def setUp(self):
        self.question = "what time does the cafe open"
        self.true_fact = FACTS["hours"]

    def test_correct_with_no_filler(self):
        answer = fake_model_answer(self.true_fact, self.question)
        self.assertEqual(answer, self.true_fact)

    def test_correct_with_light_filler(self):
        # With only a little filler, the true fact should still usually
        # win: the loss is a volume effect, not a one-shot failure.
        filler = build_filler_context(10, bias_words=self.BIAS_WORDS)
        context = self.true_fact + " " + filler
        answer = fake_model_answer(context, self.question)
        self.assertEqual(answer, self.true_fact)

    def test_filler_eventually_outscores_true_fact(self):
        # With enough biased filler sentences, the stand-in model is
        # pulled away from the true fact even though it never left the
        # context. This is the rot/distraction effect in miniature: the
        # chance of a loss grows with filler volume, it is not
        # guaranteed from the first filler sentence.
        filler = build_filler_context(50, bias_words=self.BIAS_WORDS)
        context = self.true_fact + " " + filler
        answer = fake_model_answer(context, self.question)
        self.assertNotEqual(answer, self.true_fact)

    def test_filler_is_deterministic_for_a_fixed_seed(self):
        a = build_filler_context(20, bias_words=self.BIAS_WORDS, seed=5)
        b = build_filler_context(20, bias_words=self.BIAS_WORDS, seed=5)
        self.assertEqual(a, b)


class TestContextClash(unittest.TestCase):
    def test_conflicting_fact_is_present_in_context(self):
        context = FACTS["hours"] + " " + CONFLICTING_HOURS
        sentences = split_sentences(context)
        self.assertIn(FACTS["hours"], sentences)
        self.assertIn(CONFLICTING_HOURS, sentences)

    def test_overlap_scores_can_tie_between_conflicting_facts(self):
        question = "what time does the cafe open"
        q_words = set(normalize(question))
        self.assertEqual(
            score(FACTS["hours"], q_words),
            score(CONFLICTING_HOURS, q_words),
        )


class TestSelectAndCompressFix(unittest.TestCase):
    def setUp(self):
        self.question = "what time does the cafe open"
        self.topic_word = "hours"

    def test_select_drops_unrelated_sentences(self):
        context = FACTS["hours"] + " " + FACTS["returns"] + " " + FACTS["wifi"]
        narrowed = select_relevant(context, self.topic_word)
        self.assertEqual(narrowed.strip(), FACTS["hours"])

    def test_compress_keeps_latest_statement(self):
        context = FACTS["hours"] + " " + CONFLICTING_HOURS
        self.assertEqual(compress_latest(context, self.topic_word), CONFLICTING_HOURS)

    def test_compress_keeps_latest_even_if_order_reversed(self):
        context = CONFLICTING_HOURS + " " + FACTS["hours"]
        self.assertEqual(compress_latest(context, self.topic_word), FACTS["hours"])

    BIAS_WORDS = ["time", "open", "price", "early", "late", "receipt"]

    def test_fix_is_stable_regardless_of_filler_volume(self):
        answers = set()
        for n in (0, 10, 50, 200):
            filler = build_filler_context(n, bias_words=self.BIAS_WORDS)
            full_context = (
                FACTS["hours"] + " " + filler + " " + CONFLICTING_HOURS
            )
            narrowed = select_relevant(full_context, self.topic_word)
            latest = compress_latest(narrowed, self.topic_word)
            answers.add(fake_model_answer(latest, self.question))
        # Every filler volume lands on the same, single answer: the
        # latest fact for the topic, unaffected by filler count.
        self.assertEqual(answers, {CONFLICTING_HOURS})

    def test_select_removes_filler_entirely(self):
        filler = build_filler_context(200, bias_words=self.BIAS_WORDS)
        full_context = FACTS["hours"] + " " + filler
        narrowed = select_relevant(full_context, self.topic_word)
        self.assertEqual(narrowed.strip(), FACTS["hours"])


if __name__ == "__main__":
    unittest.main()
