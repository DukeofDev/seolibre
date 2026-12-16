"""Offline tests for the collector transforms. No network, no credentials."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from transforms import (  # noqa: E402
    build_meta,
    build_snapshot,
    daily_rows,
    merge_history,
    ranked_rows,
)


def api_row(key, clicks, impressions, ctr, position):
    return {
        "keys": [key],
        "clicks": clicks,
        "impressions": impressions,
        "ctr": ctr,
        "position": position,
    }


class DailyRowsTest(unittest.TestCase):
    def test_converts_and_sorts_by_date(self):
        rows = daily_rows(
            [
                api_row("2026-01-02", 3, 30, 0.1, 5.0),
                api_row("2026-01-01", 2, 20, 0.1, 4.0),
            ]
        )
        self.assertEqual([r["date"] for r in rows], ["2026-01-01", "2026-01-02"])
        self.assertEqual(rows[0]["clicks"], 2)


class MergeHistoryTest(unittest.TestCase):
    def test_rerun_does_not_duplicate_a_date(self):
        existing = daily_rows([api_row("2026-01-01", 2, 20, 0.1, 4.0)])
        again = daily_rows([api_row("2026-01-01", 2, 20, 0.1, 4.0)])
        self.assertEqual(len(merge_history(existing, again)), 1)

    def test_new_values_replace_revised_days_and_history_grows(self):
        existing = daily_rows([api_row("2026-01-01", 2, 20, 0.1, 4.0)])
        new = daily_rows(
            [
                api_row("2026-01-01", 5, 25, 0.2, 3.5),
                api_row("2026-01-02", 1, 10, 0.1, 6.0),
            ]
        )
        merged = merge_history(existing, new)
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0]["clicks"], 5)


class RankedRowsTest(unittest.TestCase):
    def test_sorts_by_clicks_and_limits(self):
        rows = ranked_rows(
            [
                api_row("task app", 1, 100, 0.01, 9.0),
                api_row("to do app", 10, 50, 0.2, 3.0),
                api_row("checklist", 5, 80, 0.06, 5.0),
            ],
            "query",
            limit=2,
        )
        self.assertEqual([r["query"] for r in rows], ["to do app", "checklist"])


class SnapshotAndMetaTest(unittest.TestCase):
    def test_overview_aggregates(self):
        daily = daily_rows(
            [
                api_row("2026-01-01", 2, 20, 0.1, 4.0),
                api_row("2026-01-02", 3, 30, 0.1, 6.0),
            ]
        )
        snapshot = build_snapshot("2026-01-03", "sc-domain:example.com", daily, [], [])
        self.assertEqual(snapshot["overview"]["clicks"], 5)
        self.assertEqual(snapshot["overview"]["impressions"], 50)
        self.assertEqual(snapshot["overview"]["ctr"], 0.1)
        self.assertEqual(snapshot["overview"]["position"], 5.2)

    def test_meta_reports_coverage(self):
        history = daily_rows(
            [
                api_row("2026-01-01", 2, 20, 0.1, 4.0),
                api_row("2026-01-02", 3, 30, 0.1, 6.0),
            ]
        )
        meta = build_meta("sc-domain:example.com", history, "2026-01-03")
        self.assertEqual(meta["firstDate"], "2026-01-01")
        self.assertEqual(meta["lastDate"], "2026-01-02")
        self.assertEqual(meta["totalDays"], 2)

    def test_meta_handles_empty_history(self):
        meta = build_meta("sc-domain:example.com", [], "2026-01-03")
        self.assertIsNone(meta["firstDate"])
        self.assertEqual(meta["totalDays"], 0)


if __name__ == "__main__":
    unittest.main()
