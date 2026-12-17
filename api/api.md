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
| `audit.json` | Site audit (piece 9): a public crawl of the site itself — per-page titles, meta descriptions, H1s, word counts, structured data — plus the issues found by the documented checks in `collector/audit.py` | [audit.schema.json](schemas/audit.schema.json) |
| `bootstrap.json` | Keyword bootstrap (piece 9): proposed starter keywords to track, computed from the audit's pages and real autocomplete demand, each with its transparent score components and reason. **Proposal only** — the collector never edits `tracked_keywords.json` | [bootstrap.schema.json](schemas/bootstrap.schema.json) |
| `reports/index.json` | Weekly reports index (piece 11): every report date, newest first | — |
| `reports/latest.json` | The newest weekly report (same document as `reports/<its date>.json`) | [report.schema.json](schemas/report.schema.json) |
| `reports/YYYY-MM-DD.json` | One weekly report (piece 11): 7-day overview trend, signals highlights, top opportunities, audit changes vs the previous report, keyword coverage verdicts, action proposals | [report.schema.json](schemas/report.schema.json) |
| `reports/YYYY-MM-DD.md` | The same weekly report rendered as Markdown for humans | — |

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
- The **site audit** (`audit.json`) needs no Search Console access: it crawls the public site (robots.txt, sitemap.xml, then the pages; 50-page cap) and applies fixed, documented checks — title length, missing/duplicate titles, meta descriptions, H1 count, thin content (rough visible-word count under 300), fetch failures, HTTPS, sitemap/robots problems, and two infos (missing `llms.txt`, no JSON-LD on the homepage). A page that cannot be fetched appears in `pages` with an `error` and as a `page-fetch-failed` issue — never silently dropped. Note the demo exception: the demo `audit.json`/`bootstrap.json` in this repository are a **real crawl of considertaskdone.com** (see their dates), unlike the fictional demo metrics.
- The **keyword bootstrap** (`bootstrap.json`) proposes starter keywords from the audit's page titles and H1s (2–4 word phrases, stopword-filtered), enriched with the base-query autocomplete fetch across the usual sources. Its score is a transparent sum, documented in `collector/bootstrap.py`: demand proxy (sources responding × 10 + distinct suggestions, capped at 40) + intent bonus (transactional/informational 15, navigational 6, other 2) + page fit (25 if the phrase is in a page title, 10 if only in an H1). Candidates already tracked are excluded and listed under `alreadyTracked`. It is a proposal: adopting a keyword means editing `collector/tracked_keywords.json` yourself.
- The **weekly report** (`reports/`, piece 11) is generated on Sundays by `collector/reports.py` from the accumulated data — it computes nothing new from Google, it analyzes what is already in the data repo, plus one fresh public crawl for the coverage section. Its overview compares the last 7 days with the previous 7 and says so honestly when history is too short (`enoughData: false` plus a `note`). Its audit `changes` compare the current `audit.json` against the issues stored in the **previous report** (the data repo keeps only the latest audit). Its coverage verdicts check each tracked keyword's **exact phrase** (case/punctuation-insensitive) in the best-matching page's title, H1s and body text: `well-covered` (title or H1), `thin` (body only), `no-page` (nowhere). Its `actions` are rules-based proposals — the report never edits the site and never modifies `tracked_keywords.json`.

## For AI agents

Two supported ways in:

1. **Fetch the files** using the table above and the JSON Schemas in `schemas/`. Everything an agent needs to answer "how is my site doing?" is in `meta.json` + `history/daily.json` + the latest snapshot + `signals.json`.
2. **Use the MCP server** in [`../mcp/`](../mcp/README.md) — purpose-built tools (`get_overview`, `get_top_pages`, `get_top_queries`, `compare_periods`, `get_signals`, `get_enriched_suggestions`, `get_opportunities`, `get_keyword_analysis`, `get_audit`, `get_keyword_bootstrap`, `get_reports`, `get_latest_report`) so an agent never has to guess file layouts.

Example questions an agent can answer from this API:

- "Compare my clicks and impressions for the last 28 days against the previous 28."
- "Which pages gained the most impressions in the latest snapshot?"
- "Which enriched suggestions are new this week for 'adhd task app'?"
- "Is my average position improving over the accumulated history?"
- "What did the site audit flag, and which keywords does the bootstrap propose I track?"
- "What does this week's report say — which tracked keywords have no page carrying them, and what does it propose?"

## Versioning

The file layout above is the v1 contract. Fields may be added; fields are not removed or renamed within v1. The collector that writes these files and the dashboard/MCP that read them are versioned together in this repository.
