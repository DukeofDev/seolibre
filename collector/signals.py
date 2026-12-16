"""Keyword signals for SEOLibre (piece 3).

Free sources only:
- Google autocomplete suggestions (what people actually type)
- Etsy autocomplete suggestions (same idea; Etsy sometimes bot-walls
  automated clients, in which case the source is recorded as unavailable
  and everything else still works)
- Google Trends relative interest, via the optional pytrends package.
  Trends is ALWAYS relative interest (0-100), never a search volume.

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
    (list of {date, value} or None)."""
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


def collect_signals(keywords, run_date, google_fetcher=None, etsy_fetcher=None, trends_fetcher=None):
    google_fetcher = google_fetcher or fetch_google_suggestions
    etsy_fetcher = etsy_fetcher or fetch_etsy_suggestions
    trends_fetcher = trends_fetcher or fetch_trends_interest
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
            }
        )
    return build_signals(run_date, entries)
