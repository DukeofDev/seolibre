"""Pure transforms for SEOLibre: Search Console API rows -> stored JSON.

No network, no credentials, no Google libraries in this module, so the
whole data pipeline can be unit-tested offline.
"""

from __future__ import annotations


def daily_rows(api_rows):
    """Convert Search Console rows (dimension: date) to daily history rows."""
    rows = []
    for row in api_rows:
        rows.append(
            {
                "date": row["keys"][0],
                "clicks": int(row.get("clicks", 0)),
                "impressions": int(row.get("impressions", 0)),
                "ctr": round(float(row.get("ctr", 0.0)), 6),
                "position": round(float(row.get("position", 0.0)), 2),
            }
        )
    return sorted(rows, key=lambda r: r["date"])


def merge_history(existing_rows, new_rows):
    """Merge new daily rows into accumulated history, deduplicated by date.

    New rows win on conflict: Search Console revises recent days, so the
    freshest fetch is the most correct. History is never truncated.
    """
    by_date = {row["date"]: row for row in existing_rows}
    for row in new_rows:
        by_date[row["date"]] = row
    return [by_date[date] for date in sorted(by_date)]


def ranked_rows(api_rows, key_name, limit=25):
    """Convert rows dimensioned by page or query to a ranked list."""
    rows = []
    for row in api_rows:
        rows.append(
            {
                key_name: row["keys"][0],
                "clicks": int(row.get("clicks", 0)),
                "impressions": int(row.get("impressions", 0)),
                "ctr": round(float(row.get("ctr", 0.0)), 6),
                "position": round(float(row.get("position", 0.0)), 2),
            }
        )
    rows.sort(key=lambda r: (-r["clicks"], -r["impressions"], r[key_name]))
    return rows[:limit]


def build_snapshot(run_date, property_url, daily, pages, queries):
    """Assemble one run's snapshot document."""
    return {
        "runDate": run_date,
        "property": property_url,
        "overview": {
            "clicks": sum(r["clicks"] for r in daily),
            "impressions": sum(r["impressions"] for r in daily),
            "ctr": _weighted_ctr(daily),
            "position": _weighted_position(daily),
            "days": len(daily),
        },
        "daily": daily,
        "topPages": pages,
        "topQueries": queries,
    }


def build_meta(property_url, history, last_run_date):
    """Assemble meta.json describing the accumulated history coverage."""
    return {
        "property": property_url,
        "lastRunDate": last_run_date,
        "firstDate": history[0]["date"] if history else None,
        "lastDate": history[-1]["date"] if history else None,
        "totalDays": len(history),
    }


def _weighted_ctr(daily):
    impressions = sum(r["impressions"] for r in daily)
    if impressions == 0:
        return 0.0
    clicks = sum(r["clicks"] for r in daily)
    return round(clicks / impressions, 6)


def _weighted_position(daily):
    impressions = sum(r["impressions"] for r in daily)
    if impressions == 0:
        return 0.0
    weighted = sum(r["position"] * r["impressions"] for r in daily)
    return round(weighted / impressions, 2)
