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

1. Go to the [Google Cloud Console](https://console.cloud.google.com/) and create a project (any name).
2. Enable the **Google Search Console API** for that project.
3. Create a **service account** (IAM & Admin → Service Accounts), then create a JSON key for it and download the key file. Keep this file secret — it is a credential.
4. Copy the service account's email address (it looks like `name@your-project.iam.gserviceaccount.com`).
5. Open [Google Search Console](https://search.google.com/search-console), go to your property's **Settings → Users and permissions**, and add that email as a user. **Restricted** (read-only) permission is enough.

### 4. Add your secrets to your fork

In your fork: **Settings → Secrets and variables → Actions → New repository secret**.

| Secret name | Value |
|---|---|
| `SERVICE_ACCOUNT_JSON` | The full contents of the JSON key file from step 3 |
| `GSC_PROPERTY_URL` | Your Search Console property, exactly as listed there, e.g. `sc-domain:example.com` or `https://example.com/` |
| `DATA_REPO` | Your private data repository, e.g. `your-username/seolibre-data` |
| `DATA_REPO_TOKEN` | A GitHub personal access token (fine-grained) with **Contents: Read and write** permission on your private data repository only |

All configuration names in SEOLibre are in English, like the rest of the codebase.

### 5. Run the collector

In your fork, open the **Actions** tab and run the **Collect Search Console data** workflow once manually. It will fetch your recent Search Console history and commit JSON files into your private data repository. After that, it runs on a daily schedule automatically.

### 6. Point the dashboard at your data

Open `dashboard/config.js` in your fork and set `dataSourceBaseUrl` to the raw-content base URL of your private data repository (or serve the dashboard from wherever you host the JSON). Open the dashboard — it reads only your stored JSON and renders your overview, top pages, top queries and trends. No server, no database, no subscription.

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
4. Ajoutez les secrets (`SERVICE_ACCOUNT_JSON`, `GSC_PROPERTY_URL`, `DATA_REPO`, `DATA_REPO_TOKEN`) dans votre fork.
5. Lancez le workflow **Collect Search Console data** une première fois ; il roulera ensuite chaque jour.
6. Pointez le tableau de bord vers votre dépôt de données dans `dashboard/config.js`.

Coût total : 0 $. Licence : MIT.
