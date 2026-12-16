# SEOLibre — Spec v1 (approved by Eric, 2026-12-16)

> Language rule (Eric, 2026-12-16, strict): English first everywhere — documentation, UI, and code (variable names, environment variable names, comments, commit messages). French is second language only, as a secondary section. This draft follows that rule.

## Goal
A 100% free SEO dashboard that shows what Google Search Console already knows about YOUR site — no DataForSEO, no plan, no data ever committed to the public repo.
Pilot property: considertaskdone.com

## Already done
- Public repo: github.com/DukeofDev/seolibre (MIT)
- Full README published (commit cda58fe, verified live 2026-12-16): step-by-step setup so anyone can run their own copy without making their data public — fork, separate private data repo, read-only Search Console service account, secrets in their own fork, all config names in English. Do NOT rewrite it; only adjust if implementation changes the steps.
- Domain seolibre.com: available, NOT purchased. Not needed for v1 (GitHub Pages is enough).

## Out of scope for v1 (accepted)
- Exact keyword volumes and difficulty scores for arbitrary keywords
- Competitor backlink databases
- Keyword Planner (v2, optional)

## Piece 1 — Collector (build first)
- Python 3, no paid dependencies
- Source: official Google Search Console API (free)
- Auth: Google service account, read-only on the Search Console property. Config names exactly as documented in the README:
  - `SERVICE_ACCOUNT_JSON` (secret)
  - `GSC_PROPERTY_URL` (secret)
  - `DATA_REPO` (secret)
  - `DATA_REPO_TOKEN` (secret)
- Trigger: GitHub Actions, daily cron (~06:00 America/Toronto) + manual run
- Long-term retention (Eric's requirement — NOT a one-time display):
  - Each run re-fetches the last 35 days (covers the ~2-3 day Search Console delay and late corrections), then MERGES rows into the accumulated history, deduplicated by date. History is never overwritten by a single snapshot.
  - Private data repo layout:
    - `history/daily.json` — one row per date (clicks, impressions, ctr, position), accumulated indefinitely
    - `snapshots/YYYY-MM-DD.json` — that run's overview + top pages + top queries, kept for period comparisons
    - `meta.json` — last run date, property, coverage range (first/last date in history)
  - This accumulated history is what powers month-over-month comparisons and trend views.
- Demo data (fictional) lives in the public repo under `data/demo/` only.
- Tests: simulated API responses -> JSON transforms, merge/dedup behaviour (re-running a day must not duplicate it), schema validation. No network calls in tests.

## Piece 2 — Dashboard (static)
- Vanilla HTML/CSS/JS, no framework, hosted on GitHub Pages from the public repo
- UI in English first, French as a secondary toggle/section — never French first
- Reads JSON from a configurable source (`dashboard/config.js`, `dataSourceBaseUrl`): demo data by default; Eric's instance points at his private data repo
- Overview first, lightweight, thumb-friendly:
  1. Metric cards: clicks, impressions, CTR, average position (last 28 days, with previous-period comparison computed from history)
  2. Daily trend chart built from `history/daily.json` (range selectable: 28d / 90d / all history)
  3. Top pages table (25, from latest snapshot)
  4. Top queries table (25, from latest snapshot)
  5. Signals section (Piece 3)
- No trackers, no ads
- Tests: renders with demo data, empty/missing JSON handling, mobile layout

## Piece 3 — Signals (after the base dashboard)
- Tracked keywords: simple config list in English-named settings
- Google Trends: relative interest only, always labelled as such (never presented as volume)
- Google + Etsy autocomplete suggestions for tracked keywords — real demand, free, no invented volumes
- If Trends is blocked (known unofficial-API rate limits), the section degrades to suggestions only; the rest of the dashboard must not break

## Privacy model (approved by Eric)
- Public MIT code: github.com/DukeofDev/seolibre
- Eric's real data: private `seolibre-data` repo only (to be created)
- Each user runs their own fork with their own secrets

## Definition of done — v1
- Collector runs in GitHub Actions and accumulates real history for considertaskdone.com in the private data repo
- Dashboard live on GitHub Pages shows Eric's real data in his instance; the public demo works with fictional data
- Green, cumulative tests for collector and dashboard

## Cost
$0 — free tiers: GitHub Actions/Pages + free Google Search Console API.

---
## En français (résumé secondaire)
Collecteur Python quotidien (API Search Console gratuite, compte de service en lecture seule, secrets `SERVICE_ACCOUNT_JSON`, `GSC_PROPERTY_URL`, `DATA_REPO`, `DATA_REPO_TOKEN`) qui **accumule** l'historique dans le dépôt privé (fusion dédupliquée par date, jamais un simple instantané de 28 jours), puis dashboard statique anglais d'abord : vue d'ensemble, tendances longue durée depuis l'historique, top pages/requêtes, signaux Trends/suggestions. README complet déjà publié (commit cda58fe) — à ajuster seulement si l'implémentation change les étapes.
