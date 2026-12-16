"""Offline tests for signals parsing and assembly. No network."""

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from signals import (  # noqa: E402
    build_signals,
    collect_signals,
    fetch_trends_related,
    parse_etsy_suggestions,
    parse_google_suggestions,
    parse_related_queries,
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

    def test_collect_signals_includes_trends_related(self):
        doc = collect_signals(
            ["task manager app"],
            "2026-12-16",
            google_fetcher=lambda kw: [],
            etsy_fetcher=lambda kw: ([], "unavailable"),
            trends_fetcher=lambda kw: None,
            related_fetcher=lambda kw: {"top": [{"query": "task app", "value": 100}], "rising": []},
        )
        entry = doc["keywords"][0]
        self.assertEqual(entry["trendsRelated"]["top"][0]["query"], "task app")


class FakeFrame:
    """Stands in for a pandas DataFrame: only to_dict('records') is used."""

    def __init__(self, records):
        self._records = records

    def to_dict(self, orient):
        assert orient == "records"
        return self._records


class TrendsRelatedTest(unittest.TestCase):
    def test_parse_dataframe_shape(self):
        related = {
            "task app": {
                "top": FakeFrame([{"query": "task manager", "value": 100}, {"query": "to do list", "value": 84}]),
                "rising": FakeFrame([{"query": "adhd planner", "value": 250}]),
            }
        }
        parsed = parse_related_queries(related, "task app")
        self.assertEqual(parsed["top"][0], {"query": "task manager", "value": 100})
        self.assertEqual(parsed["top"][1]["value"], 84)
        self.assertEqual(parsed["rising"], [{"query": "adhd planner", "value": 250}])

    def test_parse_list_shape_and_cap(self):
        rows = [{"query": f"q{i}", "value": i} for i in range(15)]
        parsed = parse_related_queries({"k": {"top": rows, "rising": []}}, "k")
        self.assertEqual(len(parsed["top"]), 10)

    def test_parse_nothing_usable_is_none(self):
        self.assertIsNone(parse_related_queries(None, "k"))
        self.assertIsNone(parse_related_queries({}, "k"))
        self.assertIsNone(parse_related_queries({"k": {"top": None, "rising": None}}, "k"))
        self.assertIsNone(parse_related_queries({"other": {"top": [{"query": "x", "value": 1}]}}, "k"))

    def _fake_pytrends_modules(self, trend_req_class):
        package = types.ModuleType("pytrends")
        request_module = types.ModuleType("pytrends.request")
        request_module.TrendReq = trend_req_class
        package.request = request_module
        return {"pytrends": package, "pytrends.request": request_module}

    def test_fetch_with_mocked_pytrends(self):
        class FakeTrendReq:
            def __init__(self, hl=None, tz=None):
                pass

            def build_payload(self, keywords, timeframe=None):
                pass

            def related_queries(self):
                return {
                    "task app": {
                        "top": FakeFrame([{"query": "task manager", "value": 100}]),
                        "rising": FakeFrame([]),
                    }
                }

        with mock.patch.dict(sys.modules, self._fake_pytrends_modules(FakeTrendReq)):
            parsed = fetch_trends_related("task app")
        self.assertEqual(parsed["top"], [{"query": "task manager", "value": 100}])
        self.assertEqual(parsed["rising"], [])

    def test_fetch_exception_is_none_not_a_crash(self):
        class ExplodingTrendReq:
            def __init__(self, hl=None, tz=None):
                raise RuntimeError("429 rate limited")

        with mock.patch.dict(sys.modules, self._fake_pytrends_modules(ExplodingTrendReq)):
            self.assertIsNone(fetch_trends_related("task app"))

    def test_fetch_without_pytrends_installed_is_none(self):
        with mock.patch.dict(sys.modules, {"pytrends": None, "pytrends.request": None}):
            self.assertIsNone(fetch_trends_related("task app"))


if __name__ == "__main__":
    unittest.main()
