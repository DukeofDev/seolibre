"""SEOLibre MCP server — connect any AI agent to your SEO data.

Zero dependencies (Python standard library only). Speaks the Model
Context Protocol over stdio (newline-delimited JSON-RPC).

Data source, first match wins:
  SEOLIBRE_DATA_DIR      a local folder holding the data files
                         (history/daily.json, snapshots/, signals.json)
  SEOLIBRE_DATA_BASE_URL base URL the data files are served from,
                         e.g. https://raw.githubusercontent.com/you/seolibre-data/main/
  GITHUB_TOKEN           optional; sent as a Bearer token when fetching
                         from a base URL (for private data repositories)

Tools: get_overview, get_top_pages, get_top_queries, compare_periods,
get_signals, get_enriched_suggestions, get_opportunities,
get_keyword_analysis, get_audit, get_keyword_bootstrap, get_reports,
get_latest_report.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "seolibre", "version": "1.0.0"}


# ---------------------------------------------------------------- data layer

def _read_local(relative_path):
    data_dir = os.environ.get("SEOLIBRE_DATA_DIR")
    if not data_dir:
        return None
    path = Path(data_dir) / relative_path
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _read_remote(relative_path):
    base_url = os.environ.get("SEOLIBRE_DATA_BASE_URL")
    if not base_url:
        return None
    url = base_url.rstrip("/") + "/" + relative_path
    headers = {"User-Agent": "seolibre-mcp/1.0"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def read_data(relative_path):
    data = _read_local(relative_path)
    if data is None:
        data = _read_remote(relative_path)
    if data is None:
        raise FileNotFoundError(
            f"{relative_path} not found — set SEOLIBRE_DATA_DIR or SEOLIBRE_DATA_BASE_URL"
        )
    return data


def history_rows():
    history = read_data("history/daily.json")
    if isinstance(history, list):
        return history
    return history.get("rows", [])


def latest_snapshot():
    meta = read_data("meta.json")
    snapshot_path = meta.get("lastSnapshot")
    if not snapshot_path and meta.get("lastRunDate"):
        snapshot_path = f"snapshots/{meta['lastRunDate']}.json"
    if not snapshot_path:
        raise FileNotFoundError("meta.json has no snapshot reference yet")
    return read_data(snapshot_path)


def sum_rows(rows):
    totals = {
        "clicks": sum(row["clicks"] for row in rows),
        "impressions": sum(row["impressions"] for row in rows),
    }
    # CTR as a fraction (0-1), matching the stored data format.
    totals["ctr"] = (
        round(totals["clicks"] / totals["impressions"], 4)
        if totals["impressions"]
        else 0.0
    )
    totals["avgPosition"] = (
        round(
            sum(row["position"] * row["impressions"] for row in rows)
            / totals["impressions"],
            1,
        )
        if totals["impressions"]
        else 0.0
    )
    return totals


# ---------------------------------------------------------------- tools

def tool_get_overview(arguments):
    days = int(arguments.get("days", 28))
    rows = history_rows()[-days:]
    return {"periodDays": len(rows), "totals": sum_rows(rows), "daily": rows}


def tool_get_top_pages(arguments):
    limit = int(arguments.get("limit", 10))
    snapshot = latest_snapshot()
    return {"snapshotDate": snapshot["runDate"], "pages": snapshot["topPages"][:limit]}


def tool_get_top_queries(arguments):
    limit = int(arguments.get("limit", 10))
    snapshot = latest_snapshot()
    return {"snapshotDate": snapshot["runDate"], "queries": snapshot["topQueries"][:limit]}


def tool_compare_periods(arguments):
    days = int(arguments.get("days", 28))
    rows = history_rows()
    current = rows[-days:]
    previous = rows[-2 * days : -days] if len(rows) > days else []
    result = {"current": sum_rows(current), "currentDays": len(current)}
    if previous:
        before = sum_rows(previous)
        result["previous"] = before
        result["previousDays"] = len(previous)
        result["changePercent"] = {
            key: (
                round(100 * (result["current"][key] - before[key]) / before[key], 1)
                if before[key]
                else None
            )
            for key in ("clicks", "impressions")
        }
    return result


def tool_get_signals(arguments):
    signals = read_data("signals.json")
    return {
        "generatedDate": signals.get("generatedDate"),
        "keywords": [
            {
                "keyword": entry["keyword"],
                "googleSuggestions": entry.get("googleSuggestions", []),
                "etsyStatus": entry.get("etsyStatus"),
                "trendsInterest": entry.get("trendsInterest"),
            }
            for entry in signals.get("keywords", [])
        ],
    }


def tool_get_enriched_suggestions(arguments):
    signals = read_data("signals.json")
    keyword = arguments.get("keyword")
    result = []
    for entry in signals.get("keywords", []):
        if keyword and entry["keyword"] != keyword:
            continue
        result.append(
            {
                "keyword": entry["keyword"],
                "enrichedSuggestions": entry.get("enrichedSuggestions", []),
                "note": "Ranked by appearance frequency across autocomplete expansions and sources — a demand proxy, not a search volume.",
            }
        )
    return {"keywords": result}


def tool_get_opportunities(arguments):
    doc = read_data("opportunities.json")
    return {
        "generatedDate": doc.get("generatedDate"),
        "strikingDistance": doc.get("strikingDistance", []),
        "ctrOpportunities": doc.get("ctrOpportunities", {}),
        "cannibalization": doc.get("cannibalization", []),
        "suggestedKeywords": doc.get("suggestedKeywords", []),
        "notes": doc.get("notes", {}),
    }


def tool_get_keyword_analysis(arguments):
    doc = read_data("opportunities.json")
    limit = int(arguments.get("limit", 10))
    return {
        "generatedDate": doc.get("generatedDate"),
        "scorecard": doc.get("keywordScorecard", [])[:limit],
        "notes": doc.get("notes", {}),
    }


def tool_get_audit(arguments):
    doc = read_data("audit.json")
    return {
        "siteUrl": doc.get("siteUrl"),
        "auditedAt": doc.get("auditedAt"),
        "pagesAudited": doc.get("pagesAudited"),
        "summary": doc.get("summary", {}),
        "issues": doc.get("issues", []),
    }


def tool_get_keyword_bootstrap(arguments):
    doc = read_data("bootstrap.json")
    return {
        "generatedAt": doc.get("generatedAt"),
        "siteUrl": doc.get("siteUrl"),
        "proposals": doc.get("proposals", []),
        "alreadyTracked": doc.get("alreadyTracked", []),
        "note": "Proposal only — the collector never modifies tracked_keywords.json; adopt a keyword by editing that file.",
    }


def _read_optional(relative_path):
    """read_data that returns None instead of raising — for files that
    legitimately do not exist yet (e.g. reports before the first
    Sunday generation)."""
    try:
        return read_data(relative_path)
    except Exception:  # noqa: BLE001 - missing file is a normal state
        return None


def tool_get_reports(arguments):
    index = _read_optional("reports/index.json")
    if not index:
        return {
            "reports": [],
            "note": "No weekly reports yet — the generator runs on Sundays (piece 11); reports/index.json is not in this data source.",
        }
    dates = index.get("reports", [])
    return {"reports": dates, "latest": dates[0] if dates else None}


def tool_get_latest_report(arguments):
    report = _read_optional("reports/latest.json")
    if not report:
        return {
            "available": False,
            "note": "No weekly report yet — the generator runs on Sundays (piece 11); reports/latest.json is not in this data source.",
        }
    return {"available": True, "report": report}


TOOLS = {
    "get_overview": {
        "description": "Totals and daily rows for the last N days of Search Console history.",
        "schema": {
            "type": "object",
            "properties": {"days": {"type": "integer", "default": 28}},
        },
        "handler": tool_get_overview,
    },
    "get_top_pages": {
        "description": "Top pages from the latest snapshot.",
        "schema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 10}},
        },
        "handler": tool_get_top_pages,
    },
    "get_top_queries": {
        "description": "Top search queries from the latest snapshot.",
        "schema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 10}},
        },
        "handler": tool_get_top_queries,
    },
    "compare_periods": {
        "description": "Compare the last N days against the previous N days (clicks/impressions change %).",
        "schema": {
            "type": "object",
            "properties": {"days": {"type": "integer", "default": 28}},
        },
        "handler": tool_compare_periods,
    },
    "get_signals": {
        "description": "Tracked keywords with their raw autocomplete suggestions and Trends interest.",
        "schema": {"type": "object", "properties": {}},
        "handler": tool_get_signals,
    },
    "get_opportunities": {
        "description": "SEO opportunities from the site's own data: striking-distance queries, CTR opportunities, cannibalization, suggested keywords.",
        "schema": {"type": "object", "properties": {}},
        "handler": tool_get_opportunities,
    },
    "get_keyword_analysis": {
        "description": "Best-keywords scorecard (transparent 0-100 score: 50% demand, 30% position, 20% CTR) from the site's own queries.",
        "schema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "default": 10}},
        },
        "handler": tool_get_keyword_analysis,
    },
    "get_audit": {
        "description": "Site audit (public crawl, no Search Console data): pages audited, warning/info counts and every issue with its suggested fix.",
        "schema": {"type": "object", "properties": {}},
        "handler": tool_get_audit,
    },
    "get_keyword_bootstrap": {
        "description": "Proposed starter keywords to track, ranked by a transparent score (demand proxy + intent + page fit), with the reason for each. Proposal only.",
        "schema": {"type": "object", "properties": {}},
        "handler": tool_get_keyword_bootstrap,
    },
    "get_reports": {
        "description": "List the weekly reports (piece 11) available in the data source, newest first. Empty list when none has been generated yet.",
        "schema": {"type": "object", "properties": {}},
        "handler": tool_get_reports,
    },
    "get_latest_report": {
        "description": "The newest weekly report (piece 11): 7-day overview trend, keyword coverage verdicts, top opportunities, audit changes and action proposals. Answers available=false when no report exists yet.",
        "schema": {"type": "object", "properties": {}},
        "handler": tool_get_latest_report,
    },
    "get_enriched_suggestions": {
        "description": "Enriched suggestions ranked by appearance frequency (demand proxy). Optionally filter to one keyword.",
        "schema": {
            "type": "object",
            "properties": {"keyword": {"type": "string"}},
        },
        "handler": tool_get_enriched_suggestions,
    },
}


# ---------------------------------------------------------------- MCP plumbing

def handle(request):
    method = request.get("method", "")
    request_id = request.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "tools": [
                    {
                        "name": name,
                        "description": tool["description"],
                        "inputSchema": tool["schema"],
                    }
                    for name, tool in TOOLS.items()
                ]
            },
        }
    if method == "tools/call":
        params = request.get("params", {})
        name = params.get("name", "")
        tool = TOOLS.get(name)
        if tool is None:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        try:
            payload = tool["handler"](params.get("arguments") or {})
            text = json.dumps(payload, indent=2)
            is_error = False
        except Exception as error:  # noqa: BLE001 - reported to the agent
            text = f"Error: {error}"
            is_error = True
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "content": [{"type": "text", "text": text}],
                "isError": is_error,
            },
        }
    if request_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    return None  # notification, no response


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except ValueError:
            continue
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
