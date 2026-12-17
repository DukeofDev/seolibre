"""Offline tests for the weekly reports generator (piece 11).

No network: synthetic JSON fixtures and an injected fake fetcher for
the coverage crawl. The computations under test are the overview
comparison, the signals comparison, the audit diff, the coverage
verdicts and the rules-based action proposals.
"""

import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from reports import (  # noqa: E402
    build_actions,
    build_coverage,
    build_overview,
    build_report,
    check_keyword_coverage,
    compare_audit,
    compare_signals,
    count_phrase,
    load_previous_report,
    normalize_text,
    pick_previous_signals_snapshot,
    render_markdown,
    sum_period,
    top_opportunities,
    write_report_files,
)


def history_rows(days, clicks=1, impressions=100, position=10.0, start_day=1):
    return [
        {
            "date": f"2026-12-{start_day + i:02d}",
            "clicks": clicks,
            "impressions": impressions,
            "ctr": clicks / impressions if impressions else 0.0,
            "position": position,
        }
        for i in range(days)
    ]


class OverviewTest(unittest.TestCase):
    def test_sum_period_weights_position_by_impressions(self):
        rows = [
            {"clicks": 10, "impressions": 100, "position": 5.0},
            {"clicks": 0, "impressions": 300, "position": 15.0},
        ]
        totals = sum_period(rows)
        self.assertEqual(totals["clicks"], 10)
        self.assertEqual(totals["impressions"], 400)
        self.assertEqual(totals["ctr"], 0.025)
        self.assertEqual(totals["avgPosition"], 12.5)

    def test_full_comparison(self):
        overview = build_overview(history_rows(14, clicks=2) )
        self.assertTrue(overview["enoughData"])
        self.assertIsNone(overview["note"])
        self.assertEqual(overview["currentPeriod"]["days"], 7)
        self.assertEqual(overview["previousPeriod"]["days"], 7)
        self.assertEqual(overview["changePercent"]["clicks"], 0.0)

    def test_partial_comparison_says_so(self):
        overview = build_overview(history_rows(10))
        self.assertFalse(overview["enoughData"])
        self.assertEqual(overview["previousPeriod"]["days"], 3)
        self.assertIn("Partial comparison", overview["note"])

    def test_short_history_has_no_comparison(self):
        overview = build_overview(history_rows(2, clicks=0, impressions=0))
        self.assertFalse(overview["enoughData"])
        self.assertIsNone(overview["previousPeriod"])
        self.assertIsNone(overview["changePercent"])
        self.assertIn("Not enough data yet", overview["note"])
        self.assertEqual(overview["currentPeriod"]["totals"]["clicks"], 0)

    def test_empty_history(self):
        overview = build_overview([])
        self.assertIsNone(overview["currentPeriod"])
        self.assertFalse(overview["enoughData"])


def signals_doc(generated, trends_value, suggestions=3, new_texts=(), top=("alpha app", 9)):
    return {
        "generatedDate": generated,
        "keywords": [
            {
                "keyword": "task manager app",
                "googleSuggestions": ["s"] * suggestions,
                "trendsInterest": (
                    [{"date": "2026-12-01", "value": trends_value}]
                    if trends_value is not None
                    else None
                ),
                "enrichedSuggestions": [
                    {"text": top[0], "appearances": top[1], "isNew": False},
                ]
                + [
                    {"text": text, "appearances": 2, "isNew": True}
                    for text in new_texts
                ],
            }
        ],
    }


class SignalsTest(unittest.TestCase):
    def test_compare_with_previous(self):
        latest = signals_doc("2026-12-14", 60, suggestions=5, new_texts=("brand new",))
        previous = signals_doc("2026-12-07", 40, suggestions=3)
        section = compare_signals(latest, previous)
        entry = section["keywords"][0]
        self.assertEqual(section["previousDate"], "2026-12-07")
        self.assertEqual(entry["trendsLatest"], 60)
        self.assertEqual(entry["trendsPrevious"], 40)
        self.assertEqual(entry["trendsChange"], 20)
        self.assertEqual(entry["googleSuggestions"], 5)
        self.assertEqual(entry["googleSuggestionsPrevious"], 3)
        self.assertEqual(entry["newSuggestions"], ["brand new"])
        self.assertEqual(entry["topEnriched"]["text"], "alpha app")

    def test_compare_without_previous(self):
        section = compare_signals(signals_doc("2026-12-14", None), None)
        entry = section["keywords"][0]
        self.assertIsNone(section["previousDate"])
        self.assertIsNone(entry["trendsLatest"])
        self.assertIsNone(entry["trendsChange"])
        self.assertIsNone(entry["googleSuggestionsPrevious"])

    def test_pick_previous_snapshot_prefers_a_week_old(self):
        with tempfile.TemporaryDirectory() as tmp:
            signals_dir = Path(tmp) / "signals"
            signals_dir.mkdir()
            for day in ("2026-12-05", "2026-12-10", "2026-12-13"):
                (signals_dir / f"{day}.json").write_text(
                    json.dumps(signals_doc(day, 10)), encoding="utf-8"
                )
            picked = pick_previous_signals_snapshot(tmp, "2026-12-14")
            self.assertEqual(picked["generatedDate"], "2026-12-05")

    def test_pick_previous_snapshot_falls_back_to_latest_earlier(self):
        with tempfile.TemporaryDirectory() as tmp:
            signals_dir = Path(tmp) / "signals"
            signals_dir.mkdir()
            (signals_dir / "2026-12-13.json").write_text(
                json.dumps(signals_doc("2026-12-13", 10)), encoding="utf-8"
            )
            picked = pick_previous_signals_snapshot(tmp, "2026-12-14")
            self.assertEqual(picked["generatedDate"], "2026-12-13")
            self.assertIsNone(pick_previous_signals_snapshot(tmp, "2026-12-13"))


class OpportunitiesTest(unittest.TestCase):
    def test_top_opportunities_slices_and_counts(self):
        doc = {
            "generatedDate": "2026-12-14",
            "strikingDistance": [{"query": f"q{i}"} for i in range(8)],
            "ctrOpportunities": {"queries": [{"query": "c0"}]},
            "keywordScorecard": [{"query": "s0", "score": 90}],
            "suggestedKeywords": [{"keyword": "k0", "source": "gsc"}],
            "cannibalization": [{"query": "x"}, {"query": "y"}],
        }
        section = top_opportunities(doc)
        self.assertEqual(len(section["strikingDistance"]), 5)
        self.assertEqual(section["ctrOpportunities"][0]["query"], "c0")
        self.assertEqual(section["cannibalizationCount"], 2)

    def test_top_opportunities_missing_doc(self):
        self.assertIsNone(top_opportunities(None))


def audit_doc(issues):
    return {
        "siteUrl": "https://example.com/",
        "auditedAt": "2026-12-14",
        "pagesAudited": 3,
        "issues": issues,
    }


ISSUE_A = {"rule": "thin-content", "severity": "warning", "page": "https://example.com/a", "message": "thin", "suggestion": "expand"}
ISSUE_B = {"rule": "missing-title", "severity": "warning", "page": "https://example.com/b", "message": "no title", "suggestion": "add one"}


class AuditChangesTest(unittest.TestCase):
    def test_first_report_has_no_changes(self):
        section = compare_audit(audit_doc([ISSUE_A]), None)
        self.assertIsNone(section["changes"])
        self.assertEqual(section["warnings"], 1)

    def test_new_and_resolved(self):
        previous_report = {"audit": {"issues": [ISSUE_A]}}
        section = compare_audit(audit_doc([ISSUE_B]), previous_report)
        self.assertEqual([i["rule"] for i in section["changes"]["new"]], ["missing-title"])
        self.assertEqual([i["rule"] for i in section["changes"]["resolved"]], ["thin-content"])

    def test_no_audit_doc(self):
        self.assertIsNone(compare_audit(None, None))


class CoverageTest(unittest.TestCase):
    PAGES = [
        {
            "url": "https://example.com/",
            "title": "Free Shared Task Manager for Families",
            "h1": ["Example"],
            "text": "Free Shared Task Manager for Families Example a task manager app for families",
            "wordCount": 12,
        },
        {
            "url": "https://example.com/neuro/",
            "title": "To-Do App for Neurodivergent Brains",
            "h1": ["To-Do App for Neurodivergent Brains"],
            "text": "To-Do App for Neurodivergent Brains gentle reminders for busy brains",
            "wordCount": 10,
        },
    ]

    def test_normalize_and_count(self):
        self.assertEqual(normalize_text("Don’t  Stop, Now!"), "don't stop now")
        self.assertEqual(count_phrase("task manager", normalize_text("Task Manager, task manager!")), 2)
        self.assertEqual(count_phrase("task manager app", normalize_text("task manager")), 0)

    def test_well_covered_by_title(self):
        result = check_keyword_coverage("task manager", self.PAGES)
        self.assertEqual(result["verdict"], "well-covered")
        self.assertTrue(result["bestPage"]["inTitle"])

    def test_thin_body_only(self):
        result = check_keyword_coverage("task manager app", self.PAGES)
        self.assertEqual(result["verdict"], "thin")
        self.assertEqual(result["bestPage"]["url"], "https://example.com/")
        self.assertEqual(result["bestPage"]["occurrences"], 1)

    def test_no_page(self):
        result = check_keyword_coverage("adhd task app", self.PAGES)
        self.assertEqual(result["verdict"], "no-page")
        self.assertIsNone(result["bestPage"])

    def test_well_covered_by_h1(self):
        pages = [
            {
                "url": "https://example.com/x",
                "title": "Something else entirely",
                "h1": ["The ADHD Task App Guide"],
                "text": "Something else entirely The ADHD Task App Guide body",
                "wordCount": 8,
            }
        ]
        result = check_keyword_coverage("adhd task app", pages)
        self.assertEqual(result["verdict"], "well-covered")
        self.assertTrue(result["bestPage"]["inH1"])


SITE_PAGES = {
    "https://example.com/robots.txt": "",
    "https://example.com/sitemap.xml": (
        '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>https://example.com/</loc></url>"
        "<url><loc>https://example.com/neuro/</loc></url></urlset>"
    ),
    "https://example.com/": (
        "<html><head><title>Free Shared Task Manager for Families</title></head>"
        "<body><h1>Example</h1><p>a task manager app for families</p></body></html>"
    ),
    "https://example.com/neuro/": (
        "<html><head><title>To-Do App for Neurodivergent Brains</title></head>"
        "<body><h1>To-Do App for Neurodivergent Brains</h1>"
        "<p>gentle reminders for busy brains</p></body></html>"
    ),
}


def fake_fetcher(url):
    if url in SITE_PAGES:
        return SITE_PAGES[url]
    raise OSError(f"no fixture for {url}")


class BuildCoverageTest(unittest.TestCase):
    def test_crawl_and_verdicts(self):
        coverage = build_coverage(
            "https://example.com/",
            ["task manager", "task manager app", "adhd task app"],
            fetcher=fake_fetcher,
            today=date(2026, 12, 14),
        )
        self.assertEqual(coverage["pagesChecked"], 2)
        verdicts = {entry["keyword"]: entry["verdict"] for entry in coverage["keywords"]}
        self.assertEqual(
            verdicts,
            {
                "task manager": "well-covered",
                "task manager app": "thin",
                "adhd task app": "no-page",
            },
        )


class ActionsTest(unittest.TestCase):
    def test_rules_fire_in_priority_order(self):
        coverage = {
            "keywords": [
                {"keyword": "adhd task app", "verdict": "no-page", "bestPage": None},
                {
                    "keyword": "task manager app",
                    "verdict": "thin",
                    "bestPage": {"url": "https://example.com/", "occurrences": 1},
                },
                {"keyword": "task manager", "verdict": "well-covered", "bestPage": {}},
            ]
        }
        audit_section = {
            "changes": {"new": [ISSUE_B], "resolved": []},
        }
        opportunities = {
            "strikingDistance": [
                {"query": "family task manager", "position": 11.2, "impressions": 300}
            ],
            "ctrOpportunities": [],
        }
        actions = build_actions(None, opportunities, audit_section, coverage)
        self.assertEqual(
            [a["type"] for a in actions],
            ["coverage", "coverage", "audit", "opportunity"],
        )
        self.assertEqual(actions[0]["priority"], "high")
        self.assertIn("adhd task app", actions[0]["text"])

    def test_no_changes_no_audit_action(self):
        actions = build_actions(None, None, {"changes": None}, {"keywords": []})
        self.assertEqual(actions, [])


class EndToEndTest(unittest.TestCase):
    def _make_data_dir(self, tmp):
        root = Path(tmp)
        (root / "history").mkdir(parents=True)
        (root / "history" / "daily.json").write_text(
            json.dumps(history_rows(2, clicks=0, impressions=0)), encoding="utf-8"
        )
        (root / "meta.json").write_text(
            json.dumps({"property": "sc-domain:example.com"}), encoding="utf-8"
        )
        (root / "signals.json").write_text(
            json.dumps(signals_doc("2026-12-14", 50)), encoding="utf-8"
        )
        (root / "audit.json").write_text(
            json.dumps(audit_doc([ISSUE_A])), encoding="utf-8"
        )
        return root

    def test_build_and_write_then_second_report_compares(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_data_dir(tmp)
            report = build_report(
                root,
                date(2026, 12, 14),
                ["task manager", "adhd task app"],
                fetcher=fake_fetcher,
            )
            self.assertEqual(report["property"], "sc-domain:example.com")
            self.assertEqual(report["overview"]["currentPeriod"]["totals"]["clicks"], 0)
            self.assertIsNone(report["audit"]["changes"])
            verdicts = {
                e["keyword"]: e["verdict"] for e in report["coverage"]["keywords"]
            }
            self.assertEqual(verdicts["task manager"], "well-covered")
            self.assertEqual(verdicts["adhd task app"], "no-page")

            written = write_report_files(root, report)
            self.assertEqual(len(written), 4)
            index = json.loads((root / "reports" / "index.json").read_text())
            self.assertEqual(index["reports"], ["2026-12-14"])
            latest = json.loads((root / "reports" / "latest.json").read_text())
            self.assertEqual(latest["reportDate"], "2026-12-14")
            markdown = (root / "reports" / "2026-12-14.md").read_text()
            self.assertIn("## Keyword coverage", markdown)
            self.assertIn("## Action proposals", markdown)

            previous = load_previous_report(root, "2026-12-21")
            self.assertEqual(previous["reportDate"], "2026-12-14")
            # Second week: the thin-content issue is fixed, a new one appears.
            (root / "audit.json").write_text(
                json.dumps(audit_doc([ISSUE_B])), encoding="utf-8"
            )
            report2 = build_report(
                root,
                date(2026, 12, 21),
                ["task manager"],
                fetcher=fake_fetcher,
            )
            changes = report2["audit"]["changes"]
            self.assertEqual([i["rule"] for i in changes["new"]], ["missing-title"])
            self.assertEqual([i["rule"] for i in changes["resolved"]], ["thin-content"])

    def test_render_markdown_honest_states(self):
        report = {
            "reportDate": "2026-12-14",
            "property": "sc-domain:example.com",
            "siteUrl": "https://example.com/",
            "overview": build_overview([]),
            "signals": {"latestDate": None, "previousDate": None, "keywords": []},
            "opportunities": None,
            "audit": None,
            "coverage": None,
            "actions": [],
        }
        markdown = render_markdown(report)
        self.assertIn("No Search Console history yet", markdown)
        self.assertIn("No action proposed this week.", markdown)


if __name__ == "__main__":
    unittest.main()
