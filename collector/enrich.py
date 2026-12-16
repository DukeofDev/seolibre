"""Enriched suggestions for SEOLibre (piece 4).

Turns one tracked keyword into many real queries and reads the free
autocomplete endpoints of several sources:

- Alphabet expansion on Google: the keyword itself, keyword + a-z,
  and intent prefixes ("how to", "best", "free").
- Base query on YouTube (ds=yt), DuckDuckGo and Amazon completion.
- Google Canada variants (hl=en/gl=ca and hl=fr/gl=ca) on the base query.

Aggregation is the honest part: suggestions are deduplicated and ranked
by how many expansions/sources they appear in. That frequency is a
demand PROXY, labelled as such everywhere — it is never a search volume.

Every fetch is best-effort: a failing source contributes nothing.
"""

from __future__ import annotations

import json
import string
import urllib.parse
import urllib.request

from intent import add_intents

GOOGLE_SUGGEST_URL = "https://suggestqueries.google.com/complete/search"
DUCKDUCKGO_URL = "https://duckduckgo.com/ac/"
AMAZON_URL = "https://completion.amazon.com/api/2017/suggestions"
ECOSIA_URL = "https://ac.ecosia.org/autocomplete"
BING_URL = "https://www.bing.com/AS/Suggestions"
USER_AGENT = "Mozilla/5.0 (compatible; SEOLibre/1.0)"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
INTENT_PREFIXES = ["how to", "best", "free"]
MAX_ENRICHED = 30


def expansion_queries(keyword):
    """The base query, a-z suffix expansions, and intent prefixes."""
    queries = [keyword]
    queries += [f"{keyword} {letter}" for letter in string.ascii_lowercase]
    queries += [f"{prefix} {keyword}" for prefix in INTENT_PREFIXES]
    return queries


def parse_list_payload(payload):
    """Parse [query, [suggestion, ...]] payloads (Google, YouTube, DuckDuckGo)."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return []
    if isinstance(payload, list) and len(payload) >= 2 and isinstance(payload[1], list):
        return [str(item) for item in payload[1]]
    return []


def parse_ecosia_payload(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return []
    if isinstance(payload, dict):
        return [str(item) for item in payload.get("suggestions", [])]
    return []


def parse_bing_html(html_text):
    """Bing returns an HTML snippet; suggestions live in query="..." attributes."""
    import html as html_module
    import re

    return [
        html_module.unescape(match)
        for match in re.findall(r'query="([^"]+)"', html_text or "")
    ]


def parse_amazon_payload(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return []
    if isinstance(payload, dict):
        return [
            str(item["value"])
            for item in payload.get("suggestions", [])
            if isinstance(item, dict) and item.get("value")
        ]
    return []


def aggregate_suggestions(observations):
    """observations: list of (source_name, [suggestion, ...]).

    Returns the top MAX_ENRICHED suggestions ranked by appearance count
    (across every expansion query and source), then alphabetically.
    A suggestion equal to an observation's own query still counts — the
    endpoints return what people type, we do not filter their answers.
    """
    stats = {}
    for source, suggestions in observations:
        for suggestion in {s.strip().lower() for s in suggestions if s.strip()}:
            entry = stats.setdefault(suggestion, {"appearances": 0, "sources": set()})
            entry["appearances"] += 1
            entry["sources"].add(source)
    ranked = [
        {
            "text": text,
            "appearances": entry["appearances"],
            "sources": sorted(entry["sources"]),
        }
        for text, entry in stats.items()
    ]
    ranked.sort(key=lambda item: (-item["appearances"], item["text"]))
    return ranked[:MAX_ENRICHED]


def mark_new(enriched, previous_texts):
    """Flag suggestions that were absent from the previous run."""
    for item in enriched:
        item["isNew"] = item["text"] not in previous_texts
    return enriched


def _fetch_text(url, params, user_agent=USER_AGENT):
    full_url = url + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(full_url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_bing(keyword):
    import secrets

    raw = _fetch_text(
        BING_URL,
        {
            "pt": "page.home",
            "mkt": "en-us",
            "qry": keyword,
            "cp": len(keyword),
            "cvid": secrets.token_hex(16).upper(),
        },
        user_agent=BROWSER_USER_AGENT,
    )
    return parse_bing_html(raw)


def fetch_google_family(keyword, extra_params, source_name, queries, observations):
    for query in queries:
        try:
            raw = _fetch_text(GOOGLE_SUGGEST_URL, {"client": "firefox", "q": query, **extra_params})
            observations.append((source_name, parse_list_payload(raw)))
        except Exception:
            pass


def enrich_keyword(keyword, previous_texts=None):
    """Collect enriched suggestions for one keyword from all sources."""
    observations = []
    expansions = expansion_queries(keyword)
    fetch_google_family(keyword, {}, "google", expansions, observations)
    fetch_google_family(keyword, {"ds": "yt"}, "youtube", [keyword], observations)
    fetch_google_family(keyword, {"hl": "en", "gl": "ca"}, "google-ca-en", [keyword], observations)
    fetch_google_family(keyword, {"hl": "fr", "gl": "ca"}, "google-ca-fr", [keyword], observations)
    try:
        raw = _fetch_text(DUCKDUCKGO_URL, {"q": keyword, "type": "list"})
        observations.append(("duckduckgo", parse_list_payload(raw)))
    except Exception:
        pass
    try:
        raw = _fetch_text(
            AMAZON_URL,
            {"mid": "ATVPDKIKX0DER", "alias": "aps", "prefix": keyword},
        )
        observations.append(("amazon", parse_amazon_payload(raw)))
    except Exception:
        pass
    try:
        raw = _fetch_text(ECOSIA_URL, {"q": keyword})
        observations.append(("ecosia", parse_ecosia_payload(raw)))
    except Exception:
        pass
    try:
        observations.append(("bing", fetch_bing(keyword)))
    except Exception:
        pass
    enriched = aggregate_suggestions(observations)
    enriched = mark_new(enriched, previous_texts or set())
    # Piece 8: transparent intent label per suggestion (see intent.py).
    # The field is additive — consumers must tolerate its absence in
    # signals written before piece 8.
    return add_intents(enriched)
