"""Offline tests for the site audit (piece 9). No network: fixture
HTML strings and an injected fake fetcher."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))

from audit import (  # noqa: E402
    collect_sitemap_urls,
    derive_site_url,
    extract_page,
    parse_robots_sitemaps,
    parse_sitemap,
    robots_blocks_all,
    run_audit,
    run_checks,
)

WORDS = " ".join(["word"] * 320)  # comfortably over the thin-content line


def make_page(url, title="A perfectly fine page title", description="A fine description.",
              h1=None, words=WORDS, structured=True):
    return {
        "url": url,
        "title": title,
        "metaDescription": description,
        "h1": ["Main heading"] if h1 is None else h1,
        "wordCount": len(words.split()),
        "canonical": url,
        "hasStructuredData": structured,
        "internalLinks": 3,
    }


GOOD_FACTS = {"hasSitemap": True, "robotsBlocksAll": False, "hasLlmsTxt": True}


def rules(issues):
    return [issue["rule"] for issue in issues]


class DeriveSiteUrlTest(unittest.TestCase):
    def test_domain_property(self):
        self.assertEqual(
            derive_site_url("sc-domain:example.com"), "https://example.com/"
        )

    def test_url_prefix_property_used_as_is(self):
        self.assertEqual(
            derive_site_url("https://example.com/blog/"), "https://example.com/blog/"
        )
        self.assertEqual(derive_site_url("https://example.com"), "https://example.com/")

    def test_override_wins(self):
        self.assertEqual(
            derive_site_url("sc-domain:example.com", "https://www.example.com"),
            "https://www.example.com/",
        )


class RobotsTest(unittest.TestCase):
    def test_sitemap_lines(self):
        text = "User-agent: *\nDisallow: /tmp\nSitemap: https://example.com/sitemap.xml\n"
        self.assertEqual(parse_robots_sitemaps(text), ["https://example.com/sitemap.xml"])

    def test_blocks_all(self):
        self.assertTrue(robots_blocks_all("User-agent: *\nDisallow: /\n"))
        self.assertFalse(robots_blocks_all("User-agent: *\nDisallow: /admin\n"))
        self.assertFalse(robots_blocks_all("User-agent: googlebot\nDisallow: /\n"))
        self.assertFalse(robots_blocks_all("User-agent: *\nDisallow: /\nAllow: /\n"))
        self.assertFalse(robots_blocks_all(""))
        self.assertFalse(robots_blocks_all(None))


class SitemapTest(unittest.TestCase):
    def test_urlset(self):
        xml = (
            '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            "<url><loc>https://example.com/</loc></url>"
            "<url><loc>https://example.com/about</loc></url></urlset>"
        )
        kind, urls = parse_sitemap(xml)
        self.assertEqual(kind, "urlset")
        self.assertEqual(urls, ["https://example.com/", "https://example.com/about"])

    def test_index(self):
        xml = (
            "<sitemapindex><sitemap><loc>https://example.com/a.xml</loc></sitemap>"
            "<sitemap><loc>https://example.com/b.xml</loc></sitemap></sitemapindex>"
        )
        kind, urls = parse_sitemap(xml)
        self.assertEqual(kind, "index")
        self.assertEqual(len(urls), 2)

    def test_garbage(self):
        self.assertEqual(parse_sitemap("<html>nope</html>"), (None, []))
        self.assertEqual(parse_sitemap(""), (None, []))
        self.assertEqual(parse_sitemap(None), (None, []))

    def test_collect_follows_index(self):
        files = {
            "https://example.com/sitemap.xml": (
                "<sitemapindex><sitemap><loc>https://example.com/pages.xml</loc></sitemap></sitemapindex>"
            ),
            "https://example.com/pages.xml": (
                "<urlset><url><loc>https://example.com/one</loc></url></urlset>"
            ),
        }
        urls = collect_sitemap_urls(
            "https://example.com/", "", lambda url: files[url]
        )
        self.assertEqual(urls, ["https://example.com/one"])


class ExtractPageTest(unittest.TestCase):
    def test_extracts_facts(self):
        html = f"""<html><head>
        <title>  My   Page Title </title>
        <meta name="description" content="Some description here">
        <link rel="canonical" href="https://example.com/page">
        <script type="application/ld+json">{{"@type": "WebSite"}}</script>
        <style>.x {{ color: red; }}</style>
        </head><body>
        <h1>Hello <b>World</b></h1>
        <a href="/other">internal</a>
        <a href="https://elsewhere.example/x">external</a>
        <p>{WORDS}</p>
        <script>var hidden = "words words words";</script>
        </body></html>"""
        page = extract_page(html, "https://example.com/page")
        self.assertEqual(page["title"], "My Page Title")
        self.assertEqual(page["metaDescription"], "Some description here")
        self.assertEqual(page["h1"], ["Hello World"])
        self.assertEqual(page["canonical"], "https://example.com/page")
        self.assertTrue(page["hasStructuredData"])
        self.assertEqual(page["internalLinks"], 1)
        self.assertGreaterEqual(page["wordCount"], 320)
        self.assertLess(page["wordCount"], 340)  # script/style text excluded

    def test_missing_pieces(self):
        page = extract_page("<html><body><p>hi</p></body></html>", "https://example.com/")
        self.assertEqual(page["title"], "")
        self.assertIsNone(page["metaDescription"])
        self.assertEqual(page["h1"], [])
        self.assertFalse(page["hasStructuredData"])


class ChecksTest(unittest.TestCase):
    def test_clean_site_has_no_issues(self):
        issues = run_checks("https://example.com/", [make_page("https://example.com/")], GOOD_FACTS)
        self.assertEqual(issues, [])

    def test_each_page_rule_fires(self):
        pages = [
            make_page("https://example.com/", title=""),
            make_page("https://example.com/long", title="x" * 61),
            make_page("https://example.com/short", title="Tiny"),
            make_page("https://example.com/nometa", description=None),
            make_page("https://example.com/longmeta", description="y" * 161),
            make_page("https://example.com/noh1", h1=[]),
            make_page("https://example.com/twoh1", h1=["One", "Two"]),
            make_page("https://example.com/thin", words="only a few words"),
        ]
        found = rules(run_checks("https://example.com/", pages, GOOD_FACTS))
        for expected in (
            "missing-title", "title-too-long", "title-too-short",
            "missing-meta-description", "meta-description-too-long",
            "missing-h1", "multiple-h1", "thin-content",
        ):
            self.assertIn(expected, found)

    def test_duplicate_titles(self):
        pages = [
            make_page("https://example.com/a", title="Same Title Here"),
            make_page("https://example.com/b", title="same title here"),
            make_page("https://example.com/c", title="Another Title Altogether"),
        ]
        issues = run_checks("https://example.com/", pages, GOOD_FACTS)
        dups = [i for i in issues if i["rule"] == "duplicate-title"]
        self.assertEqual(len(dups), 1)
        self.assertEqual(dups[0]["page"], "https://example.com/b")

    def test_fetch_failure_recorded(self):
        pages = [{"url": "https://example.com/dead", "error": "HTTPError: 500"}]
        issues = run_checks("https://example.com/", pages, GOOD_FACTS)
        self.assertEqual(rules(issues), ["page-fetch-failed"])
        self.assertEqual(issues[0]["severity"], "warning")

    def test_site_level_rules(self):
        facts = {"hasSitemap": False, "robotsBlocksAll": True, "hasLlmsTxt": False}
        page = make_page("http://example.com/", structured=False)
        found = rules(run_checks("http://example.com/", [page], facts))
        for expected in (
            "non-https-url", "missing-sitemap", "robots-blocks-all",
            "llms-txt-missing", "no-structured-data-homepage",
        ):
            self.assertIn(expected, found)


HOME_HTML = f"""<html><head><title>Home Sweet Home Page</title>
<meta name="description" content="The home page.">
<script type="application/ld+json">{{}}</script></head>
<body><h1>Welcome Home</h1><p>{WORDS}</p>
<a href="https://example.com/about">About</a></body></html>"""

ABOUT_HTML = f"""<html><head><title>About This Fine Project</title>
<meta name="description" content="About us."></head>
<body><h1>About Us</h1><p>{WORDS}</p></body></html>"""

SITEMAP_XML = """<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://example.com/</loc></url>
<url><loc>https://example.com/about</loc></url>
<url><loc>https://example.com/dead</loc></url>
</urlset>"""


class RunAuditTest(unittest.TestCase):
    def fake_fetcher(self, url):
        files = {
            "https://example.com/robots.txt": "User-agent: *\nSitemap: https://example.com/sitemap.xml\n",
            "https://example.com/sitemap.xml": SITEMAP_XML,
            "https://example.com/": HOME_HTML,
            "https://example.com/about": ABOUT_HTML,
            "https://example.com/llms.txt": "# Example\n",
        }
        if url in files:
            return files[url]
        raise OSError(f"cannot fetch {url}")

    def test_full_crawl(self):
        doc = run_audit("https://example.com/", fetcher=self.fake_fetcher, today=date(2026, 12, 16))
        self.assertEqual(doc["siteUrl"], "https://example.com/")
        self.assertEqual(doc["auditedAt"], "2026-12-16")
        self.assertEqual(doc["pagesAudited"], 3)
        found = rules(doc["issues"])
        self.assertIn("page-fetch-failed", found)  # /dead recorded, crawl survived
        self.assertNotIn("missing-sitemap", found)
        self.assertNotIn("llms-txt-missing", found)
        self.assertEqual(
            doc["summary"]["warnings"] + doc["summary"]["infos"], len(doc["issues"])
        )
        dead = next(p for p in doc["pages"] if p["url"].endswith("/dead"))
        self.assertIn("error", dead)

    def test_fallback_without_sitemap(self):
        def fetcher(url):
            files = {
                "https://example.com/": HOME_HTML,
                "https://example.com/about": ABOUT_HTML,
            }
            if url in files:
                return files[url]
            raise OSError("missing")

        doc = run_audit("https://example.com/", fetcher=fetcher, today=date(2026, 12, 16))
        self.assertEqual(doc["pagesAudited"], 2)  # homepage + its internal link
        self.assertIn("missing-sitemap", rules(doc["issues"]))


if __name__ == "__main__":
    unittest.main()
