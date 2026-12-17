"""Weekly reports for SEOLibre (piece 11).

Once a week (Sundays, after the daily collection), this module reads
what the collector has accumulated in a data repository and writes a
dated analysis report back into it:

  reports/YYYY-MM-DD.json   the structured report
  reports/YYYY-MM-DD.md     the same report, human-readable
  reports/index.json        every report date, newest first
  reports/latest.json       a copy of the newest report

Report contents (see docs/spec-v1.md, piece 11):
  overview     last 7 days vs the previous 7 days, from history
  signals      per tracked keyword, latest vs previous signals snapshot
  opportunities  the head of opportunities.json
  audit        current audit issues, and new/resolved vs the PREVIOUS
               REPORT (the data repo only keeps the latest audit.json,
               so each report stores the issues it saw)
  coverage     a fresh public crawl (the audit module's crawler):
               is each tracked keyword's exact phrase in the title,
               an H1 or only the body of its best-matching page?
  actions      rules-based proposals derived from the sections above

The report PROPOSES, it never acts: it does not edit the site and it
never touches tracked_keywords.json. Every section degrades honestly —
a short history says "not enough data yet", a missing file says so,
and no number is ever invented. Suggestion frequencies remain a
demand proxy, never a search volume.

Configuration (environment, all names in English):
  OUTPUT_DIR   directory of the (private) data repo checkout
  REPORT_DATE  optional YYYY-MM-DD override (default: today)
  SITE_URL     optional override for the coverage crawl

Design for testability: computations are pure functions over parsed
JSON documents; the HTTP fetcher is injected, like in audit.py.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import audit as audit_module  # noqa: E402

PERIOD_DAYS = 7
TOP_LIMIT = 5
MAX_ACTIONS = 10


# ------------------------------------------------------------------ io

def read_json(path, default):
    if Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return default


def write_json(path, payload):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


# ------------------------------------------------------------------ overview

def sum_period(rows):
    """Totals over history rows. CTR is a fraction (0-1); the average
    position is weighted by impressions — the same math as the MCP
    server and the dashboard."""
    clicks = sum(int(row.get("clicks", 0)) for row in rows)
    impressions = sum(int(row.get("impressions", 0)) for row in rows)
    return {
        "clicks": clicks,
        "impressions": impressions,
        "ctr": round(clicks / impressions, 4) if impressions else 0.0,
        "avgPosition": (
            round(
                sum(float(row.get("position", 0.0)) * int(row.get("impressions", 0)) for row in rows)
                / impressions,
                1,
            )
            if impressions
            else 0.0
        ),
    }


def _period_block(rows):
    if not rows:
        return None
    return {
        "startDate": rows[0].get("date"),
        "endDate": rows[-1].get("date"),
        "days": len(rows),
        "totals": sum_period(rows),
    }


def _change_percent(current, previous):
    if not previous:
        return None
    return round(100.0 * (current - previous) / previous, 1)


def build_overview(history_rows):
    """Last PERIOD_DAYS days vs the PERIOD_DAYS days before them.

    Honest states: with fewer than PERIOD_DAYS days there is no current
    period to speak of; with fewer than 2 * PERIOD_DAYS the previous
    period is partial and the note says so.
    """
    rows = sorted(history_rows or [], key=lambda row: row.get("date", ""))
    current_rows = rows[-PERIOD_DAYS:]
    previous_rows = rows[-2 * PERIOD_DAYS : -PERIOD_DAYS] if len(rows) > PERIOD_DAYS else []
    current = _period_block(current_rows)
    previous = _period_block(previous_rows)
    if current is None:
        return {
            "currentPeriod": None,
            "previousPeriod": None,
            "changePercent": None,
            "enoughData": False,
            "note": "No Search Console history yet — the daily collector has not written any day.",
        }
    if previous is None:
        note = (
            f"Not enough data yet: only {len(rows)} day(s) of history, so there is "
            f"no previous {PERIOD_DAYS}-day period to compare against."
        )
        return {
            "currentPeriod": current,
            "previousPeriod": None,
            "changePercent": None,
            "enoughData": False,
            "note": note,
        }
    change = {
        key: _change_percent(current["totals"][key], previous["totals"][key])
        for key in ("clicks", "impressions", "ctr", "avgPosition")
    }
    enough = len(rows) >= 2 * PERIOD_DAYS
    note = None
    if not enough:
        note = (
            f"Partial comparison: the previous period has only {len(previous_rows)} "
            f"of {PERIOD_DAYS} days — the site is new and history is still accumulating."
        )
    return {
        "currentPeriod": current,
        "previousPeriod": previous,
        "changePercent": change,
        "enoughData": enough,
        "note": note,
    }


# ------------------------------------------------------------------ signals

def latest_trends_value(entry):
    """Last point of the Trends interest series, or None when Trends
    did not answer (the field is a list of {date, value} or None)."""
    series = (entry or {}).get("trendsInterest")
    if not series:
        return None
    return series[-1].get("value")


def _top_enriched(entry):
    suggestions = (entry or {}).get("enrichedSuggestions") or []
    if not suggestions:
        return None
    top = max(suggestions, key=lambda item: item.get("appearances", 0))
    return {"text": top.get("text"), "appearances": top.get("appearances", 0)}


def compare_signals(latest_doc, previous_doc):
    """Per tracked keyword: latest signals vs the previous snapshot.

    Suggestion counts and Trends values only — frequencies are a
    demand proxy, never a volume, here as everywhere in SEOLibre.
    """
    previous_by_keyword = {
        entry.get("keyword"): entry
        for entry in (previous_doc or {}).get("keywords", [])
    }
    keywords = []
    for entry in (latest_doc or {}).get("keywords", []):
        keyword = entry.get("keyword")
        previous = previous_by_keyword.get(keyword)
        trends_latest = latest_trends_value(entry)
        trends_previous = latest_trends_value(previous) if previous else None
        keywords.append(
            {
                "keyword": keyword,
                "trendsLatest": trends_latest,
                "trendsPrevious": trends_previous,
                "trendsChange": (
                    trends_latest - trends_previous
                    if trends_latest is not None and trends_previous is not None
                    else None
                ),
                "googleSuggestions": len(entry.get("googleSuggestions") or []),
                "googleSuggestionsPrevious": (
                    len(previous.get("googleSuggestions") or [])
                    if previous
                    else None
                ),
                "newSuggestions": [
                    item.get("text")
                    for item in entry.get("enrichedSuggestions") or []
                    if item.get("isNew")
                ],
                "topEnriched": _top_enriched(entry),
                "topEnrichedPrevious": _top_enriched(previous) if previous else None,
            }
        )
    return {
        "latestDate": (latest_doc or {}).get("generatedDate"),
        "previousDate": (previous_doc or {}).get("generatedDate"),
        "keywords": keywords,
    }


def pick_previous_signals_snapshot(data_dir, latest_date_text):
    """The signals snapshot to compare against: the newest one dated
    before the latest document, preferring one at least ~7 days old."""
    signals_dir = Path(data_dir) / "signals"
    if not signals_dir.is_dir() or not latest_date_text:
        return None
    try:
        latest_date = date.fromisoformat(latest_date_text)
    except ValueError:
        return None
    dated = []
    for path in signals_dir.glob("*.json"):
        try:
            dated.append((date.fromisoformat(path.stem), path))
        except ValueError:
            continue
    earlier = [(day, path) for day, path in dated if day < latest_date]
    if not earlier:
        return None
    target = latest_date - timedelta(days=PERIOD_DAYS)
    week_old = [(day, path) for day, path in earlier if day <= target]
    chosen = max(week_old or earlier, key=lambda item: item[0])
    return read_json(chosen[1], None)


# ------------------------------------------------------------------ opportunities

def top_opportunities(opportunities_doc, limit=TOP_LIMIT):
    if not opportunities_doc:
        return None
    ctr = opportunities_doc.get("ctrOpportunities") or {}
    return {
        "generatedDate": opportunities_doc.get("generatedDate"),
        "strikingDistance": (opportunities_doc.get("strikingDistance") or [])[:limit],
        "ctrOpportunities": (ctr.get("queries") or [])[:limit],
        "keywordScorecard": (opportunities_doc.get("keywordScorecard") or [])[:limit],
        "suggestedKeywords": (opportunities_doc.get("suggestedKeywords") or [])[:limit],
        "cannibalizationCount": len(opportunities_doc.get("cannibalization") or []),
    }


# ------------------------------------------------------------------ audit changes

def issue_key(issue):
    return f"{issue.get('rule')}|{issue.get('page')}"


def compare_audit(audit_doc, previous_report):
    """Current audit issues, plus new/resolved vs the previous report.

    Returns None when there is no audit document at all. `changes` is
    None on the first report (nothing to compare against yet).
    """
    if not audit_doc:
        return None
    issues = audit_doc.get("issues") or []
    section = {
        "siteUrl": audit_doc.get("siteUrl"),
        "auditedAt": audit_doc.get("auditedAt"),
        "pagesAudited": audit_doc.get("pagesAudited"),
        "warnings": sum(1 for i in issues if i.get("severity") == "warning"),
        "infos": sum(1 for i in issues if i.get("severity") == "info"),
        "issues": issues,
        "changes": None,
    }
    previous_issues = ((previous_report or {}).get("audit") or {}).get("issues")
    if previous_issues is not None:
        current_keys = {issue_key(i) for i in issues}
        previous_keys = {issue_key(i) for i in previous_issues}
        section["changes"] = {
            "new": [i for i in issues if issue_key(i) not in previous_keys],
            "resolved": [i for i in previous_issues if issue_key(i) not in current_keys],
        }
    return section


# ------------------------------------------------------------------ coverage

def normalize_text(text):
    """Lowercase, unify apostrophes, drop punctuation, collapse spaces —
    so an exact-phrase check is about the words, not the typography."""
    text = (text or "").lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"[^a-z0-9\s']", " ", text)
    return " ".join(text.split())


def count_phrase(normalized_phrase, normalized_text):
    if not normalized_phrase or not normalized_text:
        return 0
    pattern = r"(?<!\w)" + re.escape(normalized_phrase) + r"(?!\w)"
    return len(re.findall(pattern, normalized_text))


def check_keyword_coverage(keyword, pages):
    """Verdict for one tracked keyword against crawled page facts.

    pages: [{"url", "title", "h1": [...], "text", "wordCount"}].
    well-covered = the exact phrase is in the best page's title or an
    H1; thin = body text only; no-page = the phrase appears nowhere.
    """
    phrase = normalize_text(keyword)
    best = None
    pages_with_phrase = 0
    for page in pages:
        in_title = count_phrase(phrase, normalize_text(page.get("title"))) > 0
        in_h1 = any(
            count_phrase(phrase, normalize_text(h1)) > 0
            for h1 in page.get("h1") or []
        )
        occurrences = count_phrase(phrase, normalize_text(page.get("text")))
        if occurrences:
            pages_with_phrase += 1
        candidate = {
            "url": page.get("url"),
            "title": page.get("title"),
            "inTitle": in_title,
            "inH1": in_h1,
            "occurrences": occurrences,
            "_rank": (in_title, in_h1, occurrences, page.get("wordCount", 0)),
        }
        if occurrences and (best is None or candidate["_rank"] > best["_rank"]):
            best = candidate
    if best is None:
        return {
            "keyword": keyword,
            "verdict": "no-page",
            "bestPage": None,
            "pagesWithPhrase": 0,
        }
    verdict = "well-covered" if (best["inTitle"] or best["inH1"]) else "thin"
    best.pop("_rank")
    return {
        "keyword": keyword,
        "verdict": verdict,
        "bestPage": best,
        "pagesWithPhrase": pages_with_phrase,
    }


def crawl_pages_for_coverage(site_url, fetcher=None):
    """Fetch the site's pages (sitemap first, homepage fallback) and
    extract title/H1/full text with the audit module's parser."""
    fetcher = fetcher or audit_module.default_fetcher
    robots_text = audit_module._safe_fetch(
        fetcher, urllib.parse.urljoin(site_url, "/robots.txt")
    )
    page_urls = audit_module.collect_sitemap_urls(site_url, robots_text, fetcher)
    if not page_urls:
        page_urls = [site_url]
    pages = []
    pages_failed = 0
    for url in page_urls[: audit_module.MAX_PAGES]:
        html_text = audit_module._safe_fetch(fetcher, url)
        if html_text is None:
            pages_failed += 1
            continue
        facts = audit_module.extract_page_text(html_text)
        pages.append(
            {
                "url": url,
                "title": facts["title"],
                "h1": facts["h1"],
                "text": facts["text"],
                "wordCount": len(facts["text"].split()),
            }
        )
    return pages, pages_failed


def build_coverage(site_url, tracked_keywords, fetcher=None, today=None):
    today = today or date.today()
    pages, pages_failed = crawl_pages_for_coverage(site_url, fetcher)
    return {
        "siteUrl": site_url,
        "checkedAt": today.isoformat(),
        "pagesChecked": len(pages),
        "pagesFailed": pages_failed,
        "keywords": [
            check_keyword_coverage(keyword, pages) for keyword in tracked_keywords
        ],
    }


# ------------------------------------------------------------------ actions

def build_actions(overview, opportunities, audit_section, coverage):
    """Rules-based proposals, in priority order. Proposals only."""
    actions = []
    for entry in (coverage or {}).get("keywords", []):
        if entry["verdict"] == "no-page":
            actions.append(
                {
                    "type": "coverage",
                    "priority": "high",
                    "keyword": entry["keyword"],
                    "text": (
                        f"Give '{entry['keyword']}' a home: no page on the site contains "
                        "the exact phrase. Create a page (or a dedicated section) whose "
                        "title and H1 carry the phrase."
                    ),
                }
            )
    for entry in (coverage or {}).get("keywords", []):
        if entry["verdict"] == "thin":
            best = entry.get("bestPage") or {}
            actions.append(
                {
                    "type": "coverage",
                    "priority": "medium",
                    "keyword": entry["keyword"],
                    "text": (
                        f"Strengthen '{entry['keyword']}': the exact phrase appears only "
                        f"in body text ({best.get('occurrences', 0)}x on {best.get('url')}). "
                        "Put it in that page's title or an H1."
                    ),
                }
            )
    changes = (audit_section or {}).get("changes")
    if changes:
        for issue in changes.get("new", []):
            if issue.get("severity") != "warning":
                continue
            actions.append(
                {
                    "type": "audit",
                    "priority": "medium",
                    "keyword": None,
                    "text": (
                        f"New audit warning on {issue.get('page')}: {issue.get('message')} "
                        f"Suggested fix: {issue.get('suggestion')}"
                    ),
                }
            )
    if opportunities:
        striking = opportunities.get("strikingDistance") or []
        ctr_opps = opportunities.get("ctrOpportunities") or []
        if striking:
            top = striking[0]
            actions.append(
                {
                    "type": "opportunity",
                    "priority": "medium",
                    "keyword": top.get("query"),
                    "text": (
                        f"Striking distance: '{top.get('query')}' sits at position "
                        f"{top.get('position')} with {top.get('impressions')} impressions — "
                        "improving its page could push it onto page one."
                    ),
                }
            )
        elif ctr_opps:
            top = ctr_opps[0]
            actions.append(
                {
                    "type": "opportunity",
                    "priority": "medium",
                    "keyword": top.get("query"),
                    "text": (
                        f"CTR opportunity: '{top.get('query')}' gets "
                        f"{round(100 * top.get('ctr', 0), 1)}% CTR vs ~"
                        f"{round(100 * top.get('expectedCtr', 0))}% expected at its "
                        f"position (about {top.get('potentialClicks')} clicks to gain) — "
                        "review its title and meta description."
                    ),
                }
            )
    return actions[:MAX_ACTIONS]


# ------------------------------------------------------------------ assembly

def load_previous_report(data_dir, report_date_text):
    index = read_json(Path(data_dir) / "reports" / "index.json", None)
    if not index:
        return None
    earlier = [d for d in index.get("reports", []) if d < report_date_text]
    if not earlier:
        return None
    return read_json(Path(data_dir) / "reports" / f"{earlier[0]}.json", None)


def build_report(data_dir, report_date, tracked_keywords, fetcher=None, site_url_override=None):
    data_dir = Path(data_dir)
    meta = read_json(data_dir / "meta.json", {})
    history = read_json(data_dir / "history" / "daily.json", [])
    if isinstance(history, dict):
        history = history.get("rows", [])
    signals_doc = read_json(data_dir / "signals.json", None)
    previous_signals = (
        pick_previous_signals_snapshot(data_dir, signals_doc.get("generatedDate"))
        if signals_doc
        else None
    )
    opportunities_doc = read_json(data_dir / "opportunities.json", None)
    audit_doc = read_json(data_dir / "audit.json", None)
    previous_report = load_previous_report(data_dir, report_date.isoformat())

    property_url = meta.get("property")
    site_url = None
    if audit_doc and audit_doc.get("siteUrl"):
        site_url = audit_doc["siteUrl"]
    elif property_url:
        site_url = audit_module.derive_site_url(property_url, site_url_override)

    coverage = None
    if site_url:
        try:
            coverage = build_coverage(site_url, tracked_keywords, fetcher, report_date)
        except Exception as error:  # noqa: BLE001 - a failed crawl must not kill the report
            print(f"Coverage skipped this run: {error}")

    overview = build_overview(history)
    opportunities = top_opportunities(opportunities_doc)
    audit_section = compare_audit(audit_doc, previous_report)
    return {
        "reportDate": report_date.isoformat(),
        "generatedAt": report_date.isoformat(),
        "property": property_url,
        "siteUrl": site_url,
        "overview": overview,
        "signals": compare_signals(signals_doc, previous_signals),
        "opportunities": opportunities,
        "audit": audit_section,
        "coverage": coverage,
        "actions": build_actions(overview, opportunities, audit_section, coverage),
        "notes": {
            "demandProxy": "Enriched suggestion frequencies are a demand proxy, never a search volume.",
            "proposalsOnly": "Action proposals only — this report changes nothing itself; tracked_keywords.json is never modified by the tool.",
        },
    }


# ------------------------------------------------------------------ markdown

_VERDICT_LABELS = {
    "well-covered": "Well covered",
    "thin": "Thin",
    "no-page": "No page",
}


def _fmt_change(value):
    if value is None:
        return "n/a"
    return f"{value:+.1f}%"


def render_markdown(report):
    lines = [
        f"# SEOLibre weekly report — {report['reportDate']}",
        "",
        f"Property: {report.get('property') or 'unknown'}"
        + (f" — site: {report['siteUrl']}" if report.get("siteUrl") else ""),
        "",
        "## Overview (last 7 days vs previous 7 days)",
        "",
    ]
    overview = report.get("overview") or {}
    current = overview.get("currentPeriod")
    if current is None:
        lines.append(overview.get("note") or "No data yet.")
    else:
        totals = current["totals"]
        lines.append(
            f"Period {current['startDate']} to {current['endDate']} "
            f"({current['days']} days): {totals['clicks']} clicks, "
            f"{totals['impressions']} impressions, CTR {round(100 * totals['ctr'], 1)}%, "
            f"average position {totals['avgPosition']}."
        )
        change = overview.get("changePercent")
        if change:
            lines.append(
                "Change vs previous period: clicks "
                + _fmt_change(change.get("clicks"))
                + ", impressions "
                + _fmt_change(change.get("impressions"))
                + ", CTR "
                + _fmt_change(change.get("ctr"))
                + ", position "
                + _fmt_change(change.get("avgPosition"))
                + "."
            )
        if overview.get("note"):
            lines.append("")
            lines.append(f"_{overview['note']}_")
    lines += ["", "## Keyword coverage", ""]
    coverage = report.get("coverage")
    if not coverage:
        lines.append("Coverage crawl unavailable this week.")
    else:
        lines.append(
            f"{coverage['pagesChecked']} pages checked on {coverage['checkedAt']}."
        )
        lines.append("")
        lines.append("| Keyword | Verdict | Best page | Evidence |")
        lines.append("|---|---|---|---|")
        for entry in coverage.get("keywords", []):
            best = entry.get("bestPage")
            if best:
                evidence = (
                    f"title: {'yes' if best['inTitle'] else 'no'}, "
                    f"H1: {'yes' if best['inH1'] else 'no'}, "
                    f"{best['occurrences']} occurrence(s)"
                )
                lines.append(
                    f"| {entry['keyword']} | {_VERDICT_LABELS.get(entry['verdict'], entry['verdict'])} "
                    f"| {best['url']} | {evidence} |"
                )
            else:
                lines.append(
                    f"| {entry['keyword']} | {_VERDICT_LABELS.get(entry['verdict'], entry['verdict'])} "
                    "| — | exact phrase found nowhere |"
                )
    lines += ["", "## Signals highlights", ""]
    signals = report.get("signals") or {}
    if not signals.get("keywords"):
        lines.append("No signals collected yet.")
    else:
        lines.append(
            f"Latest signals: {signals.get('latestDate') or 'unknown'}"
            + (
                f" (previous snapshot: {signals['previousDate']})"
                if signals.get("previousDate")
                else " (no previous snapshot to compare yet)"
            )
            + "."
        )
        lines.append("")
        for entry in signals["keywords"]:
            bits = []
            if entry.get("trendsLatest") is not None:
                trend = f"Trends {entry['trendsLatest']}/100"
                if entry.get("trendsChange") is not None:
                    trend += f" ({entry['trendsChange']:+d} vs previous snapshot)"
                bits.append(trend)
            bits.append(f"{entry.get('googleSuggestions', 0)} Google suggestions")
            if entry.get("topEnriched"):
                top = entry["topEnriched"]
                bits.append(
                    f"top enriched: \"{top['text']}\" ({top['appearances']} appearances)"
                )
            if entry.get("newSuggestions"):
                bits.append(
                    "new: " + ", ".join(f'"{text}"' for text in entry["newSuggestions"][:3])
                )
            lines.append(f"- **{entry['keyword']}** — " + "; ".join(bits))
    lines += ["", "## Top opportunities", ""]
    opportunities = report.get("opportunities")
    if not opportunities:
        lines.append("No opportunities file yet.")
    else:
        if opportunities.get("strikingDistance"):
            lines.append("Striking distance (position 8-20):")
            for item in opportunities["strikingDistance"]:
                lines.append(
                    f"- {item.get('query')} — position {item.get('position')}, "
                    f"{item.get('impressions')} impressions"
                )
        if opportunities.get("keywordScorecard"):
            lines.append("")
            lines.append("Best keywords (scorecard):")
            for item in opportunities["keywordScorecard"]:
                lines.append(
                    f"- {item.get('query')} — score {item.get('score')} ({item.get('verdict')})"
                )
        if opportunities.get("suggestedKeywords"):
            lines.append("")
            lines.append("Suggested keywords to track (proposal only):")
            for item in opportunities["suggestedKeywords"]:
                lines.append(f"- {item.get('keyword')} — via {item.get('source')}")
        if not (
            opportunities.get("strikingDistance")
            or opportunities.get("keywordScorecard")
            or opportunities.get("suggestedKeywords")
        ):
            lines.append("Nothing flagged this week.")
    lines += ["", "## Site audit changes", ""]
    audit_section = report.get("audit")
    if not audit_section:
        lines.append("No site audit yet.")
    else:
        lines.append(
            f"Latest audit ({audit_section.get('auditedAt')}): "
            f"{audit_section.get('pagesAudited')} pages, "
            f"{audit_section.get('warnings')} warning(s), {audit_section.get('infos')} info(s)."
        )
        changes = audit_section.get("changes")
        if changes is None:
            lines.append("")
            lines.append("First report — no previous audit to compare against.")
        else:
            lines.append("")
            lines.append(f"New since the previous report: {len(changes['new'])}.")
            for issue in changes["new"]:
                lines.append(f"- {issue.get('page')} — {issue.get('message')}")
            lines.append(f"Resolved since the previous report: {len(changes['resolved'])}.")
            for issue in changes["resolved"]:
                lines.append(f"- {issue.get('page')} — {issue.get('message')}")
    lines += ["", "## Action proposals", ""]
    actions = report.get("actions") or []
    if not actions:
        lines.append("No action proposed this week.")
    else:
        for number, action in enumerate(actions, start=1):
            lines.append(f"{number}. [{action['priority']}] {action['text']}")
    lines += [
        "",
        "---",
        "",
        "_Proposals only — this report changes nothing itself. Enriched suggestion "
        "frequencies are a demand proxy, never a search volume._",
        "",
    ]
    return "\n".join(lines)


# ------------------------------------------------------------------ writing

def write_report_files(data_dir, report):
    """Write the dated JSON + Markdown, refresh index.json and
    latest.json. Returns the list of written paths."""
    reports_dir = Path(data_dir) / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_date = report["reportDate"]
    written = []
    json_path = reports_dir / f"{report_date}.json"
    write_json(json_path, report)
    written.append(json_path)
    md_path = reports_dir / f"{report_date}.md"
    md_path.write_text(render_markdown(report), encoding="utf-8")
    written.append(md_path)
    index = read_json(reports_dir / "index.json", {"reports": []})
    dates = sorted(
        set(index.get("reports", [])) | {report_date}, reverse=True
    )
    index_path = reports_dir / "index.json"
    write_json(index_path, {"generatedAt": report_date, "reports": dates})
    written.append(index_path)
    latest_path = reports_dir / "latest.json"
    write_json(latest_path, report)
    written.append(latest_path)
    return written


# ------------------------------------------------------------------ main

def main():
    output_dir = os.environ.get("OUTPUT_DIR", "data-output")
    report_date = (
        date.fromisoformat(os.environ["REPORT_DATE"])
        if os.environ.get("REPORT_DATE")
        else date.today()
    )
    keywords_path = Path(__file__).resolve().parent / "tracked_keywords.json"
    tracked_keywords = json.loads(keywords_path.read_text(encoding="utf-8"))
    report = build_report(
        output_dir,
        report_date,
        tracked_keywords,
        site_url_override=os.environ.get("SITE_URL"),
    )
    written = write_report_files(output_dir, report)
    coverage = report.get("coverage") or {}
    verdicts = {}
    for entry in coverage.get("keywords", []):
        verdicts[entry["verdict"]] = verdicts.get(entry["verdict"], 0) + 1
    print(
        f"Weekly report {report['reportDate']} written "
        f"({len(written)} files): coverage verdicts {verdicts}, "
        f"{len(report.get('actions') or [])} action proposal(s)"
    )


if __name__ == "__main__":
    main()
