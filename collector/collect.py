"""SEOLibre collector: fetch Search Console data and accumulate history.

Reads configuration from environment variables (all names in English, as
documented in the README):
  SERVICE_ACCOUNT_JSON  full JSON key of the read-only service account
  GSC_PROPERTY_URL      Search Console property, e.g. sc-domain:example.com
  OUTPUT_DIR            directory of the (private) data repo checkout

Writes into OUTPUT_DIR:
  history/daily.json        accumulated daily history, merged by date
  snapshots/YYYY-MM-DD.json one snapshot per run
  meta.json                 coverage of the accumulated history
  audit.json                public site audit (piece 9, best effort)
  bootstrap.json            proposed starter keywords (piece 9, proposal only)

Google libraries are imported lazily so transforms and tests run without
them installed.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from transforms import (  # noqa: E402
    build_meta,
    build_snapshot,
    daily_rows,
    merge_history,
    ranked_rows,
)

FETCH_WINDOW_DAYS = 35
ROW_LIMIT = 5000


def fetch_search_console(service, property_url, start_date, end_date):
    """Run the three Search Analytics queries for the window."""

    def query(dimensions):
        body = {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "dimensions": dimensions,
            "rowLimit": ROW_LIMIT,
        }
        response = (
            service.searchanalytics()
            .query(siteUrl=property_url, body=body)
            .execute()
        )
        return response.get("rows", [])

    return query(["date"]), query(["page"]), query(["query"]), query(["query", "page"])


def build_service(service_account_info):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    credentials = service_account.Credentials.from_service_account_info(
        service_account_info,
        scopes=["https://www.googleapis.com/auth/webmasters.readonly"],
    )
    return build("searchconsole", "v1", credentials=credentials, cache_discovery=False)


def read_json(path, default):
    if Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return default


def write_json(path, payload):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def run(output_dir, property_url, service, today=None):
    today = today or date.today()
    end_date = today - timedelta(days=1)
    start_date = end_date - timedelta(days=FETCH_WINDOW_DAYS - 1)

    raw_daily, raw_pages, raw_queries, raw_query_pages = fetch_search_console(
        service, property_url, start_date, end_date
    )
    daily = daily_rows(raw_daily)
    pages = ranked_rows(raw_pages, "page")
    queries = ranked_rows(raw_queries, "query")

    output = Path(output_dir)
    history_path = output / "history" / "daily.json"
    history = merge_history(read_json(history_path, []), daily)
    write_json(history_path, history)

    run_date = today.isoformat()
    snapshot = build_snapshot(run_date, property_url, daily, pages, queries)
    write_json(output / "snapshots" / f"{run_date}.json", snapshot)
    write_json(output / "meta.json", build_meta(property_url, history, run_date))
    write_opportunities_best_effort(
        output, run_date, property_url, raw_queries, raw_pages, raw_query_pages
    )
    return snapshot


def write_opportunities_best_effort(output, run_date, property_url, raw_queries, raw_pages, raw_query_pages):
    """Opportunities/keyword analysis (piece 6) — best effort, like signals."""
    try:
        from analysis import build_opportunities

        queries = ranked_rows(raw_queries, "query", limit=500)
        pages = ranked_rows(raw_pages, "page", limit=500)
        query_pages = [
            {
                "query": row["keys"][0],
                "page": row["keys"][1],
                "clicks": int(row.get("clicks", 0)),
                "impressions": int(row.get("impressions", 0)),
                "ctr": round(float(row.get("ctr", 0.0)), 6),
                "position": round(float(row.get("position", 0.0)), 2),
            }
            for row in raw_query_pages
        ]
        keywords_path = Path(__file__).resolve().parent / "tracked_keywords.json"
        tracked = json.loads(keywords_path.read_text(encoding="utf-8"))
        signals_doc = read_json(output / "signals.json", {"keywords": []})
        doc = build_opportunities(
            run_date, property_url, queries, pages, query_pages, signals_doc, tracked
        )
        write_json(output / "opportunities.json", doc)
        print("Opportunities analysis written")
    except Exception as error:  # noqa: BLE001 - best effort by design
        print(f"Opportunities skipped this run: {error}")


def collect_signals_best_effort(output_dir, run_date):
    """Signals (pieces 3-4) must never break the Search Console collection."""
    try:
        from enrich import enrich_keyword
        from signals import collect_signals

        keywords_path = Path(__file__).resolve().parent / "tracked_keywords.json"
        keywords = json.loads(keywords_path.read_text(encoding="utf-8"))
        signals_path = Path(output_dir) / "signals.json"
        previous = read_json(signals_path, {"keywords": []})
        previous_texts = {
            entry["keyword"]: {
                item["text"] for item in entry.get("enrichedSuggestions", [])
            }
            | set(entry.get("googleSuggestions", []))
            for entry in previous.get("keywords", [])
        }
        signals = collect_signals(keywords, run_date)
        for entry in signals["keywords"]:
            entry["enrichedSuggestions"] = enrich_keyword(
                entry["keyword"], previous_texts.get(entry["keyword"], set())
            )
        write_json(signals_path, signals)
        write_json(Path(output_dir) / "signals" / f"{run_date}.json", signals)
        print(f"Signals collected for {len(keywords)} tracked keywords")
    except Exception as error:  # noqa: BLE001 - best effort by design
        print(f"Signals skipped this run: {error}")


def write_audit_bootstrap_best_effort(output, property_url):
    """Site audit + keyword bootstrap (piece 9) — best effort, and the
    audit needs NO Search Console access: it crawls the public site
    derived from the property (or the SITE_URL override)."""
    try:
        from audit import derive_site_url, run_audit

        site_url = derive_site_url(property_url, os.environ.get("SITE_URL"))
        audit_doc = run_audit(site_url)
        write_json(Path(output) / "audit.json", audit_doc)
        print(
            f"Site audit written for {site_url}: {audit_doc['pagesAudited']} pages, "
            f"{audit_doc['summary']['warnings']} warnings, {audit_doc['summary']['infos']} infos"
        )
    except Exception as error:  # noqa: BLE001 - best effort by design
        print(f"Site audit skipped this run: {error}")
        return
    try:
        from bootstrap import build_bootstrap

        keywords_path = Path(__file__).resolve().parent / "tracked_keywords.json"
        tracked = json.loads(keywords_path.read_text(encoding="utf-8"))
        bootstrap_doc = build_bootstrap(audit_doc, tracked)
        write_json(Path(output) / "bootstrap.json", bootstrap_doc)
        print(
            f"Keyword bootstrap written: {len(bootstrap_doc['proposals'])} proposals "
            "(proposal only — tracked_keywords.json is never modified)"
        )
    except Exception as error:  # noqa: BLE001 - best effort by design
        print(f"Keyword bootstrap skipped this run: {error}")


def main():
    service_account_info = json.loads(os.environ["SERVICE_ACCOUNT_JSON"])
    property_url = os.environ["GSC_PROPERTY_URL"]
    output_dir = os.environ.get("OUTPUT_DIR", "data-output")
    service = build_service(service_account_info)
    snapshot = run(output_dir, property_url, service)
    print(
        f"Collected {snapshot['overview']['days']} days for {property_url}: "
        f"{snapshot['overview']['clicks']} clicks"
    )
    collect_signals_best_effort(output_dir, snapshot["runDate"])
    write_audit_bootstrap_best_effort(output_dir, property_url)


if __name__ == "__main__":
    main()
