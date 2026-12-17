// Offline tests for dashboard report helpers. Run: node tests/js/test_reports.js
"use strict";
const assert = require("assert");
const R = require("../../dashboard/reports.js");

// summarizeReportIndex: newest first whatever the file order,
// malformed documents summarize to null
assert.strictEqual(R.summarizeReportIndex(null), null);
assert.strictEqual(R.summarizeReportIndex({}), null);
assert.strictEqual(R.summarizeReportIndex({ reports: "nope" }), null);
const index = R.summarizeReportIndex({ reports: ["2026-11-15", "2026-11-29", "2026-11-22", 42] });
assert.deepStrictEqual(index.dates, ["2026-11-29", "2026-11-22", "2026-11-15"]);
assert.deepStrictEqual(R.summarizeReportIndex({ reports: [] }).dates, []);

// summarizeReport: requires a reportDate and an overview; coverage is
// normalized, unknown verdicts fall back to "no-page"
assert.strictEqual(R.summarizeReport(null), null);
assert.strictEqual(R.summarizeReport({}), null);
assert.strictEqual(R.summarizeReport({ reportDate: "2026-11-29" }), null);
const view = R.summarizeReport({
  reportDate: "2026-11-29",
  property: "sc-domain:demo.example.com",
  overview: { currentPeriod: null, note: "Not enough data yet" },
  coverage: {
    siteUrl: "https://example.com/",
    checkedAt: "2026-11-29",
    pagesChecked: 3,
    keywords: [
      { keyword: "task manager", verdict: "well-covered", bestPage: { url: "https://example.com/", inTitle: true, inH1: false, occurrences: 4 } },
      { keyword: "mystery phrase", verdict: "bogus", bestPage: null }
    ]
  },
  actions: "not-an-array"
});
assert.strictEqual(view.reportDate, "2026-11-29");
assert.strictEqual(view.coverage.pagesChecked, 3);
assert.strictEqual(view.coverage.keywords[0].verdict, "well-covered");
assert.strictEqual(view.coverage.keywords[1].verdict, "no-page");
assert.deepStrictEqual(view.actions, []);

// a report without a coverage section stays renderable
const bare = R.summarizeReport({ reportDate: "2026-11-29", overview: {}, coverage: null });
assert.strictEqual(bare.coverage, null);

// sortCoverage: worst verdicts first, input not mutated
const rows = [
  { keyword: "a", verdict: "well-covered" },
  { keyword: "b", verdict: "no-page" },
  { keyword: "c", verdict: "thin" },
  { keyword: "d", verdict: "no-page" }
];
const sorted = R.sortCoverage(rows);
assert.deepStrictEqual(sorted.map((r) => r.keyword), ["b", "d", "c", "a"]);
assert.deepStrictEqual(rows.map((r) => r.keyword), ["a", "b", "c", "d"]);
assert.deepStrictEqual(R.sortCoverage(null), []);

console.log("dashboard reports: all tests passed");
