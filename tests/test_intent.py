"""Offline tests for the intent classifier (piece 8). No network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from intent import INTENTS, add_intents, classify_intent  # noqa: E402


class ClassifyIntentTest(unittest.TestCase):
    def test_informational(self):
        self.assertEqual(classify_intent("how to organize tasks for adhd"), "informational")
        self.assertEqual(classify_intent("what is a gang sheet"), "informational")
        self.assertEqual(classify_intent("sublimation design ideas for beginners"), "informational")
        self.assertEqual(classify_intent("gang sheet meaning"), "informational")

    def test_transactional(self):
        self.assertEqual(classify_intent("buy sublimation designs cheap"), "transactional")
        self.assertEqual(classify_intent("task manager app free download"), "transactional")
        self.assertEqual(classify_intent("best gang sheet generator online"), "transactional")
        self.assertEqual(classify_intent("sublimation template bundle with discount"), "transactional")

    def test_navigational(self):
        self.assertEqual(classify_intent("trello login"), "navigational")
        self.assertEqual(classify_intent("considertaskdone sign in"), "navigational")
        self.assertEqual(classify_intent("canva official site"), "navigational")

    def test_ambiguous_lands_in_other(self):
        # No marker from any list: the honest fallback, not a guess.
        self.assertEqual(classify_intent("sublimation designs for tumblers"), "other")
        self.assertEqual(classify_intent("shared task list"), "other")
        self.assertEqual(classify_intent(""), "other")
        self.assertEqual(classify_intent(None), "other")

    def test_case_insensitive(self):
        self.assertEqual(classify_intent("HOW TO plan your week"), "informational")
        self.assertEqual(classify_intent("Trello Login"), "navigational")

    def test_result_is_always_a_known_intent(self):
        for text in ["a", "app", "how", "login", "zzz qqq", "free stuff for kids"]:
            self.assertIn(classify_intent(text), INTENTS)

    def test_add_intents_attaches_field(self):
        enriched = [{"text": "how to focus"}, {"text": "sublimation png for shirts"}]
        add_intents(enriched)
        self.assertEqual(enriched[0]["intent"], "informational")
        self.assertEqual(enriched[1]["intent"], "other")


if __name__ == "__main__":
    unittest.main()
