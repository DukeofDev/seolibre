"""One-time workaround: make the collector's service account a verified
owner of the Search Console property, through the Google Site
Verification API — no Search Console user-interface involved.

Why this exists: since April 2026, a Google bug makes Search Console
reject NEWLY created service accounts when they are added as property
users, with the error "Failed to add user: email not found" (in French:
« Échec de l'ajout de l'utilisateur : adresse e-mail introuvable »).
Older service accounts are unaffected, the setup is not wrong, and
waiting may never fix it. The full story and procedure live in
docs/service-account-email-not-found.md.

How it works: a verified owner proves ownership with a token placed on
the property itself — for a domain, a DNS TXT record. This script asks
the Site Verification API for that token AS the service account
(mode "token"), you publish the TXT record at your DNS provider, then
the script claims ownership (mode "apply") and registers the property
with the Search Console API. From then on the nightly collector reads
the property normally, with the same SERVICE_ACCOUNT_JSON secret.

Trade-off, stated plainly: the service account becomes a verified
OWNER of the property — broader than the Restricted user of the normal
setup. The ownership lives and dies with the DNS TXT record: delete
the record and the access ends. If Google fixes the bug, you can
remove the record and go back to a Restricted user (see the docs page).

Configuration comes from the same environment variables as the
collector:
  SERVICE_ACCOUNT_JSON  full JSON key of the service account
  GSC_PROPERTY_URL      Search Console property, e.g. sc-domain:example.com

Usage:
  python setup/verify_ownership.py token   # print the DNS record to add
  python setup/verify_ownership.py apply   # verify + register the property

Google libraries are imported lazily (same pattern as the collector) so
the pure helpers and the tests run without them installed.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.parse

SCOPES = [
    "https://www.googleapis.com/auth/siteverification",
    "https://www.googleapis.com/auth/webmasters",
]
VERIFICATION_METHOD = "DNS_TXT"
SITE_TYPE = "INET_DOMAIN"


class ApiError(Exception):
    """A Google API call failed; carries the HTTP status and Google's
    own error message, verbatim."""

    def __init__(self, status, message):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.message = message


# ------------------------------------------------------------------ pure helpers

def derive_domain(property_url):
    """The domain to verify, from a Search Console property.

    - Domain property ("sc-domain:example.com") -> "example.com"
    - URL-prefix property ("https://example.com/path") -> "example.com"
    """
    value = (property_url or "").strip()
    if value.startswith("sc-domain:"):
        return value[len("sc-domain:"):].strip().strip("/")
    return urllib.parse.urlsplit(value).hostname or ""


def build_get_token_body(domain):
    """Request body for Site Verification webResource.getToken."""
    return {
        "site": {"type": SITE_TYPE, "identifier": domain},
        "verificationMethod": VERIFICATION_METHOD,
    }


def build_insert_body(domain):
    """Request body for Site Verification webResource.insert."""
    return {
        "site": {"type": SITE_TYPE, "identifier": domain},
        "verificationMethod": VERIFICATION_METHOD,
    }


def parse_verification_token(response):
    """The DNS TXT value from a getToken response."""
    return response["token"]


def find_property(sites_response, property_url):
    """The sites.list entry for our property, or None."""
    for entry in sites_response.get("siteEntry", []):
        if entry.get("siteUrl") == property_url:
            return entry
    return None


# ------------------------------------------------------------------ flows
# `api` is any object with get_token(body), insert(body),
# sites_add(site_url) and sites_list() methods returning parsed JSON
# dicts and raising ApiError on failure — tests inject a fake.

def run_token_mode(api, property_url, service_account_email, out=print):
    domain = derive_domain(property_url)
    token = parse_verification_token(api.get_token(build_get_token_body(domain)))
    out("")
    out("SEOLibre ownership workaround — step 1 of 2: get the DNS verification token")
    out("")
    out(f"  Property:        {property_url}")
    out(f"  Domain:          {domain}")
    out(f"  Service account: {service_account_email}")
    out("")
    out("Add this DNS record at your DNS provider:")
    out("")
    out(f"  Host / Name:  @  (the domain itself: {domain})")
    out("  Type:         TXT")
    out(f"  Value:        {token}")
    out("")
    out("Keep any existing google-site-verification TXT records — a domain can")
    out("have several; do not replace or delete the others.")
    out("")
    out("Then wait a few minutes for DNS to propagate and run this script again")
    out('with mode "apply" (or re-run the verify-ownership workflow with mode = apply).')
    out("")
    return token


def run_apply_mode(api, property_url, service_account_email, out=print):
    domain = derive_domain(property_url)
    out("")
    out("SEOLibre ownership workaround — step 2 of 2: verify ownership and register the property")
    out("")
    out(f"  Property:        {property_url}")
    out(f"  Domain:          {domain}")
    out(f"  Service account: {service_account_email}")
    out("")
    out("1. Verifying ownership via the Site Verification API (DNS_TXT)...")
    api.insert(build_insert_body(domain))
    out(f"   OK — the service account is now a verified owner of {domain}.")
    out("2. Registering the property with the Search Console API (sites.add)...")
    api.sites_add(property_url)
    out("   OK.")
    out("3. Checking access (sites.list):")
    entry = find_property(api.sites_list(), property_url)
    if entry is None:
        raise ApiError(
            0,
            f"sites.list does not show {property_url} for the service account "
            "after verification — ownership may still be propagating; wait a "
            "few minutes and run mode \"apply\" again.",
        )
    out(f"   {entry['siteUrl']} — permissionLevel: {entry.get('permissionLevel')}")
    out("")
    out("Done. The service account can now read this property through the API.")
    out('Next: run the "Collect Search Console data" workflow.')
    out("")
    return entry


# ------------------------------------------------------------------ real Google API

class GoogleApi:
    """Thin wrapper over googleapiclient (the libraries the collector
    already uses), converting HTTP errors into ApiError with Google's
    message verbatim."""

    def __init__(self, service_account_info):
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        credentials = service_account.Credentials.from_service_account_info(
            service_account_info, scopes=SCOPES
        )
        self._verification = build(
            "siteVerification", "v1", credentials=credentials, cache_discovery=False
        )
        self._searchconsole = build(
            "searchconsole", "v1", credentials=credentials, cache_discovery=False
        )

    @staticmethod
    def _execute(request):
        from googleapiclient.errors import HttpError

        try:
            return request.execute()
        except HttpError as error:
            status = getattr(error.resp, "status", 0)
            message = str(error)
            try:
                payload = json.loads(error.content.decode("utf-8", "replace"))
                message = payload.get("error", {}).get("message", message)
            except (ValueError, AttributeError):
                pass
            raise ApiError(status, message) from error

    def get_token(self, body):
        return self._execute(self._verification.webResource().getToken(body=body))

    def insert(self, body):
        return self._execute(
            self._verification.webResource().insert(
                verificationMethod=VERIFICATION_METHOD, body=body
            )
        )

    def sites_add(self, site_url):
        return self._execute(self._searchconsole.sites().add(siteUrl=site_url))

    def sites_list(self):
        return self._execute(self._searchconsole.sites().list())


# ------------------------------------------------------------------ entry point

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1 or argv[0] not in ("token", "apply"):
        print("Usage: python setup/verify_ownership.py {token|apply}", file=sys.stderr)
        return 2
    mode = argv[0]

    raw_key = os.environ.get("SERVICE_ACCOUNT_JSON")
    if not raw_key:
        print("Error: SERVICE_ACCOUNT_JSON is not set.", file=sys.stderr)
        return 1
    property_url = os.environ.get("GSC_PROPERTY_URL")
    if not property_url:
        print("Error: GSC_PROPERTY_URL is not set.", file=sys.stderr)
        return 1
    try:
        service_account_info = json.loads(raw_key)
    except ValueError as error:
        print(f"Error: SERVICE_ACCOUNT_JSON is not valid JSON ({error}).", file=sys.stderr)
        return 1

    api = GoogleApi(service_account_info)
    email = service_account_info.get("client_email", "(unknown)")
    try:
        if mode == "token":
            run_token_mode(api, property_url, email)
        else:
            run_apply_mode(api, property_url, email)
    except ApiError as error:
        print(f"Error: HTTP {error.status} — {error.message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
