"""Opportunities and keyword analysis for SEOLibre (piece 6).

Pure functions over the collector's own Search Console rows — no
external data. Everything is computed from the user's real queries and
pages, and every heuristic is documented and labelled as one:

- EXPECTED_CTR is a rough industry-average CTR-by-position curve, used
  only as a reference to flag underperforming titles. It is a
  heuristic, not a promise.
- The keyword score (0-100) is a transparent weighted mix, defined in
  keyword_scorecard below. No black box.
"""

from __future__ import annotations

EXPECTED_CTR = {
    1: 0.28,
    2: 0.15,
    3: 0.11,
    4: 0.08,
    5: 0.07,
    6: 0.05,
    7: 0.04,
    8: 0.03,
    9: 0.025,
    10: 0.02,
}
EXPECTED_CTR_DEEP = 0.015
MAX_ITEMS = 20


def expected_ctr(position):
    return EXPECTED_CTR.get(int(round(position)), EXPECTED_CTR_DEEP)


def striking_distance(queries, min_impressions=50):
    """Queries ranking 8-20: close to page one, sorted by impressions."""
    flagged = [
        q
        for q in queries
        if 8 <= q["position"] <= 20 and q["impressions"] >= min_impressions
    ]
    flagged.sort(key=lambda q: -q["impressions"])
    return flagged[:MAX_ITEMS]


def ctr_opportunities(rows, min_impressions=100):
    """Rows whose CTR is far below the reference curve for their position."""
    flagged = []
    for row in rows:
        if row["impressions"] < min_impressions:
            continue
        reference = expected_ctr(row["position"])
        if row["ctr"] < 0.6 * reference:
            flagged.append(
                {
                    **row,
                    "expectedCtr": reference,
                    "potentialClicks": round(row["impressions"] * (reference - row["ctr"])),
                }
            )
    flagged.sort(key=lambda row: -row["potentialClicks"])
    return flagged[:MAX_ITEMS]


def cannibalization(query_pages, min_share=0.15):
    """Queries where two or more of the site's pages split the impressions."""
    by_query = {}
    for row in query_pages:
        by_query.setdefault(row["query"], []).append(row)
    flagged = []
    for query, rows in by_query.items():
        if len(rows) < 2:
            continue
        total = sum(r["impressions"] for r in rows)
        if total == 0:
            continue
        rows_sorted = sorted(rows, key=lambda r: -r["impressions"])
        if rows_sorted[1]["impressions"] / total >= min_share:
            flagged.append(
                {
                    "query": query,
                    "totalImpressions": total,
                    "pages": [
                        {"page": r["page"], "impressions": r["impressions"]}
                        for r in rows_sorted
                    ],
                }
            )
    flagged.sort(key=lambda item: -item["totalImpressions"])
    return flagged[:MAX_ITEMS]


def keyword_scorecard(queries, limit=30):
    """Score every query 0-100 from the site's own data.

    score = 0.5 * demand + 0.3 * position + 0.2 * ctr, where
    demand   = min(impressions, 2000) / 2000 * 100
    position = max(0, (21 - position) / 20) * 100   (position 1 -> 100)
    ctr      = min(ctr / 0.06, 1) * 100             (6% CTR -> 100)
    """
    scored = []
    for q in queries:
        demand = min(q["impressions"], 2000) / 2000 * 100
        position_score = max(0.0, (21 - q["position"]) / 20) * 100
        ctr_score = min(q["ctr"] / 0.06, 1.0) * 100
        score = round(0.5 * demand + 0.3 * position_score + 0.2 * ctr_score, 1)
        if score >= 70:
            verdict = "Strong"
        elif score >= 50:
            verdict = "Grow"
        elif score >= 30:
            verdict = "Watch"
        else:
            verdict = "Weak"
        scored.append(
            {
                **q,
                "score": score,
                "verdict": verdict,
                "isOpportunity": 8 <= q["position"] <= 20 and q["impressions"] >= 200,
            }
        )
    scored.sort(key=lambda q: -q["score"])
    return scored[:limit]


def suggested_keywords(signals_doc, gsc_queries, tracked_keywords, limit=15):
    """New keywords worth tracking, from two honest sources:
    enriched suggestions with strong appearance counts, and the site's
    own high-impression queries that are not tracked yet."""
    tracked = {k.lower() for k in tracked_keywords}
    known_queries = {q["query"].lower() for q in gsc_queries}
    candidates = []
    seen = set()
    for entry in signals_doc.get("keywords", []):
        for item in entry.get("enrichedSuggestions", []):
            text = item["text"].lower()
            if item["appearances"] >= 4 and text not in tracked and text not in seen:
                seen.add(text)
                candidates.append(
                    {
                        "keyword": item["text"],
                        "source": "suggestions",
                        "appearances": item["appearances"],
                    }
                )
    for q in sorted(gsc_queries, key=lambda r: -r["impressions"]):
        text = q["query"].lower()
        if q["impressions"] >= 200 and text not in tracked and text not in seen:
            seen.add(text)
            candidates.append(
                {
                    "keyword": q["query"],
                    "source": "search-console",
                    "impressions": q["impressions"],
                }
            )
    return candidates[:limit]


def build_opportunities(run_date, property_url, queries, pages, query_pages, signals_doc, tracked_keywords):
    return {
        "generatedDate": run_date,
        "property": property_url,
        "notes": {
            "expectedCtr": "Reference CTR-by-position curve (industry heuristic), used only to flag underperformers.",
            "keywordScore": "0-100 = 50% demand (impressions, capped at 2000), 30% position, 20% CTR (capped at 6%).",
        },
        "strikingDistance": striking_distance(queries),
        "ctrOpportunities": {
            "queries": ctr_opportunities(queries),
            "pages": ctr_opportunities(pages),
        },
        "cannibalization": cannibalization(query_pages),
        "keywordScorecard": keyword_scorecard(queries),
        "suggestedKeywords": suggested_keywords(signals_doc, queries, tracked_keywords),
    }
