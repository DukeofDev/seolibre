# "Failed to add user: email not found" — the service account bug, and the workaround

> **En résumé (français plus bas)** — [Résumé en français](#résumé-en-français)

## The symptom

You followed the setup in the README: you created a Google service account, and in Google Search Console (**Settings → Users and permissions → Add user**) you pasted its email — and Google answered:

> **Failed to add user: email not found**

(In a French-language Search Console the same message reads: « Échec de l'ajout de l'utilisateur : adresse e-mail introuvable ».)

The service account never appears in the user list, and without that step the collector cannot read your property: the **Collect Search Console data** workflow fails with a `403` or "not found" from Google.

## What it is — and what it is not

**Your setup is not wrong.** Since April 2026, Google Search Console (and Google Analytics 4) has a bug: it fails to recognize **newly created** service accounts when they are added as property users. The pattern reported by many users, and acknowledged in Google's Search Central community:

- Service accounts created **before** the bug appeared can still be added normally.
- Service accounts created **after** it are rejected with "email not found", no matter how carefully the email is copied.
- Creating yet another new service account does **not** help — the new one is rejected too.
- Waiting may not fix it: weeks later, the same new account can still be refused. There is no announced fix date.

So before you re-check your spelling for the tenth time: if your service account is recent, this bug is almost certainly what you are hitting.

## The standard procedure (for reference)

The normal, documented way to authorize the collector is Google's own procedure — [Managing owners, users, and permissions](https://support.google.com/webmasters/answer/7687615) in the Search Console help: a property **owner** opens **Settings → Users and permissions → Add user**, enters the service account's email, chooses **Restricted**, and saves. That is exactly what the SEOLibre README describes, and it remains the right procedure whenever it works (older service accounts, or once Google fixes the bug). The workaround below is only for when that screen refuses a valid email.

## The workaround: verified ownership through the Site Verification API

Search Console has a second door: a **verified owner** proves ownership by placing a token on the property itself — for a domain, a DNS TXT record — instead of being added by another user in the interface. The bug lives in the interface; the token door works. SEOLibre ships a one-time script (`setup/verify_ownership.py`) and a matching workflow that walk through it.

### Step 1 — Enable the Google Site Verification API

In the [Google Cloud Console](https://console.cloud.google.com/), in the **same project** as your service account: **APIs & Services → Library** → search **Google Site Verification API** → **Enable**. (The Search Console API from the normal setup must stay enabled too.)

### Step 2 — Get the verification token

In your fork on GitHub: **Actions → Verify ownership (service account workaround) → Run workflow**, and choose mode **`token`**.

The run prints a DNS record, like this:

```
Add this DNS record at your DNS provider:

  Host / Name:  @  (the domain itself: example.com)
  Type:         TXT
  Value:        google-site-verification=AbCdEf... (your own token)
```

(You can also do this on your own machine instead of in Actions: `SERVICE_ACCOUNT_JSON=... GSC_PROPERTY_URL=... python setup/verify_ownership.py token`.)

### Step 3 — Add the TXT record at your DNS provider

At the company that hosts your domain's DNS (your registrar, Cloudflare, etc.), add a **TXT** record on the domain itself (host `@`, or the bare domain) with exactly the value printed in step 2.

**Keep any existing `google-site-verification` TXT records.** A domain can carry several verification records at once; the ones already there may be proving ownership for your own Google account or other Google services. Add the new one alongside them — never replace or delete the others.

### Step 4 — Wait for DNS

Wait a few minutes (DNS propagation is usually fast, occasionally up to an hour). Running step 5 too early just fails with a "could not be verified" error — wait a bit and run it again; nothing breaks.

### Step 5 — Verify and register

Run the **Verify ownership** workflow again, this time with mode **`apply`** (or `python setup/verify_ownership.py apply` locally). The script:

1. Calls the Site Verification API as the service account, which checks the TXT record and makes the service account a **verified owner** of the domain.
2. Registers the property for the service account with the Search Console API (`sites.add`) — ownership alone does not make the property appear for the account.
3. Lists the account's properties and prints yours with its permission level, e.g. `sc-domain:example.com — permissionLevel: siteOwner`. That line is your proof the access works.

### Step 6 — Collect

Run the **Collect Search Console data** workflow. It should now succeed and commit `history/daily.json`, a dated snapshot, `meta.json` and `signals.json` into your private data repository — the checks in the README's "Verify it worked" section apply as usual.

## Security notes — read this before you start

- **The service account becomes a verified OWNER, not a Restricted user.** That is broader access than the normal setup: an owner can read everything in the property and manage its users and settings through the API. This is the price of bypassing the buggy screen, and it is why the rest of the setup discipline matters: the service account still has **no roles inside Google Cloud**, and its JSON key still lives **only** in your fork's GitHub secrets.
- **The DNS TXT record IS the ownership.** Whoever controls the record controls this access. **Deleting the TXT record revokes the service account's ownership** — that is your off switch, and it takes effect without touching anything else.
- The TXT record is public (all DNS is). That is normal for site-verification tokens and is how Google designed this mechanism; the record alone grants nothing to anyone else — the matching private key stays in your secrets.
- **Cleanup, once Google fixes the bug:** add the service account as a **Restricted** user the normal way (README step 3.6), confirm the collector still runs, then delete the TXT record. The account drops back to read-only Restricted access and the workaround leaves no trace.

## If it still fails

- `apply` says the site could not be verified → the TXT record is not visible yet (wait longer) or was added on the wrong name: it must sit on the domain itself, not on `www` or another subdomain.
- The token printed in step 2 differs from the record you added → re-run mode `token` and copy the value character for character.
- `sites.list` does not show the property after a successful verification → run mode `apply` once more; the script is safe to re-run and will tell you the permission level when registration has caught up.

---

## Résumé en français

**Symptôme** : Search Console refuse d'ajouter votre compte de service avec le message « Échec de l'ajout de l'utilisateur : adresse e-mail introuvable ». **Ce n'est pas votre erreur** : depuis avril 2026, un bogue de Google empêche d'ajouter les comptes de service **nouvellement créés** comme utilisateurs d'une propriété (les comptes plus anciens fonctionnent, et attendre ne règle pas nécessairement le problème).

**Contournement** : faire du compte de service un **propriétaire vérifié** via l'API Site Verification, sans passer par l'écran bloqué. Activez l'API **Google Site Verification** dans votre projet Cloud, lancez le workflow **Verify ownership** en mode `token`, ajoutez l'enregistrement **TXT** imprimé dans la DNS de votre domaine (sans toucher aux enregistrements `google-site-verification` existants), attendez quelques minutes, relancez en mode `apply`, puis lancez le workflow **Collect Search Console data**.

**Sécurité** : le compte devient **propriétaire** (plus large que l'accès Restreint habituel) ; l'enregistrement TXT *est* la preuve de propriété — **le supprimer révoque l'accès**. Quand Google corrigera le bogue, vous pourrez rajouter le compte en utilisateur Restreint par la voie normale, puis retirer l'enregistrement TXT. Procédure complète en anglais ci-dessus.
