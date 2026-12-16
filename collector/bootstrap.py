"""Keyword bootstrap for SEOLibre (piece 9).

Proposes a starter list of keywords to track, computed from the site's
own pages (the audit document) and from what people actually type
(the same free autocomplete sources as the signals). It is a PROPOSAL
only: this module never writes collector/tracked_keywords.json or any
other configuration — a human adopts the list by editing that file.

Candidates are 2-4 word phrases extracted from the audit pages' titles
and <h1> headings, stopword-filtered. Each candidate is then enriched
with the base query only (no a-z expansions, to keep the runtime sane)
across the available suggestion sources, reusing the fetch/parse code
of signals.py and enrich.py, and labelled with the intent heuristic
of intent.py.

Transparent score (0-100-ish, components always reported separately):

  demand proxy  = sourcesResponding * 10 + min(totalSuggestions, 40)
                  where totalSuggestions counts distinct suggestions
                  (deduplicated case-insensitively) across sources.
                  A demand PROXY, never a search volume.
  intent bonus  = transactional 15, informational 15, navigational 6,
                  other 2 — being findable for people who want to act
                  or to learn is worth more than for people who already
                  know a brand by name.
  page-fit bonus = 25 when the phrase appears in an existing page
                  <title>, 10 when it appears only in an <h1>: the
                  site already has a page targeting the phrase.

  score = demand proxy + intent bonus + page-fit bonus

Candidates that are already tracked are excluded from the proposals
and reported separately in `alreadyTracked`.
"""

from __future__ import annotations

import re
from datetime import date

from enrich import (
    AMAZON_URL,
    DUCKDUCKGO_URL,
    ECOSIA_URL,
    GOOGLE_SUGGEST_URL,
    _fetch_text,
    fetch_bing,
    parse_amazon_payload,
    parse_ecosia_payload,
    parse_list_payload,
)
from intent import classify_intent
from signals import fetch_google_suggestions

MAX_CANDIDATES = 20
SUGGESTIONS_CAP = 40
INTENT_BONUS = {"transactional": 15, "informational": 15, "navigational": 6, "other": 2}
TITLE_FIT_BONUS = 25
H1_FIT_BONUS = 10

# Common English function words plus site boilerplate ("frequently
# asked questions" and friends are navigation furniture, not topics).
# An n-gram may not START or END with one (standard edge filtering),
# and a phrase made only of stopwords is dropped entirely. A phrase
# containing a one-letter word is also dropped: it is almost always
# an apostrophe artifact ("family's" -> "family s"), not a real query.
STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for",
    "with", "without", "your", "you", "our", "we", "it", "its", "is",
    "are", "be", "by", "at", "from", "that", "this", "how", "what",
    "why", "when", "where", "which", "who", "do", "does", "can",
    "will", "just", "get", "got", "make", "made", "all", "any",
    "into", "over", "under", "about", "more", "most", "best",
    "have", "has", "already", "frequently", "asked", "faq", "now",
    # French function words: candidate extraction is language-agnostic
    # n-grams, and bilingual sites (the pilot site is EN/FR) otherwise
    # surface French fragments ("propos de", "questions fr") as if
    # they were English queries.
    "de", "des", "du", "la", "le", "les", "et", "en", "au", "aux",
    "un", "une", "pour", "dans", "sur", "qui", "que", "est", "pas",
    "vos", "votre", "nos", "notre", "propos", "questions", "fr",
}


def _normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _ngrams(words, size):
    return [" ".join(words[i:i + size]) for i in range(len(words) - size + 1)]


def extract_candidates(pages, limit=MAX_CANDIDATES):
    """Pure: audit page dicts -> candidate phrases, best first.

    Returns a list of {"keyword", "matchingPage", "fitLevel"} where
    fitLevel is "title" (phrase in a page <title>) or "h1". Ranking:
    number of distinct pages the phrase appears on, then total
    occurrences, then alphabetically — so site-wide themes beat
    one-page accidents.
    """
    stats = {}
    for page in pages:
        if page.get("error"):
            continue
        sources = [("title", page.get("title") or "")]
        sources += [("h1", heading) for heading in page.get("h1") or []]
        seen_on_page = set()
        for fit_level, text in sources:
            words = _normalize(text).split()
            for size in (2, 3, 4):
                for phrase in _ngrams(words, size):
                    parts = phrase.split()
                    if parts[0] in STOPWORDS or parts[-1] in STOPWORDS:
                        continue
                    if all(part in STOPWORDS for part in parts):
                        continue
                    if any(len(part) == 1 for part in parts):
                        continue  # apostrophe artifact, e.g. "family s"
                    entry = stats.setdefault(
                        phrase,
                        {"pages": set(), "occurrences": 0, "titlePage": None, "h1Page": None},
                    )
                    entry["occurrences"] += 1
                    if phrase not in seen_on_page:
                        entry["pages"].add(page["url"])
                        seen_on_page.add(phrase)
                    if fit_level == "title" and entry["titlePage"] is None:
                        entry["titlePage"] = page["url"]
                    if fit_level == "h1" and entry["h1Page"] is None:
                        entry["h1Page"] = page["url"]
    ranked = sorted(
        stats.items(),
        key=lambda item: (-len(item[1]["pages"]), -item[1]["occurrences"], item[0]),
    )
    candidates = []
    for phrase, entry in ranked[:limit]:
        if entry["titlePage"]:
            candidates.append(
                {"keyword": phrase, "matchingPage": entry["titlePage"], "fitLevel": "title"}
            )
        else:
            candidates.append(
                {"keyword": phrase, "matchingPage": entry["h1Page"], "fitLevel": "h1"}
            )
    return candidates


def fetch_candidate_suggestions(keyword):
    """Base-query suggestions for one candidate, from every available
    source. Returns a list of (source_name, [suggestion, ...]) — the
    same observation shape enrich.aggregate_suggestions consumes.
    Best-effort per source: a failing source contributes nothing."""
    observations = [("google", fetch_google_suggestions(keyword))]

    def add(source, url, params, parser):
        try:
            observations.append((source, parser(_fetch_text(url, params))))
        except Exception:  # noqa: BLE001 - best effort per source
            pass

    add("youtube", GOOGLE_SUGGEST_URL, {"client": "firefox", "q": keyword, "ds": "yt"}, parse_list_payload)
    add("google-ca-en", GOOGLE_SUGGEST_URL, {"client": "firefox", "q": keyword, "hl": "en", "gl": "ca"}, parse_list_payload)
    add("google-ca-fr", GOOGLE_SUGGEST_URL, {"client": "firefox", "q": keyword, "hl": "fr", "gl": "ca"}, parse_list_payload)
    add("duckduckgo", DUCKDUCKGO_URL, {"q": keyword, "type": "list"}, parse_list_payload)
    add("amazon", AMAZON_URL, {"mid": "ATVPDKIKX0DER", "alias": "aps", "prefix": keyword}, parse_amazon_payload)
    add("ecosia", ECOSIA_URL, {"q": keyword}, parse_ecosia_payload)
    try:
        observations.append(("bing", fetch_bing(keyword)))
    except Exception:  # noqa: BLE001 - best effort per source
        pass
    return observations


def score_candidate(candidate, observations):
    """Pure: one candidate + its suggestion observations -> the scored
    proposal dict (formula in the module docstring)."""
    sources_responding = 0
    distinct = set()
    for _source, suggestions in observations:
        cleaned = {s.strip().lower() for s in suggestions if s and s.strip()}
        if cleaned:
            sources_responding += 1
        distinct |= cleaned
    total_suggestions = len(distinct)
    demand = sources_responding * 10 + min(total_suggestions, SUGGESTIONS_CAP)
    intent = classify_intent(candidate["keyword"])
    fit_bonus = TITLE_FIT_BONUS if candidate["fitLevel"] == "title" else H1_FIT_BONUS
    score = demand + INTENT_BONUS[intent] + fit_bonus
    reason = (
        f"{sources_responding} suggestion source(s) returned {total_suggestions} "
        f"distinct suggestions; intent: {intent}; "
        + (
            f"already targeted by the title of {candidate['matchingPage']}"
            if candidate["fitLevel"] == "title"
            else f"already an <h1> on {candidate['matchingPage']}"
        )
    )
    return {
        "keyword": candidate["keyword"],
        "score": score,
        "demandProxy": {
            "sourcesResponding": sources_responding,
            "suggestionsFound": total_suggestions,
        },
        "intent": intent,
        "matchingPage": candidate["matchingPage"],
        "reason": reason,
    }


def build_bootstrap(audit_doc, tracked_keywords, suggestion_fetcher=None, today=None):
    """Build the bootstrap.json document from an audit document.

    suggestion_fetcher(candidate) -> [(source, [suggestions])] is
    injectable for tests; the default fetches live suggestions."""
    suggestion_fetcher = suggestion_fetcher or fetch_candidate_suggestions
    today = today or date.today()
    tracked = {keyword.lower() for keyword in tracked_keywords}
    proposals = []
    already_tracked = []
    for candidate in extract_candidates(audit_doc.get("pages", [])):
        if candidate["keyword"] in tracked:
            already_tracked.append(candidate["keyword"])
            continue
        proposals.append(score_candidate(candidate, suggestion_fetcher(candidate["keyword"])))
    proposals.sort(key=lambda item: (-item["score"], item["keyword"]))
    return {
        "generatedAt": today.isoformat(),
        "siteUrl": audit_doc.get("siteUrl"),
        "proposals": proposals,
        "alreadyTracked": already_tracked,
    }
