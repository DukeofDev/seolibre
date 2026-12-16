"""Offline tests for opportunities and keyword analysis. No network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from analysis import (  # noqa: E402
    cannibalization,
    ctr_opportunities,
    keyword_scorecard,
    striking_distance,
    suggested_keywords,
)


def row(key_name, key, clicks, impressions, ctr, position):
    return {
        key_name: key,
        "clicks": clicks,
        "impressions": impressions,
        "ctr": ctr,
        "position": position,
    }


class StrikingDistanceTest(unittest.TestCase):
    def test_bounds_and_sorting(self):
        queries = [
            row("query", "too high", 0, 500, 0.0, 5.0),
            row("query", "in range low volume", 0, 10, 0.0, 12.0),
            row("query", "in range big", 0, 900, 0.0, 15.0),
            row("query", "in range small", 0, 100, 0.0, 9.0),
            row("query", "too deep", 0, 900, 0.0, 25.0),
        ]
        result = striking_distance(queries)
        self.assertEqual([q["query"] for q in result], ["in range big", "in range small"])


class CtrOpportunitiesTest(unittest.TestCase):
    def test_flags_underperformer_with_potential(self):
        rows = [row("query", "weak title", 10, 1000, 0.01, 3.0)]
        result = ctr_opportunities(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["expectedCtr"], 0.11)
        self.assertEqual(result[0]["potentialClicks"], 100)

    def test_healthy_row_not_flagged(self):
        rows = [row("query", "fine", 100, 1000, 0.10, 3.0)]
        self.assertEqual(ctr_opportunities(rows), [])


class CannibalizationTest(unittest.TestCase):
    def test_two_pages_splitting(self):
        query_pages = [
            {"query": "task app", "page": "/a", "impressions": 700, "clicks": 0, "ctr": 0, "position": 5},
            {"query": "task app", "page": "/b", "impressions": 300, "clicks": 0, "ctr": 0, "position": 7},
            {"query": "solo", "page": "/a", "impressions": 100, "clicks": 0, "ctr": 0, "position": 5},
        ]
        result = cannibalization(query_pages)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["query"], "task app")
        self.assertEqual(result[0]["totalImpressions"], 1000)


class ScorecardTest(unittest.TestCase):
    def test_score_formula_and_verdict(self):
        queries = [row("query", "hero", 120, 2000, 0.06, 1.0)]
        result = keyword_scorecard(queries)
        self.assertEqual(result[0]["score"], 100.0)
        self.assertEqual(result[0]["verdict"], "Strong")

    def test_opportunity_flag(self):
        queries = [row("query", "climber", 5, 500, 0.01, 12.0)]
        result = keyword_scorecard(queries)
        self.assertTrue(result[0]["isOpportunity"])


class SuggestedKeywordsTest(unittest.TestCase):
    def test_from_suggestions_and_gsc(self):
        signals = {
            "keywords": [
                {
                    "keyword": "task app",
                    "enrichedSuggestions": [
                        {"text": "task app for adhd adults", "appearances": 6, "sources": ["google"]},
                        {"text": "task app", "appearances": 9, "sources": ["google"]},
                    ],
                }
            ]
        }
        gsc = [row("query", "family task app", 3, 800, 0.004, 14.0)]
        result = suggested_keywords(signals, gsc, ["task app"])
        texts = [c["keyword"] for c in result]
        self.assertIn("task app for adhd adults", texts)
        self.assertIn("family task app", texts)
        self.assertNotIn("task app", texts)


if __name__ == "__main__":
    unittest.main()
