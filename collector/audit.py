"""Site audit for SEOLibre (piece 9).

A public crawl of the site itself — NO Search Console access needed.
It reads what any visitor (or search engine) can read: robots.txt,
sitemap.xml and the pages' HTML, then runs a fixed list of transparent
checks (titles, descriptions, headings, thin content, structured
data...). Every check is a documented rule below; the audit invents
nothing — a page that cannot be fetched is recorded as an issue, never
silently skipped, and the crawl never raises: worst case it returns a
document whose issues say what went wrong.

Which URL is audited (derive_site_url):
- an explicit SITE_URL override wins when provided;
- a domain property ("sc-domain:example.com") becomes
  "https://example.com/";
- a URL-prefix property ("https://example.com/") is used as-is.

The crawl is polite: a descriptive User-Agent, a timeout on every
request, and a hard cap of MAX_PAGES pages.

Design for testability: extraction and checks are pure functions over
HTML strings and page dicts; the HTTP fetcher is injected.
"""

from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree
from datetime import date
from html.parser import HTMLParser

USER_AGENT = (
    "SEOLibre/1.0 (+https://github.com/DukeofDev/seolibre) site audit"
)
FETCH_TIMEOUT = 15
MAX_PAGES = 50
MAX_CHILD_SITEMAPS = 10

TITLE_MIN_LENGTH = 10
TITLE_MAX_LENGTH = 60
META_MAX_LENGTH = 160
THIN_CONTENT_WORDS = 300


# ------------------------------------------------------------------ site URL

def derive_site_url(property_url, site_url_override=None):
    """Resolve the public site URL to audit (see module docstring)."""
    if site_url_override:
        return _with_trailing_slash(site_url_override.strip())
    if property_url.startswith("sc-domain:"):
        domain = property_url[len("sc-domain:"):].strip().strip("/")
        return f"https://{domain}/"
    return _with_trailing_slash(property_url.strip())


def _with_trailing_slash(url):
    parts = urllib.parse.urlsplit(url)
    if not parts.path:
        return url.rstrip("/") + "/"
    return url


# ------------------------------------------------------------------ fetching

def default_fetcher(url):
    """Fetch a URL as text. Raises on any HTTP/network failure."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def _safe_fetch(fetcher, url):
    try:
        return fetcher(url)
    except Exception:  # noqa: BLE001 - a missing file is a finding, not a crash
        return None


# ------------------------------------------------------------------ robots

def parse_robots_sitemaps(robots_text):
    """Sitemap URLs declared in robots.txt (the `Sitemap:` lines)."""
    urls = []
    for line in (robots_text or "").splitlines():
        if line.strip().lower().startswith("sitemap:"):
            urls.append(line.split(":", 1)[1].strip())
    return urls


def robots_blocks_all(robots_text):
    """True when robots.txt disallows everything for user-agent *.

    Simple group parser: rules apply to the group(s) whose agent list
    contains `*`; a bare `Disallow: /` in that group blocks the whole
    site unless an `Allow: /` overrides it.
    """
    if not robots_text:
        return False
    agents = []
    disallows_all = False
    allows_root = False
    in_rules = False
    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        field, value = (part.strip() for part in line.split(":", 1))
        field = field.lower()
        if field == "user-agent":
            if in_rules:  # a new group starts after rules began
                agents, disallows_all, allows_root, in_rules = [], False, False, False
            agents.append(value.lower())
        elif field in ("disallow", "allow") and "*" in agents:
            in_rules = True
            if field == "disallow" and value == "/":
                disallows_all = True
            if field == "allow" and value == "/":
                allows_root = True
    return disallows_all and not allows_root


# ------------------------------------------------------------------ sitemaps

def _local_name(tag):
    return tag.rsplit("}", 1)[-1]


def parse_sitemap(xml_text):
    """Parse one sitemap document.

    Returns (kind, urls): kind is "index" (urls are child sitemaps),
    "urlset" (urls are pages) or None when the document is unusable.
    Namespaces are ignored — tags are matched by local name.
    """
    if not xml_text:
        return None, []
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return None, []
    kind = {"sitemapindex": "index", "urlset": "urlset"}.get(_local_name(root.tag))
    if kind is None:
        return None, []
    urls = []
    for element in root.iter():
        if _local_name(element.tag) == "loc" and element.text:
            urls.append(element.text.strip())
    return kind, urls


def collect_sitemap_urls(site_url, robots_text, fetcher):
    """All page URLs declared by the site's sitemaps (possibly none).

    Candidates: the Sitemap: lines of robots.txt, then /sitemap.xml.
    A sitemap index is followed one level (capped)."""
    candidates = parse_robots_sitemaps(robots_text)
    default_sitemap = urllib.parse.urljoin(site_url, "/sitemap.xml")
    if default_sitemap not in candidates:
        candidates.append(default_sitemap)
    page_urls = []
    seen = set()
    for candidate in candidates:
        kind, urls = parse_sitemap(_safe_fetch(fetcher, candidate))
        if kind == "urlset":
            for url in urls:
                if url not in seen:
                    seen.add(url)
                    page_urls.append(url)
        elif kind == "index":
            for child in urls[:MAX_CHILD_SITEMAPS]:
                child_kind, child_urls = parse_sitemap(_safe_fetch(fetcher, child))
                if child_kind == "urlset":
                    for url in child_urls:
                        if url not in seen:
                            seen.add(url)
                            page_urls.append(url)
    return page_urls


# ------------------------------------------------------------------ page extraction

class _PageParser(HTMLParser):
    """Extract the auditable facts from one HTML document."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.meta_description = None
        self.canonical = None
        self.h1_texts = []
        self.links = []
        self.has_structured_data = False
        self.text_parts = []
        self._in_title = False
        self._h1_buffer = None
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag in ("script", "style", "noscript"):
            if tag == "script" and attributes.get("type") == "application/ld+json":
                self.has_structured_data = True
            self._skip_depth += 1
        elif tag == "h1":
            self._h1_buffer = []
        elif tag == "meta":
            if (attributes.get("name") or "").lower() == "description":
                self.meta_description = attributes.get("content") or ""
        elif tag == "link":
            if "canonical" in (attributes.get("rel") or "").lower().split():
                self.canonical = attributes.get("href")
        elif tag == "a":
            href = attributes.get("href")
            if href:
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in ("script", "style", "noscript"):
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag == "h1" and self._h1_buffer is not None:
            self.h1_texts.append(" ".join("".join(self._h1_buffer).split()))
            self._h1_buffer = None

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._in_title:
            self.title_parts.append(data)
        if self._h1_buffer is not None:
            self._h1_buffer.append(data)
        self.text_parts.append(data)


def extract_page(html_text, page_url):
    """Pure: HTML string + its URL -> the page dict used by the checks.

    wordCount is a rough count of visible text words (script/style
    excluded) — good enough for the thin-content rule, documented as
    approximate.
    """
    parser = _PageParser()
    parser.feed(html_text or "")
    parser.close()
    page_host = urllib.parse.urlsplit(page_url).netloc
    internal_links = 0
    for href in parser.links:
        absolute = urllib.parse.urljoin(page_url, href)
        if urllib.parse.urlsplit(absolute).netloc == page_host:
            internal_links += 1
    return {
        "url": page_url,
        "title": " ".join("".join(parser.title_parts).split()),
        "metaDescription": (
            " ".join(parser.meta_description.split())
            if parser.meta_description is not None
            else None
        ),
        "h1": parser.h1_texts,
        "wordCount": len(" ".join(parser.text_parts).split()),
        "canonical": parser.canonical,
        "hasStructuredData": parser.has_structured_data,
        "internalLinks": internal_links,
    }


def extract_page_text(html_text):
    """Pure: HTML string -> {"title", "h1", "text"} for phrase checks.

    Same parser as extract_page, but keeps the full visible text
    (script/style excluded, title included) so callers like the weekly
    report's coverage analysis (collector/reports.py) can look for an
    exact phrase in the title, the H1s or the body.
    """
    parser = _PageParser()
    parser.feed(html_text or "")
    parser.close()
    return {
        "title": " ".join("".join(parser.title_parts).split()),
        "h1": parser.h1_texts,
        "text": " ".join(parser.text_parts),
    }


# ------------------------------------------------------------------ checks

def _issue(rule, severity, page, message, suggestion):
    return {
        "rule": rule,
        "severity": severity,
        "page": page,
        "message": message,
        "suggestion": suggestion,
    }


def run_checks(site_url, pages, site_facts):
    """Pure: page dicts + site facts -> the issues list.

    site_facts: {"hasSitemap": bool, "robotsBlocksAll": bool,
    "hasLlmsTxt": bool}. Failed pages appear in `pages` with an
    "error" key and only produce their fetch-failed issue.
    """
    issues = []
    if urllib.parse.urlsplit(site_url).scheme != "https":
        issues.append(_issue(
            "non-https-url", "warning", site_url,
            "The site URL is not HTTPS.",
            "Serve the site over HTTPS and redirect HTTP to it.",
        ))
    if not site_facts.get("hasSitemap"):
        issues.append(_issue(
            "missing-sitemap", "warning", site_url,
            "No sitemap.xml could be read.",
            "Publish a sitemap.xml listing the public pages and declare it in robots.txt.",
        ))
    if site_facts.get("robotsBlocksAll"):
        issues.append(_issue(
            "robots-blocks-all", "warning", site_url,
            "robots.txt disallows crawling of the whole site for every user agent.",
            "Remove the blanket 'Disallow: /' rule for user-agent * unless the site must stay private.",
        ))
    if not site_facts.get("hasLlmsTxt"):
        issues.append(_issue(
            "llms-txt-missing", "info", site_url,
            "No llms.txt file at the site root.",
            "Optional: add an llms.txt describing the site for AI agents.",
        ))

    seen_titles = {}
    for page in pages:
        url = page["url"]
        if page.get("error"):
            issues.append(_issue(
                "page-fetch-failed", "warning", url,
                f"The page could not be fetched ({page['error']}).",
                "Check that the URL is public and the server answers 200.",
            ))
            continue
        title = page.get("title") or ""
        if not title:
            issues.append(_issue(
                "missing-title", "warning", url,
                "The page has no <title>.",
                "Add a unique, descriptive title of roughly 10-60 characters.",
            ))
        else:
            if len(title) > TITLE_MAX_LENGTH:
                issues.append(_issue(
                    "title-too-long", "warning", url,
                    f"The title is {len(title)} characters (over {TITLE_MAX_LENGTH}).",
                    "Shorten the title; search results truncate long titles.",
                ))
            elif len(title) < TITLE_MIN_LENGTH:
                issues.append(_issue(
                    "title-too-short", "warning", url,
                    f"The title is {len(title)} characters (under {TITLE_MIN_LENGTH}).",
                    "Make the title more descriptive; very short titles rarely say what the page offers.",
                ))
            normalized = title.lower()
            if normalized in seen_titles:
                issues.append(_issue(
                    "duplicate-title", "warning", url,
                    f"The title is identical to the one on {seen_titles[normalized]}.",
                    "Give each page its own title describing its own content.",
                ))
            else:
                seen_titles[normalized] = url
        description = page.get("metaDescription")
        if not description:
            issues.append(_issue(
                "missing-meta-description", "warning", url,
                "The page has no meta description.",
                "Add a meta description summarizing the page in under 160 characters.",
            ))
        elif len(description) > META_MAX_LENGTH:
            issues.append(_issue(
                "meta-description-too-long", "warning", url,
                f"The meta description is {len(description)} characters (over {META_MAX_LENGTH}).",
                "Shorten the meta description; search results truncate long ones.",
            ))
        h1s = page.get("h1") or []
        if not h1s:
            issues.append(_issue(
                "missing-h1", "warning", url,
                "The page has no <h1> heading.",
                "Add one <h1> stating the page's main topic.",
            ))
        elif len(h1s) > 1:
            issues.append(_issue(
                "multiple-h1", "warning", url,
                f"The page has {len(h1s)} <h1> headings.",
                "Keep a single <h1> per page and demote the others to <h2>.",
            ))
        if page.get("wordCount", 0) < THIN_CONTENT_WORDS:
            issues.append(_issue(
                "thin-content", "warning", url,
                f"The page has roughly {page.get('wordCount', 0)} words of visible text (under {THIN_CONTENT_WORDS}).",
                "Expand the page with genuinely useful content, or merge it into a stronger page.",
            ))

    homepage = next((p for p in pages if p["url"] == site_url), pages[0] if pages else None)
    if homepage is not None and not homepage.get("error") and not homepage.get("hasStructuredData"):
        issues.append(_issue(
            "no-structured-data-homepage", "info", homepage["url"],
            "The homepage has no JSON-LD structured data.",
            "Optional: add JSON-LD (e.g. Organization or WebSite) to help engines understand the site.",
        ))
    return issues


# ------------------------------------------------------------------ crawl

def run_audit(site_url, fetcher=None, today=None):
    """Crawl the site and build the audit.json document. Never raises
    for fetch problems: they are recorded as issues instead."""
    fetcher = fetcher or default_fetcher
    today = today or date.today()

    robots_text = _safe_fetch(fetcher, urllib.parse.urljoin(site_url, "/robots.txt"))
    page_urls = collect_sitemap_urls(site_url, robots_text, fetcher)
    has_sitemap = bool(page_urls)
    if not has_sitemap:
        # Fallback: the homepage and the same-host links it exposes.
        homepage_html = _safe_fetch(fetcher, site_url)
        page_urls = [site_url]
        if homepage_html:
            parser = _PageParser()
            parser.feed(homepage_html)
            parser.close()
            host = urllib.parse.urlsplit(site_url).netloc
            for href in parser.links:
                absolute = urllib.parse.urljoin(site_url, href)
                parts = urllib.parse.urlsplit(absolute)
                if parts.netloc == host and parts.scheme in ("http", "https"):
                    clean = urllib.parse.urlunsplit(parts._replace(fragment=""))
                    if clean not in page_urls:
                        page_urls.append(clean)

    pages = []
    for url in page_urls[:MAX_PAGES]:
        if url == site_url and not has_sitemap and homepage_html:
            html_text, error = homepage_html, None
        else:
            try:
                html_text, error = fetcher(url), None
            except Exception as exc:  # noqa: BLE001 - recorded as an issue
                html_text, error = None, f"{type(exc).__name__}: {exc}"
        if error is not None:
            pages.append({"url": url, "error": error})
        else:
            pages.append(extract_page(html_text, url))

    site_facts = {
        "hasSitemap": has_sitemap,
        "robotsBlocksAll": robots_blocks_all(robots_text),
        "hasLlmsTxt": _safe_fetch(fetcher, urllib.parse.urljoin(site_url, "/llms.txt")) is not None,
    }
    issues = run_checks(site_url, pages, site_facts)
    return {
        "siteUrl": site_url,
        "auditedAt": today.isoformat(),
        "pagesAudited": len(pages),
        "summary": {
            "warnings": sum(1 for i in issues if i["severity"] == "warning"),
            "infos": sum(1 for i in issues if i["severity"] == "info"),
        },
        "issues": issues,
        "pages": pages,
    }
