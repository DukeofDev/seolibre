"""Offline tests for signals parsing and assembly. No network."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from signals import (  # noqa: E402
    build_signals,
    collect_signals,
    parse_etsy_suggestions,
    parse_google_suggestions,
)


class ParseTest(unittest.TestCase):
    def test_google_payload(self):
        payload = ["task app", ["task app free", "task app android"], [], {}]
        self.assertEqual(
            parse_google_suggestions(payload), ["task app free", "task app android"]
        )

    def test_google_garbage(self):
        self.assertEqual(parse_google_suggestions("nope"), [])
        self.assertEqual(parse_google_suggestions([]), [])

    def test_etsy_bot_wall_html_is_unavailable(self):
        self.assertEqual(parse_etsy_suggestions("<html>Please enable JS</html>"), [])

    def test_etsy_json_dict(self):
        payload = {"results": [{"name": "sublimation png bundle"}]}
        self.assertEqual(parse_etsy_suggestions(payload), ["sublimation png bundle"])


class CollectSignalsTest(unittest.TestCase):
    def test_assembles_entries_with_injected_fetchers(self):
        doc = collect_signals(
            ["task manager app"],
            "2026-12-16",
            google_fetcher=lambda kw: ["task manager app free"],
            etsy_fetcher=lambda kw: ([], "unavailable"),
            trends_fetcher=lambda kw: None,
        )
        self.assertEqual(doc["generatedDate"], "2026-12-16")
        entry = doc["keywords"][0]
        self.assertEqual(entry["googleSuggestions"], ["task manager app free"])
        self.assertEqual(entry["etsyStatus"], "unavailable")
        self.assertIsNone(entry["trendsInterest"])

    def test_build_signals_shape(self):
        doc = build_signals("2026-12-16", [])
        self.assertEqual(doc, {"generatedDate": "2026-12-16", "keywords": []})


if __name__ == "__main__":
    unittest.main()
