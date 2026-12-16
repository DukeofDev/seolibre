// Offline tests for dashboard audit helpers. Run: node tests/js/test_audit.js
"use strict";
const assert = require("assert");
const A = require("../../dashboard/audit.js");

// summarizeAudit: counts severities from the issues themselves,
// tolerates missing/malformed documents by returning null
assert.strictEqual(A.summarizeAudit(null), null);
assert.strictEqual(A.summarizeAudit({}), null);
assert.strictEqual(A.summarizeAudit({ issues: "nope", pages: [] }), null);

const summary = A.summarizeAudit({
  siteUrl: "https://example.com/",
  auditedAt: "2026-12-16",
  pagesAudited: 3,
  summary: { warnings: 99, infos: 99 }, // ignored: recomputed from issues
  issues: [
    { rule: "missing-title", severity: "warning", page: "https://example.com/a", message: "m", suggestion: "s" },
    { rule: "llms-txt-missing", severity: "info", page: "https://example.com/", message: "m", suggestion: "s" },
    { rule: "thin-content", severity: "warning", page: "https://example.com/b", message: "m", suggestion: "s" }
  ],
  pages: [{ url: "https://example.com/" }, { url: "https://example.com/a" }, { url: "https://example.com/b" }]
});
assert.strictEqual(summary.pagesAudited, 3);
assert.strictEqual(summary.warnings, 2);
assert.strictEqual(summary.infos, 1);
assert.strictEqual(summary.siteUrl, "https://example.com/");

// sortIssues: warnings before infos, input not mutated
const unsorted = [
  { severity: "info", rule: "i1" },
  { severity: "warning", rule: "w1" },
  { severity: "info", rule: "i2" },
  { severity: "warning", rule: "w2" }
];
const sorted = A.sortIssues(unsorted);
assert.deepStrictEqual(sorted.map((i) => i.rule), ["w1", "w2", "i1", "i2"]);
assert.deepStrictEqual(unsorted.map((i) => i.rule), ["i1", "w1", "i2", "w2"]);
assert.deepStrictEqual(A.sortIssues(null), []);

// summarizeBootstrap: proposals sorted by score desc, null tolerated
assert.strictEqual(A.summarizeBootstrap(null), null);
assert.strictEqual(A.summarizeBootstrap({ proposals: "nope" }), null);
const boot = A.summarizeBootstrap({
  generatedAt: "2026-12-16",
  siteUrl: "https://example.com/",
  proposals: [
    { keyword: "low", score: 12 },
    { keyword: "high", score: 88 }
  ],
  alreadyTracked: ["task manager app"]
});
assert.deepStrictEqual(boot.proposals.map((p) => p.keyword), ["high", "low"]);
assert.deepStrictEqual(boot.alreadyTracked, ["task manager app"]);
assert.deepStrictEqual(A.summarizeBootstrap({ proposals: [] }).alreadyTracked, []);

console.log("dashboard audit: all tests passed");
