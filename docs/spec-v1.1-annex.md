# SEOLibre — Spec v1.1 Annex (pieces built after v1 approval, 2026-12-16)

> Language rule (Eric, 2026-12-16, strict): English first everywhere. French is second language only.
> This annex records what was added on top of spec v1 after Eric approved each piece in chat. It does not change spec v1; it extends it.

## Piece 4 — Enriched suggestions (approved 2026-12-16, built and published same day)

- For each tracked keyword, the collector runs 30 expansion queries (base + a–z suffixes + "how to" / "best" / "free" prefixes).
- Suggestions are deduplicated case-insensitively and ranked by appearance frequency across expansions and sources.
- The frequency is labelled a demand proxy — never a search volume.
- Each suggestion carries an `isNew` flag versus the previous run's `signals.json`.
- Each run also snapshots signals to `signals/YYYY-MM-DD.json` in the private data repo, so demand movement over time is visible.

## Piece 4.1 — More suggestion sources (approved 2026-12-16)

- Sources that actually contribute: Google, Google Canada (en-CA / fr-CA), YouTube, DuckDuckGo, Ecosia, Amazon (on some keywords).
- Bing is coded best-effort: it returned an empty body to Python from the build network (likely TLS fingerprinting), so it may contribute nothing in some runtimes. It never blocks the other sources.
- Honest degradation rule, unchanged: a blocked or empty source reports its real status; nothing is fabricated. Etsy suggestions remain "unavailable" (bot-walled for automated clients); Brave is blocked; eBay returned empty; Pinterest/TikTok were skipped as fragile non-public endpoints.

## Piece 5 — Agent API + MCP server (approved 2026-12-16, fully published)

- Layer 1 — documented static JSON API: the data files are the API, at stable paths (`history/daily.json`, `snapshots/YYYY-MM-DD.json`, `signals.json`, `signals/YYYY-MM-DD.json`, `meta.json`, `opportunities.json`), with published JSON Schemas and an `api/api.md` manifest.
- Layer 2 — MCP server (`mcp/seolibre_mcp.py`, Python standard library only, JSON-RPC over stdio): tools `get_overview`, `get_top_pages`, `get_top_queries`, `compare_periods`, `get_signals`, `get_enriched_suggestions`, plus (piece 6) `get_opportunities` and `get_keyword_analysis`.
- The server reads a local data directory (`SEOLIBRE_DATA_DIR`) or a base URL (`SEOLIBRE_DATA_BASE_URL`); an optional `GITHUB_TOKEN` stays in the user's own environment for private repos. No credential ever leaves the user's machine.
- Privacy: public demo data is readable by anyone by design; a user's real data stays in their private repo.

## Piece 6 — Opportunities and best-keywords analysis (approved 2026-12-16)

- `collector/analysis.py` runs each collection (best-effort; it can never break collection) and writes `opportunities.json` to the data repo.
- Striking distance: queries ranking in positions 8–20.
- CTR opportunities: pages/queries whose CTR is low versus a documented reference CTR curve for their position — labelled a heuristic, not a measurement.
- Cannibalization: queries where more than one of the site's pages competes (uses the query+page fetch added to the collector).
- Keyword scorecard, transparent formula: 50% demand (impressions, capped at 2,000), 30% position, 20% CTR (capped at 6%). Verdicts: Strong / Grow / Watch / Weak, plus an opportunity flag.
- Suggested keywords to track: enriched suggestions with at least 4 appearances, plus the site's own high-impression queries not yet tracked.
- Surfaced in the dashboard ("Opportunities & best keywords" section), in the MCP tools above, and documented in `api/api.md` with its own schema.

## Piece 5 follow-up — first MCP consumer connected (2026-12-16)

- The MCP server is connected to the owner's AI assistant (Muse) through a custom connector: the connector client fetches the data files with a read-only, repo-scoped credential, stages them in a temporary directory, and runs `seolibre_mcp.py` as a stdio child process — the credential never reaches the child.
- Verified end-to-end against the public demo data: `list-tools` returns the 8 tools, and `get_overview` returned exactly the demo totals (369 clicks, 7,940 impressions).
- The connector defaults to the private data repo, so it serves real data unchanged once the first collection lands; the demo repo remains available by configuration.

## Tracked keywords (updated 2026-12-16)

- "sublimation png bundle" returned zero suggestions on every source, even enriched, and was replaced by "sublimation png" and "sublimation designs" (both rich: 30 enriched suggestions each).
- Current list (6): task manager app, shared task list app, adhd task app, sublimation png, sublimation designs, gang sheet builder.

## Still open at annex time

- First real collection: all 4 secrets are set and the private repo `seolibre-data` exists, but Search Console refused both service accounts as Restricted users ("email address not found") on 2026-12-16. A scheduled retry runs 2026-12-16 ~20:00 America/Toronto against the domain property; the workflow runs only if the add succeeds.
- Service-account cleanup: once one account (seolibre-collector or seolibre-reader) works, delete the other.
- A dashboard view of Eric's real (private) data still needs a chosen formula; the MCP server already covers agent access.
