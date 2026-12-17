"""Offline tests for the ownership workaround (piece 10). No network:
the Google API layer is a recording fake, so both modes are
deterministic."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "setup"))

from verify_ownership import (  # noqa: E402
    ApiError,
    build_get_token_body,
    build_insert_body,
    derive_domain,
    find_property,
    parse_verification_token,
    run_apply_mode,
    run_token_mode,
)

PROPERTY = "sc-domain:example.com"
EMAIL = "seolibre-collector@your-project.iam.gserviceaccount.com"
TOKEN = "google-site-verification=TESTTOKEN123"


class FakeApi:
    """Records calls in order; returns canned responses or raises."""

    def __init__(self, sites=None, insert_error=None):
        self.calls = []
        self._sites = sites if sites is not None else {
            "siteEntry": [
                {"siteUrl": "sc-domain:other.example", "permissionLevel": "siteRestrictedUser"},
                {"siteUrl": PROPERTY, "permissionLevel": "siteOwner"},
            ]
        }
        self._insert_error = insert_error

    def get_token(self, body):
        self.calls.append(("get_token", body))
        return {"token": TOKEN, "method": "DNS_TXT"}

    def insert(self, body):
        self.calls.append(("insert", body))
        if self._insert_error:
            raise self._insert_error
        return {"site": body["site"], "owners": [EMAIL]}

    def sites_add(self, site_url):
        self.calls.append(("sites_add", site_url))
        return {}

    def sites_list(self):
        self.calls.append(("sites_list", None))
        return self._sites


class DeriveDomainTest(unittest.TestCase):
    def test_domain_property(self):
        self.assertEqual(derive_domain("sc-domain:example.com"), "example.com")

    def test_domain_property_with_whitespace_and_slash(self):
        self.assertEqual(derive_domain(" sc-domain:example.com/ "), "example.com")

    def test_url_prefix_property(self):
        self.assertEqual(derive_domain("https://example.com/"), "example.com")

    def test_url_prefix_with_subdomain_and_path(self):
        self.assertEqual(
            derive_domain("https://www.example.com/blog/"), "www.example.com"
        )


class BodyBuildersTest(unittest.TestCase):
    def test_get_token_body(self):
        self.assertEqual(
            build_get_token_body("example.com"),
            {
                "site": {"type": "INET_DOMAIN", "identifier": "example.com"},
                "verificationMethod": "DNS_TXT",
            },
        )

    def test_insert_body(self):
        self.assertEqual(
            build_insert_body("example.com"),
            {
                "site": {"type": "INET_DOMAIN", "identifier": "example.com"},
                "verificationMethod": "DNS_TXT",
            },
        )

    def test_parse_token(self):
        self.assertEqual(parse_verification_token({"token": TOKEN}), TOKEN)


class FindPropertyTest(unittest.TestCase):
    def test_found(self):
        entry = find_property(FakeApi()._sites, PROPERTY)
        self.assertEqual(entry["permissionLevel"], "siteOwner")

    def test_missing(self):
        self.assertIsNone(find_property({"siteEntry": []}, PROPERTY))
        self.assertIsNone(find_property({}, PROPERTY))


class TokenModeTest(unittest.TestCase):
    def test_prints_the_exact_dns_record(self):
        api = FakeApi()
        lines = []
        token = run_token_mode(api, PROPERTY, EMAIL, out=lines.append)
        self.assertEqual(token, TOKEN)
        text = "\n".join(lines)
        self.assertIn("Host / Name:  @  (the domain itself: example.com)", text)
        self.assertIn("Type:         TXT", text)
        self.assertIn(f"Value:        {TOKEN}", text)
        self.assertIn("Keep any existing google-site-verification TXT records", text)
        self.assertEqual(api.calls[0][0], "get_token")
        self.assertEqual(
            api.calls[0][1]["site"],
            {"type": "INET_DOMAIN", "identifier": "example.com"},
        )

    def test_url_prefix_property_derives_domain(self):
        api = FakeApi()
        lines = []
        run_token_mode(api, "https://example.com/", EMAIL, out=lines.append)
        self.assertIn("Domain:          example.com", "\n".join(lines))


class ApplyModeTest(unittest.TestCase):
    def test_happy_path_order_and_proof(self):
        api = FakeApi()
        lines = []
        entry = run_apply_mode(api, PROPERTY, EMAIL, out=lines.append)
        self.assertEqual(
            [name for name, _ in api.calls], ["insert", "sites_add", "sites_list"]
        )
        self.assertEqual(api.calls[1][1], PROPERTY)
        self.assertEqual(entry["permissionLevel"], "siteOwner")
        text = "\n".join(lines)
        self.assertIn(f"{PROPERTY} — permissionLevel: siteOwner", text)
        self.assertIn("Collect Search Console data", text)

    def test_insert_error_propagates_verbatim(self):
        api = FakeApi(insert_error=ApiError(400, "The site could not be verified."))
        with self.assertRaises(ApiError) as caught:
            run_apply_mode(api, PROPERTY, EMAIL, out=lambda line: None)
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.message, "The site could not be verified.")
        # Nothing after the failed insert may run.
        self.assertEqual([name for name, _ in api.calls], ["insert"])

    def test_property_missing_from_sites_list_is_an_honest_error(self):
        api = FakeApi(sites={"siteEntry": []})
        with self.assertRaises(ApiError) as caught:
            run_apply_mode(api, PROPERTY, EMAIL, out=lambda line: None)
        self.assertIn("propagating", caught.exception.message)


if __name__ == "__main__":
    unittest.main()
