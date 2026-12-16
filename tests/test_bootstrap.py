"""Offline tests for the keyword bootstrap (piece 9). No network:
suggestion results are injected fakes, so scoring is deterministic."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from bootstrap import (  # noqa: E402
    build_bootstrap,
    extract_candidates,
    score_candidate,
)

PAGES = [
    {
        "url": "https://example.com/",
        "title": "Shared Task List App for Families",
        "h1": ["Shared Task List App"],
        "error": None,
    },
    {
        "url": "https://example.com/adhd",
        "title": "ADHD Task App Guide",
        "h1": ["Task Manager App"],
        "error": None,
    },
    {"url": "https://example.com/dead", "error": "HTTPError: 500"},
]


class ExtractCandidatesTest(unittest.TestCase):
    def test_extracts_phrases_from_titles_and_h1(self):
        candidates = extract_candidates(PAGES)
        keywords = [c["keyword"] for c in candidates]
        self.assertIn("shared task list app", keywords)
        self.assertIn("task list app", keywords)
        self.assertIn("adhd task app", keywords)

    def test_failed_pages_are_skipped(self):
        candidates = extract_candidates(PAGES)
        self.assertTrue(all(c["matchingPage"] != "https://example.com/dead" for c in candidates))

    def test_stopword_edges_filtered(self):
        pages = [{"url": "https://x.example/", "title": "The Best App for You", "h1": [], "error": None}]
        keywords = [c["keyword"] for c in extract_candidates(pages)]
        self.assertTrue(all(not kw.startswith(("the ", "for ")) for kw in keywords))
        self.assertTrue(all(not kw.endswith((" for", " you")) for kw in keywords))

    def test_title_match_preferred_over_h1(self):
        # "task manager app" is an <h1> on /adhd only; "shared task list app"
        # is a title phrase on the homepage.
        candidates = {c["keyword"]: c for c in extract_candidates(PAGES)}
        self.assertEqual(candidates["shared task list app"]["fitLevel"], "title")
        self.assertEqual(candidates["shared task list app"]["matchingPage"], "https://example.com/")
        self.assertEqual(candidates["task manager app"]["fitLevel"], "h1")
        self.assertEqual(candidates["task manager app"]["matchingPage"], "https://example.com/adhd")

    def test_cap(self):
        self.assertLessEqual(len(extract_candidates(PAGES)), 20)

    def test_apostrophe_artifacts_and_boilerplate_dropped(self):
        pages = [{
            "url": "https://x.example/",
            "title": "Frequently Asked Questions",
            "h1": ["Your Family's Task App"],
            "error": None,
        }]
        keywords = [c["keyword"] for c in extract_candidates(pages)]
        self.assertNotIn("family s", keywords)
        self.assertNotIn("family s task", keywords)
        self.assertFalse(any(kw.startswith("frequently") for kw in keywords))
        self.assertIn("task app", keywords)


class ScoreCandidateTest(unittest.TestCase):
    def test_deterministic_score(self):
        candidate = {
            "keyword": "task manager app",
            "matchingPage": "https://example.com/",
            "fitLevel": "title",
        }
        observations = [
            ("google", ["Task Manager App", "task manager app free", "task app"]),
            ("youtube", []),
            ("ecosia", ["task app"]),
        ]
        proposal = score_candidate(candidate, observations)
        # 2 sources responding, 3 distinct suggestions -> demand 20 + 3 = 23
        self.assertEqual(proposal["demandProxy"], {"sourcesResponding": 2, "suggestionsFound": 3})
        # intent transactional ("app") -> +15; title fit -> +25
        self.assertEqual(proposal["intent"], "transactional")
        self.assertEqual(proposal["score"], 23 + 15 + 25)
        self.assertEqual(proposal["matchingPage"], "https://example.com/")
        self.assertIn("2 suggestion source(s)", proposal["reason"])

    def test_no_suggestions_still_scores_fit_and_intent(self):
        candidate = {
            "keyword": "how families plan chores",
            "matchingPage": "https://example.com/x",
            "fitLevel": "h1",
        }
        proposal = score_candidate(candidate, [("google", [])])
        self.assertEqual(proposal["demandProxy"]["sourcesResponding"], 0)
        self.assertEqual(proposal["score"], 0 + 15 + 10)  # informational + h1 fit


class BuildBootstrapTest(unittest.TestCase):
    def fake_fetcher(self, keyword):
        return [("google", [f"{keyword} free", f"{keyword} online"])]

    def test_document_shape_and_ranking(self):
        audit_doc = {"siteUrl": "https://example.com/", "pages": PAGES}
        doc = build_bootstrap(
            audit_doc, [], suggestion_fetcher=self.fake_fetcher, today=date(2026, 12, 16)
        )
        self.assertEqual(doc["generatedAt"], "2026-12-16")
        self.assertEqual(doc["siteUrl"], "https://example.com/")
        self.assertTrue(doc["proposals"])
        scores = [p["score"] for p in doc["proposals"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for proposal in doc["proposals"]:
            self.assertIn("reason", proposal)
            self.assertIn("demandProxy", proposal)

    def test_already_tracked_excluded_and_noted(self):
        audit_doc = {"siteUrl": "https://example.com/", "pages": PAGES}
        doc = build_bootstrap(
            audit_doc,
            ["Shared Task List App"],
            suggestion_fetcher=self.fake_fetcher,
            today=date(2026, 12, 16),
        )
        keywords = [p["keyword"] for p in doc["proposals"]]
        self.assertNotIn("shared task list app", keywords)
        self.assertEqual(doc["alreadyTracked"], ["shared task list app"])

    def test_empty_audit_gives_empty_proposals(self):
        doc = build_bootstrap(
            {"siteUrl": "https://example.com/", "pages": []},
            [],
            suggestion_fetcher=self.fake_fetcher,
            today=date(2026, 12, 16),
        )
        self.assertEqual(doc["proposals"], [])
        self.assertEqual(doc["alreadyTracked"], [])


if __name__ == "__main__":
    unittest.main()
