// Offline tests for dashboard signals helpers. Run: node tests/js/test_signals.js
"use strict";
const assert = require("assert");
const S = require("../../dashboard/signals.js");

assert.strictEqual(S.latestTrendsValue({ trendsInterest: null }), null);
assert.strictEqual(S.latestTrendsValue({ trendsInterest: [] }), null);
assert.strictEqual(
  S.latestTrendsValue({ trendsInterest: [{ date: "2026-12-01", value: 42 }, { date: "2026-12-08", value: 57 }] }),
  57
);

const summary = S.summarizeSignals({
  keywords: [
    { keyword: "task manager app", googleSuggestions: ["a", "b"], etsySuggestions: [], etsyStatus: "unavailable", trendsInterest: null },
    { keyword: "sublimation png bundle", googleSuggestions: ["c"], etsySuggestions: ["d"], etsyStatus: "ok", trendsInterest: [{ date: "2026-12-08", value: 63 }] }
  ]
});
assert.strictEqual(summary.length, 2);
assert.strictEqual(summary[0].googleCount, 2);
assert.strictEqual(summary[0].trendsLatest, null);
assert.strictEqual(summary[1].etsyCount, 1);
assert.strictEqual(summary[1].trendsLatest, 63);
assert.deepStrictEqual(S.summarizeSignals(null), []);

// intent grouping (piece 8): fixed display order, empty groups dropped,
// a missing intent label (pre-piece-8 signals) counts as "other"
const grouped = S.groupEnrichedByIntent([
  { text: "task app download", intent: "transactional" },
  { text: "how to plan tasks", intent: "informational" },
  { text: "task app free", intent: "transactional" },
  { text: "legacy suggestion without label" },
  { text: "trello login", intent: "navigational" },
  { text: "weird label", intent: "not-a-real-intent" }
]);
assert.deepStrictEqual(grouped.map((g) => g.intent), ["informational", "transactional", "navigational", "other"]);
assert.strictEqual(grouped[0].label, "Informational");
assert.strictEqual(grouped[1].items.length, 2);
assert.strictEqual(grouped[3].items.length, 2); // missing + unknown labels
assert.deepStrictEqual(S.groupEnrichedByIntent([]), []);
assert.deepStrictEqual(S.groupEnrichedByIntent(null), []);
assert.deepStrictEqual(S.groupEnrichedByIntent([{ text: "x", intent: "other" }]).length, 1);

console.log("dashboard signals: all tests passed");
