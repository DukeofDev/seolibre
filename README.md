# SEOLibre

**A free, open-source SEO dashboard powered by your own Google Search Console data — zero paid APIs, zero data shared with anyone.**

Most SEO tools resell the same third-party keyword data and charge you monthly for it. SEOLibre takes the opposite approach: it reads the data Google already gives you for free about **your own site** (Search Console), stores the history in a repository **you own**, and shows it in a clean dashboard. Your numbers never pass through anyone else's servers.

> **En français plus bas** — [Version française](#en-français)

---

## What you get

- **Overview**: clicks, impressions, CTR and average position, with trends over time.
- **Top pages** and **top queries** for your site, straight from Search Console.
- **History that accumulates**: because your data is stored long-term (not just displayed once), you can compare months, spot what is rising or falling, and see real trends.
- **Keyword signals** from free sources (Google Trends interest, Google/Etsy autocomplete suggestions) for a small list of keywords you choose to track.
- **Weekly reports**: every Sunday, a dated analysis of your accumulated data — 7-day trend, keyword coverage, top opportunities, audit changes and action proposals (see below).

## What SEOLibre does *not* do

- No keyword volume or difficulty scores for arbitrary keywords, and no competitor backlink database. That data comes from paid infrastructures (e.g. DataForSEO) that every commercial tool resells — it cannot be reproduced for free, and SEOLibre does not pretend otherwise.
- No analytics on other people's sites. SEOLibre only ever reads **your** Search Console properties.

## Privacy model — your data stays yours

This is the core design:

1. The **code** in this repository is public and open source (MIT).
2. **Your data is never committed to this public repository.** The collector writes your Search Console history as JSON files into a **separate private repository that only you can see**.
3. You connect **your own** Google account through a service account that **you** create and that **you** authorize, read-only, on **your** Search Console property. Nobody else — not the SEOLibre maintainers, not other users — can see your numbers.
4. Every user runs their own copy: fork the code, plug in your own credentials, your own private data repo. Same code for everyone, numbers stay private to each person.

## Setup — run your own copy

You need: a GitHub account, a website verified in Google Search Console, and ~15 minutes. Everything below uses free tiers only.

### 1. Fork this repository

Click **Fork** on GitHub and create your fork. The scheduled collector (GitHub Actions) will run inside **your** fork, with **your** secrets.

### 2. Create a private data repository

Create a second repository, e.g. `seolibre-data`, and set its visibility to **Private**. This is where your Search Console history will be stored as JSON, so it accumulates over time and powers the trend views. Never put your data in a public repository.

### 3. Create a Google service account (read-only access to your Search Console)

Do this with the Google account that **owns your Search Console property** — every later step depends on that account matching.

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a project (any name), or reuse one of your existing projects.
2. Enable the API: **APIs & Services → Library** (or "Enable APIs and services") → search **Google Search Console API** → **Enable**.
3. Create the service account: **IAM & Admin → Service Accounts → Create service account**. Name it e.g. `seolibre-collector`. You can skip every "Grant access" screen — the service account needs **no roles inside Google Cloud**; its only permission will come from Search Console itself (step 5 below), which keeps its power as small as possible.
4. Create its key: open the service account → **Keys → Add key → Create new key → JSON → Create**. Your browser downloads a `.json` file. **That file is a credential**: it is the only copy Google gives you, anyone holding it can read what the service account can read. Keep it somewhere safe, never commit it to any repository, never paste it anywhere except the GitHub secret in step 4.
5. Copy the service account's email address (it looks like `seolibre-collector@your-project.iam.gserviceaccount.com`).
6. Authorize it in Search Console: open [Google Search Console](https://search.google.com/search-console) (same owner account), select your property, then **Settings → Users and permissions → Add user**. Paste the service-account email and choose **Restricted** permission. Restricted is read-only — the collector can read your performance data and change nothing. Save.

Common pitfalls at this step: using a different Google account than the property owner (the property will not appear), and typing the property differently later in step 4 — `GSC_PROPERTY_URL` must match Search Console exactly, character for character.

### 4. Add your secrets to your fork

First create the token the collector will use to write into your private data repository — it must be able to touch **that repository and nothing else**:

1. In GitHub, open your profile **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Name it e.g. `seolibre-data-writer`. Set an expiration (1 year is a good balance; you will regenerate it when it expires and the daily workflow will start failing as a reminder).
3. Under **Repository access**, choose **Only select repositories** and select **only your private data repository** (e.g. `seolibre-data`) — not the code repository, not all repositories.
4. Under **Permissions → Repository permissions**, set **Contents: Read and write**. Leave everything else at "No access".
5. **Generate token** and copy the value right away — GitHub shows it only once.

Then, in your fork: **Settings → Secrets and variables → Actions → New repository secret**, and add these four secrets, one by one:

| Secret name | Value |
|---|---|
| `SERVICE_ACCOUNT_JSON` | The full contents of the JSON key file from step 3 — open the file, copy everything, paste it as-is |
| `GSC_PROPERTY_URL` | Your Search Console property, exactly as listed there, e.g. `sc-domain:example.com` or `https://example.com/` |
| `DATA_REPO` | Your private data repository, e.g. `your-username/seolibre-data` |
| `DATA_REPO_TOKEN` | The fine-grained token you just created (Contents: Read and write, on the data repository only) |

All configuration names in SEOLibre are in English, like the rest of the codebase.

**Until all four secrets exist, the scheduled workflow will fail** — that is expected while you are mid-setup, and it is also your alarm later: if the daily run suddenly starts failing months from now, a credential has usually expired (most often the token) or been revoked.

### 5. Run the collector

In your fork, open the **Actions** tab and run the **Collect Search Console data** workflow once manually (**Run workflow**). It will fetch your recent Search Console history and commit JSON files into your private data repository. After that, it runs on a daily schedule automatically.

### 6. Verify it worked

Do not skip this — three quick checks:

1. **Actions tab**: the run you just launched is green. If it is red, open it and read the failing step: a `403` or "not found" from Google almost always means the service-account email was not added (or not as Restricted user) on the exact property named in `GSC_PROPERTY_URL`; a failure checking out the data repository means `DATA_REPO` or `DATA_REPO_TOKEN` is wrong.
2. **Your private data repository** now contains `history/daily.json`, a dated file under `snapshots/`, `meta.json`, and `signals.json`, committed by `seolibre-collector`. Note that Search Console data arrives with a delay of about 2–3 days, so the most recent days are always missing — that is Google, not a bug.
3. **The history grows from there**: each daily run merges new days into `history/daily.json` without duplicating dates, so your trends and period comparisons get better the longer it runs.

Security checklist, worth re-reading once a year: the JSON key and the token live **only** in your fork's secrets; the service account is **Restricted** in Search Console and has no Google Cloud roles; the token can write **only** to your data repository; and your data repository is **Private**. If any one of those stops being true, fix it before anything else.

### 7. Point the dashboard at your data

Open `dashboard/config.js` in your fork and set `dataSourceBaseUrl` to the raw-content base URL of your private data repository (or serve the dashboard from wherever you host the JSON). Open the dashboard — it reads only your stored JSON and renders your overview, top pages, top queries and trends. No server, no database, no subscription.

## Weekly reports

Every Sunday at 13:00 UTC, the **Weekly report** workflow (`.github/workflows/weekly-report.yml`) analyzes what the daily collector has accumulated and writes a dated report into your data repository:

- `reports/YYYY-MM-DD.json` — the structured report, `reports/YYYY-MM-DD.md` — the same report as readable Markdown, plus `reports/index.json` and `reports/latest.json`.

Each report contains: the **overview trend** (last 7 days vs the previous 7, with honest "not enough data yet" states while your history is young), **signals highlights** per tracked keyword, your **top opportunities**, **site audit changes** since the previous report, a **keyword coverage** analysis — a fresh crawl of your site checking whether each tracked keyword's exact phrase appears in a page title, an H1, or nowhere at all — and **action proposals** derived from all of the above.

The report **proposes, it never acts**: it does not edit your site and it never modifies `tracked_keywords.json`. The dashboard has a **Reports** section that lists and renders the reports; AI agents can read them through the MCP tools `get_reports` and `get_latest_report`. No extra secrets are needed — the workflow reuses `DATA_REPO` and `DATA_REPO_TOKEN`, and it does not use your service account at all.

## Troubleshooting

**"Failed to add user: email not found" when adding the service account in Search Console (step 3.6).** Your setup is most likely fine: since April 2026, a Google bug prevents *newly created* service accounts from being added as property users (older accounts are unaffected, and waiting may not fix it). SEOLibre ships a one-time workaround that makes the service account a verified owner through the Site Verification API instead — see [docs/service-account-email-not-found.md](docs/service-account-email-not-found.md) for the full procedure and its security notes.

## API & AI agents

SEOLibre is built to be read by machines as well as people — the data files **are** the API, with a published contract and JSON Schemas: see **[api/api.md](api/api.md)** for the file layout, the guarantees, and the limits of each number.

To plug an AI agent in directly, use the **MCP server** in [`mcp/`](mcp/README.md): one zero-dependency Python file exposing `get_overview`, `get_top_pages`, `get_top_queries`, `compare_periods`, `get_signals` and `get_enriched_suggestions` to any MCP-compatible agent. It runs on your machine against your data repository — for private data, your GitHub token stays in your local config and is only ever sent to GitHub.

## Demo

This repository ships with **fictional demo data** so you can see the dashboard immediately, before connecting anything. Demo numbers are invented and belong to no one.

## Cost

$0. Google Search Console API is free, GitHub Actions and GitHub Pages free tiers cover a personal dashboard, and there are no paid data providers anywhere in the chain.

## License

MIT — use it, fork it, improve it.

---

## En français

**SEOLibre est un tableau de bord SEO gratuit et open source, alimenté par vos propres données Google Search Console — aucune API payante, aucune donnée partagée.**

Le principe : le code est public, mais **vos chiffres restent à vous**. Un petit collecteur (GitHub Actions) lit votre Search Console en lecture seule, via un compte de service que **vous** créez et autorisez, puis conserve l'historique en fichiers JSON dans un **dépôt privé séparé que vous seul voyez**. L'historique accumulé permet les comparaisons et les tendances, plutôt qu'un simple affichage instantané. Chaque utilisateur fait rouler sa propre copie avec ses propres accès : même code pour tout le monde, données privées pour chacun.

Mise en route (détails complets en anglais ci-dessus) :

1. Faites un **fork** de ce dépôt.
2. Créez un **dépôt privé** pour vos données (ex. `seolibre-data`).
3. Créez un **compte de service Google**, activez l'API Search Console, et ajoutez son courriel en lecture seule dans les utilisateurs de votre propriété Search Console.
4. Créez un **jeton GitHub à portée fine** limité à votre seul dépôt de données (Contenu : lecture et écriture), puis ajoutez les secrets (`SERVICE_ACCOUNT_JSON`, `GSC_PROPERTY_URL`, `DATA_REPO`, `DATA_REPO_TOKEN`) dans votre fork.
5. Lancez le workflow **Collect Search Console data** une première fois ; il roulera ensuite chaque jour.
6. **Vérifiez** : le run est vert dans Actions, et votre dépôt privé contient `history/daily.json`, un snapshot daté, `meta.json` et `signals.json` (données Search Console toujours en retard de 2-3 jours, c'est normal).
7. Pointez le tableau de bord vers votre dépôt de données dans `dashboard/config.js`.

**Dépannage** : si Search Console refuse d'ajouter le compte de service (« adresse e-mail introuvable », bogue Google depuis avril 2026 qui touche les comptes nouvellement créés), un contournement documenté existe — voir [docs/service-account-email-not-found.md](docs/service-account-email-not-found.md) (en anglais).

**Rapports hebdomadaires** : chaque dimanche, un rapport daté (JSON + Markdown) est généré dans votre dépôt de données — tendance 7 jours, couverture des mots-clés suivis (expression exacte en titre, H1 ou nulle part), opportunités, changements d'audit et propositions d'actions (le rapport ne modifie rien lui-même). Détails dans la section « Weekly reports » ci-dessus, en anglais.

**API et agents IA** : les fichiers de données sont l'API (contrat et schémas JSON dans `api/api.md`), et un **serveur MCP** sans dépendances (`mcp/`) permet de brancher un agent IA directement sur vos données — il roule chez vous, votre jeton ne sort pas de votre machine.

Coût total : 0 $. Licence : MIT.
