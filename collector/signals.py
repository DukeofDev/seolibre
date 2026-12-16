"""Keyword signals for SEOLibre (piece 3).

Free sources only:
- Google autocomplete suggestions (what people actually type)
- Etsy autocomplete suggestions (same idea; Etsy sometimes bot-walls
  automated clients, in which case the source is recorded as unavailable
  and everything else still works)
- Google Trends relative interest, via the optional pytrends package.
  Trends is ALWAYS relative interest (0-100), never a search volume.
- Google Trends related queries (piece 8), via the same optional
  pytrends package: what people search alongside a tracked keyword.
  pytrends is unofficial and Trends is aggressively rate-limited, so
  this field is absent on many runs — that is reported honestly by
  simply not being there, never by inventing queries.

Every fetch is best-effort: a failing source degrades to an empty entry,
never an exception that could break the Search Console collection.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

GOOGLE_SUGGEST_URL = "https://suggestqueries.google.com/complete/search"
ETSY_SUGGEST_URL = "https://www.etsy.com/search/suggestions"
USER_AGENT = "Mozilla/5.0 (compatible; SEOLibre/1.0)"
MAX_SUGGESTIONS = 10


def parse_google_suggestions(payload):
    """Parse the Google suggest response: [query, [suggestion, ...], ...]."""
    if not isinstance(payload, list) or len(payload) < 2:
        return []
    return [str(item) for item in payload[1]][:MAX_SUGGESTIONS]


def parse_etsy_suggestions(payload):
    """Parse Etsy's suggestions response if it is JSON; [] otherwise.

    Etsy often answers automated clients with an HTML bot-wall page
    instead of JSON; callers pass raw text and get [] for non-JSON.
    """
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return []
    if isinstance(payload, dict):
        items = payload.get("results") or payload.get("suggestions") or []
        names = []
        for item in items:
            if isinstance(item, dict) and item.get("name"):
                names.append(str(item["name"]))
            elif isinstance(item, str):
                names.append(item)
        return names[:MAX_SUGGESTIONS]
    if isinstance(payload, list):
        return parse_google_suggestions(payload)
    return []


def build_signals(run_date, entries):
    """Assemble signals.json. Each entry: keyword, googleSuggestions,
    etsySuggestions, etsyStatus ("ok" | "unavailable"), trendsInterest
    (list of {date, value} or None), trendsRelated ({top, rising} lists
    of {query, value}, or None when Trends did not answer this run)."""
    return {"generatedDate": run_date, "keywords": entries}


def _fetch_json(url, params):
    full_url = url + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(full_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_google_suggestions(keyword):
    try:
        raw = _fetch_json(GOOGLE_SUGGEST_URL, {"client": "firefox", "q": keyword})
        return parse_google_suggestions(json.loads(raw))
    except Exception:
        return []


def fetch_etsy_suggestions(keyword):
    """Returns (suggestions, status)."""
    try:
        raw = _fetch_json(ETSY_SUGGEST_URL, {"search_query": keyword})
        suggestions = parse_etsy_suggestions(raw)
        return suggestions, "ok" if suggestions else "unavailable"
    except Exception:
        return [], "unavailable"


def fetch_trends_interest(keyword):
    """Relative interest over the last 3 months via pytrends, or None.

    pytrends is an unofficial client and is frequently rate-limited;
    None means 'not available this run', which the dashboard shows
    honestly instead of inventing a number.
    """
    try:
        from pytrends.request import TrendReq

        pytrends = TrendReq(hl="en-US", tz=300)
        pytrends.build_payload([keyword], timeframe="today 3-m")
        frame = pytrends.interest_over_time()
        if frame is None or frame.empty:
            return None
        series = frame[keyword]
        return [
            {"date": index.date().isoformat(), "value": int(value)}
            for index, value in series.items()
        ]
    except Exception:
        return None


MAX_RELATED_QUERIES = 10


def _related_rows(frame):
    """Normalize one pytrends related-queries frame to [{query, value}].

    Accepts a pandas DataFrame (what pytrends really returns) or a plain
    list of dicts (what tests inject). Capped at MAX_RELATED_QUERIES.
    """
    if frame is None:
        return []
    if hasattr(frame, "to_dict"):
        try:
            records = frame.to_dict("records")
        except Exception:
            return []
    elif isinstance(frame, list):
        records = frame
    else:
        return []
    rows = []
    for record in records:
        if not isinstance(record, dict) or not record.get("query"):
            continue
        value = record.get("value", 0)
        try:
            value = int(value)
        except (TypeError, ValueError):
            value = str(value)  # e.g. pytrends' "Breakout" for rising queries
        rows.append({"query": str(record["query"]), "value": value})
    return rows[:MAX_RELATED_QUERIES]


def parse_related_queries(related, keyword):
    """Shape pytrends.related_queries() output for one keyword.

    Returns {"top": [...], "rising": [...]} or None when there is
    nothing usable — Trends rate-limits often, and None ('not available
    this run') is the honest answer, same as fetch_trends_interest.
    """
    if not isinstance(related, dict):
        return None
    entry = related.get(keyword)
    if not isinstance(entry, dict):
        return None
    top = _related_rows(entry.get("top"))
    rising = _related_rows(entry.get("rising"))
    if not top and not rising:
        return None
    return {"top": top, "rising": rising}


def fetch_trends_related(keyword):
    """Related Trends queries for a keyword via pytrends, or None.

    Fully best-effort: pytrends is unofficial and frequently
    rate-limited (HTTP 429), so any failure returns None and the
    keyword's signals entry simply has no trendsRelated data.
    """
    try:
        from pytrends.request import TrendReq

        pytrends = TrendReq(hl="en-US", tz=300)
        pytrends.build_payload([keyword], timeframe="today 3-m")
        return parse_related_queries(pytrends.related_queries(), keyword)
    except Exception:
        return None


def collect_signals(keywords, run_date, google_fetcher=None, etsy_fetcher=None, trends_fetcher=None, related_fetcher=None):
    google_fetcher = google_fetcher or fetch_google_suggestions
    etsy_fetcher = etsy_fetcher or fetch_etsy_suggestions
    trends_fetcher = trends_fetcher or fetch_trends_interest
    related_fetcher = related_fetcher or fetch_trends_related
    entries = []
    for keyword in keywords:
        etsy_suggestions, etsy_status = etsy_fetcher(keyword)
        entries.append(
            {
                "keyword": keyword,
                "googleSuggestions": google_fetcher(keyword),
                "etsySuggestions": etsy_suggestions,
                "etsyStatus": etsy_status,
                "trendsInterest": trends_fetcher(keyword),
                "trendsRelated": related_fetcher(keyword),
            }
        )
    return build_signals(run_date, entries)
