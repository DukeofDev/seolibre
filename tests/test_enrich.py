"""Offline tests for enriched suggestions. No network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from enrich import (  # noqa: E402
    aggregate_suggestions,
    expansion_queries,
    mark_new,
    parse_amazon_payload,
    parse_bing_html,
    parse_ecosia_payload,
    parse_list_payload,
)


class ExpansionTest(unittest.TestCase):
    def test_expansion_shape(self):
        queries = expansion_queries("task app")
        self.assertEqual(queries[0], "task app")
        self.assertEqual(len(queries), 1 + 26 + 3)
        self.assertIn("task app a", queries)
        self.assertIn("task app z", queries)
        self.assertIn("how to task app", queries)
        self.assertIn("best task app", queries)
        self.assertIn("free task app", queries)


class ParseTest(unittest.TestCase):
    def test_list_payload(self):
        self.assertEqual(parse_list_payload(["q", ["a", "b"]]), ["a", "b"])
        self.assertEqual(parse_list_payload("not json"), [])
        self.assertEqual(parse_list_payload('["q", ["x"]]'), ["x"])

    def test_ecosia_payload(self):
        self.assertEqual(
            parse_ecosia_payload({"query": "q", "suggestions": ["a", "b"]}), ["a", "b"]
        )
        self.assertEqual(parse_ecosia_payload("nope"), [])

    def test_bing_html(self):
        html = '<li query="task manager apps"></li><li query="fish &amp; chips"></li>'
        self.assertEqual(parse_bing_html(html), ["task manager apps", "fish & chips"])
        self.assertEqual(parse_bing_html(""), [])

    def test_amazon_payload(self):
        payload = {"suggestions": [{"value": "task manager"}, {"value": "task planner"}, {"nope": 1}]}
        self.assertEqual(parse_amazon_payload(payload), ["task manager", "task planner"])
        self.assertEqual(parse_amazon_payload("<html>"), [])


class AggregateTest(unittest.TestCase):
    def test_frequency_ranks_first_and_dedups_case(self):
        observations = [
            ("google", ["Task App Free", "task app android"]),
            ("google", ["task app free", "task app ios"]),
            ("youtube", ["task app free"]),
        ]
        ranked = aggregate_suggestions(observations)
        self.assertEqual(ranked[0]["text"], "task app free")
        self.assertEqual(ranked[0]["appearances"], 3)
        self.assertEqual(ranked[0]["sources"], ["google", "youtube"])
        self.assertEqual(len(ranked), 3)

    def test_mark_new(self):
        enriched = [{"text": "old one"}, {"text": "fresh one"}]
        marked = mark_new(enriched, {"old one"})
        self.assertFalse(marked[0]["isNew"])
        self.assertTrue(marked[1]["isNew"])


if __name__ == "__main__":
    unittest.main()
