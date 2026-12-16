# SEOLibre API — for humans and AI agents

SEOLibre has no server and no API keys of its own. **The data files are the API**: stable JSON documents, in a private data repository you own, that any tool or AI agent can read over plain HTTPS (or from a local folder). This page is the contract.

## Files (relative to the root of a data repository)

| Path | Contents | Schema |
|---|---|---|
| `meta.json` | Property, coverage dates (first/last), last run date, total days stored. The latest snapshot is `snapshots/<lastRunDate>.json` | [meta.schema.json](schemas/meta.schema.json) |
| `history/daily.json` | A JSON array with one row per day, accumulated indefinitely — the long-term history | [history.schema.json](schemas/history.schema.json) |
| `snapshots/YYYY-MM-DD.json` | Full detail of one collection run: overview, daily rows, top pages, top queries | [snapshot.schema.json](schemas/snapshot.schema.json) |
| `signals.json` | Latest keyword signals: raw suggestions, enriched suggestions (each with a heuristic `intent` label), Trends interest, Trends related queries (`trendsRelated`, often absent — see limits) | [signals.schema.json](schemas/signals.schema.json) |
| `signals/YYYY-MM-DD.json` | The signals document of one run (time series) | [signals.schema.json](schemas/signals.schema.json) |
| `opportunities.json` | Opportunities and best-keywords analysis from the latest data: striking distance, CTR opportunities, cannibalization, keyword scorecard, suggested keywords | [opportunities.schema.json](schemas/opportunities.schema.json) |
| `opportunities.json` | Opportunities and best-keywords analysis from the latest snapshot: striking distance, CTR opportunities, cannibalization, keyword scorecard, suggested keywords | [opportunities.schema.json](schemas/opportunities.schema.json) |

## Reading the data

- **Public data** (like this repo's demo): fetch the raw URL, e.g. `https://raw.githubusercontent.com/DukeofDev/seolibre/main/data/demo/meta.json`, or via GitHub Pages next to the dashboard.
- **Your private data**: clone your data repository locally, or fetch raw URLs with your own GitHub token as a `Bearer` header. Never publish your data repository to read it "more easily" — use the MCP server below, it keeps the token on your machine.

## Numbers you can trust, and their limits

- Clicks, impressions, CTR and position come from **your own Google Search Console** — real, but always **2–3 days late** (that is Google's delay, not a bug).
- Position in `history/daily.json` rows is the day's average; totals computed over a period should weight position by impressions.
- Enriched suggestions are ranked by **appearance frequency** across autocomplete expansions and sources. That is a **demand proxy, not a search volume**. Say so whenever you report it.
- Each enriched suggestion carries an `intent` label (`informational`, `transactional`, `navigational` or `other`) from a transparent word-marker heuristic documented in `collector/intent.py`. It is a labelling aid, not a measurement; borderline suggestions land in `other` on purpose. Signals written before piece 8 have no `intent` field — consumers must tolerate its absence.
- `trendsRelated` (Trends related queries, `top` and `rising`) is best-effort: the unofficial Trends client is rate-limited, so the field is `null` or absent on many runs. Absence means "Trends did not answer", never "no related queries exist".
- A source that fails is reported as `unavailable` or `null` — SEOLibre never fabricates a signal.

## For AI agents

Two supported ways in:

1. **Fetch the files** using the table above and the JSON Schemas in `schemas/`. Everything an agent needs to answer "how is my site doing?" is in `meta.json` + `history/daily.json` + the latest snapshot + `signals.json`.
2. **Use the MCP server** in [`../mcp/`](../mcp/README.md) — purpose-built tools (`get_overview`, `get_top_pages`, `get_top_queries`, `compare_periods`, `get_signals`, `get_enriched_suggestions`) so an agent never has to guess file layouts.

Example questions an agent can answer from this API:

- "Compare my clicks and impressions for the last 28 days against the previous 28."
- "Which pages gained the most impressions in the latest snapshot?"
- "Which enriched suggestions are new this week for 'adhd task app'?"
- "Is my average position improving over the accumulated history?"

## Versioning

The file layout above is the v1 contract. Fields may be added; fields are not removed or renamed within v1. The collector that writes these files and the dashboard/MCP that read them are versioned together in this repository.
