"""Search-intent classifier for enriched suggestions (piece 8).

A transparent word-marker heuristic — NOT a machine-learning model and
NOT a measurement. It labels each enriched suggestion with one of:

  informational   the searcher wants to learn something
                  ("how to ...", "what is ...", guides, tips, ideas)
  transactional   the searcher wants to get or use something
                  (buy, download, free, an app/tool/generator/template)
  navigational    the searcher wants a specific site or brand
                  (login, sign in, a known brand name)
  other           no marker matched — the honest fallback

How it works (deliberately simple, so anyone can audit it):

- The text is lowercased and split into words; a few multi-word phrases
  ("how to", "sign in", "log in") are matched on the raw text.
- Each category owns a marker list below. A category's score is the
  number of DISTINCT markers found in the text.
- The highest score wins. Ties are broken in the order navigational,
  transactional, informational: a login/brand marker is very specific,
  an action word (download, buy) is a stronger signal than a generic
  learning word.
- No markers at all -> "other". Borderline queries SHOULD land there;
  a wrong confident label is worse than an honest "other".

Known limits, by design: the brand list is short and niche-specific
(the tracked-keywords niches: task apps and sublimation design). Words
like "best", "top" or "vs" are intentionally in NO list — they are
commercial-investigation flavour, not a clear intent on their own, so
"best task manager app" is labelled by its "app" marker instead.
"""

from __future__ import annotations

import re

INTENTS = ("informational", "transactional", "navigational", "other")

# Tie-break order when two categories score the same (see module docstring).
_TIE_BREAK = ("navigational", "transactional", "informational")

INFORMATIONAL_WORDS = {
    "how", "what", "why", "when", "where", "which", "who",
    "guide", "guides", "tutorial", "tutorials",
    "idea", "ideas", "example", "examples",
    "tip", "tips", "meaning", "definition", "explained",
    "difference", "differences", "benefits", "learn",
    "beginner", "beginners", "instructions",
}
INFORMATIONAL_PHRASES = {"how to", "how do", "what is", "what are", "step by step"}

TRANSACTIONAL_WORDS = {
    "buy", "price", "pricing", "cheap", "discount", "coupon", "deal",
    "deals", "sale", "free", "download", "downloads",
    "app", "apps", "tool", "tools", "software",
    "generator", "maker", "builder", "creator", "editor", "converter",
    "template", "templates", "bundle", "pack", "online",
    "shop", "store", "order",
}

NAVIGATIONAL_WORDS = {"login", "website"}
NAVIGATIONAL_PHRASES = {"sign in", "log in", "official site", "official website"}
# Short, niche-specific brand list (task apps + design resources + the
# pilot site's own brand). A brand token alone scores navigational.
NAVIGATIONAL_BRANDS = {
    "trello", "asana", "todoist", "notion", "clickup", "monday",
    "anydo", "ticktick", "canva", "etsy", "considertaskdone",
}
NAVIGATIONAL_BRAND_PHRASES = {"creative fabrica", "design bundles"}

_MARKERS = {
    "informational": (INFORMATIONAL_WORDS, INFORMATIONAL_PHRASES),
    "transactional": (TRANSACTIONAL_WORDS, set()),
    "navigational": (
        NAVIGATIONAL_WORDS | NAVIGATIONAL_BRANDS,
        NAVIGATIONAL_PHRASES | NAVIGATIONAL_BRAND_PHRASES,
    ),
}


def _words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def classify_intent(text):
    """Return one of INTENTS for a suggestion text (see module docstring)."""
    if not text or not isinstance(text, str):
        return "other"
    lowered = " " + text.lower().strip() + " "
    words = set(_words(text))
    scores = {}
    for intent, (word_markers, phrase_markers) in _MARKERS.items():
        score = len(words & word_markers)
        score += sum(1 for phrase in phrase_markers if f" {phrase} " in lowered)
        scores[intent] = score
    best = max(scores.values())
    if best == 0:
        return "other"
    for intent in _TIE_BREAK:
        if scores[intent] == best:
            return intent
    return "other"  # unreachable, kept for clarity


def add_intents(enriched):
    """Attach an `intent` field to each enriched suggestion, in place."""
    for item in enriched:
        item["intent"] = classify_intent(item.get("text", ""))
    return enriched
