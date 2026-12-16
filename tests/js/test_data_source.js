// Offline tests for dashboard/data-source.js — run: node tests/js/test_data_source.js
"use strict";
const assert = require("assert");
const DS = require("../../dashboard/data-source.js");

function fakeStorage() {
  const map = new Map();
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k)
  };
}

async function main() {
  // parseRepo: plain, URL, and .git forms normalize; junk is rejected
  assert.strictEqual(DS.parseRepo("DukeofDev/seolibre-data"), "DukeofDev/seolibre-data");
  assert.strictEqual(DS.parseRepo("  owner/repo  "), "owner/repo");
  assert.strictEqual(DS.parseRepo("https://github.com/owner/repo"), "owner/repo");
  assert.strictEqual(DS.parseRepo("https://github.com/owner/repo.git"), "owner/repo");
  assert.strictEqual(DS.parseRepo("https://github.com/owner/repo/"), "owner/repo");
  assert.strictEqual(DS.parseRepo(""), null);
  assert.strictEqual(DS.parseRepo(null), null);
  assert.strictEqual(DS.parseRepo("just-a-name"), null);
  assert.strictEqual(DS.parseRepo("a/b/c"), null);
  assert.strictEqual(DS.parseRepo("bad name/repo"), null);
  assert.strictEqual(DS.parseRepo("owner/.."), null);
  assert.strictEqual(DS.DEFAULT_REPO, "DukeofDev/seolibre-data");

  // URL builders: correct hosts/paths, and a token NEVER appears in a URL
  const secret = "github_pat_TESTSECRET";
  assert.strictEqual(
    DS.buildRawUrl("owner/repo", "history/daily.json"),
    "https://raw.githubusercontent.com/owner/repo/main/history/daily.json"
  );
  assert.strictEqual(
    DS.buildRawUrl("owner/repo", "snapshots/2026-11-25.json", "dev"),
    "https://raw.githubusercontent.com/owner/repo/dev/snapshots/2026-11-25.json"
  );
  assert.strictEqual(
    DS.buildContentsApiUrl("owner/repo", "meta.json"),
    "https://api.github.com/repos/owner/repo/contents/meta.json?ref=main"
  );
  assert.ok(!DS.buildRawUrl("owner/repo", "meta.json").includes(secret));
  assert.ok(!DS.buildContentsApiUrl("owner/repo", "meta.json").includes(secret));

  // headers: token only here, as a Bearer Authorization header
  assert.deepStrictEqual(DS.buildHeaders(""), {});
  assert.deepStrictEqual(DS.buildHeaders(null), {});
  const headers = DS.buildHeaders(secret);
  assert.strictEqual(headers.Authorization, "Bearer " + secret);

  // storage round-trip through an injected storage (localStorage in browser)
  const storage = fakeStorage();
  assert.strictEqual(DS.getStoredConnection(storage), null);
  assert.strictEqual(DS.saveConnection(storage, "not a repo", secret), null);
  assert.strictEqual(DS.saveConnection(storage, "owner/repo", ""), null);
  const saved = DS.saveConnection(storage, "https://github.com/owner/repo", secret);
  assert.deepStrictEqual(saved, { repo: "owner/repo", token: secret });
  assert.deepStrictEqual(DS.getStoredConnection(storage), { repo: "owner/repo", token: secret });
  DS.clearConnection(storage);
  assert.strictEqual(DS.getStoredConnection(storage), null);
  assert.strictEqual(DS.getStoredConnection(null), null);

  // resolveSource: demo by default, private only with a stored connection
  const config = { dataSourceBaseUrl: "../data/demo/" };
  assert.deepStrictEqual(DS.resolveSource(config, null), { mode: "demo", baseUrl: "../data/demo/" });
  assert.deepStrictEqual(DS.resolveSource({}, null), { mode: "demo", baseUrl: "../data/demo/" });
  assert.deepStrictEqual(
    DS.resolveSource(config, { repo: "owner/repo", token: secret }),
    { mode: "private", repo: "owner/repo", token: secret, branch: "main" }
  );

  // fetchJson, demo mode: plain relative URL, no Authorization header
  let calls = [];
  const okFetch = (url, options) => {
    calls.push({ url, options });
    return Promise.resolve({ ok: true, json: () => Promise.resolve({ hello: "world" }) });
  };
  const demo = await DS.fetchJson(DS.resolveSource(config, null), "meta.json", okFetch);
  assert.deepStrictEqual(demo, { hello: "world" });
  assert.strictEqual(calls[0].url, "../data/demo/meta.json");
  assert.deepStrictEqual(calls[0].options, {});

  // fetchJson, private mode: raw URL + header; token stays out of the URL
  calls = [];
  const priv = DS.resolveSource(config, { repo: "owner/repo", token: secret });
  await DS.fetchJson(priv, "history/daily.json", okFetch);
  assert.strictEqual(calls[0].url, "https://raw.githubusercontent.com/owner/repo/main/history/daily.json");
  assert.ok(!calls[0].url.includes(secret));
  assert.strictEqual(calls[0].options.headers.Authorization, "Bearer " + secret);

  // fetchJson rejects on a non-OK response so callers can degrade
  const failFetch = () => Promise.resolve({ ok: false, json: () => Promise.resolve(null) });
  await assert.rejects(DS.fetchJson(priv, "meta.json", failFetch));

  console.log("dashboard data-source: all tests passed");
}

main().catch((err) => { console.error(err); process.exit(1); });
