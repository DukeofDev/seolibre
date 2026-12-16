// Offline tests for dashboard/metrics.js — run: node tests/js/test_metrics.js
const assert = require("assert");
const M = require("../../dashboard/metrics.js");
const fs = require("fs");
const path = require("path");

const demoDir = path.join(__dirname, "..", "..", "data", "demo");
const history = JSON.parse(fs.readFileSync(path.join(demoDir, "history", "daily.json"), "utf8"));
const meta = JSON.parse(fs.readFileSync(path.join(demoDir, "meta.json"), "utf8"));
const snapshot = JSON.parse(fs.readFileSync(path.join(demoDir, "snapshots", "2026-11-25.json"), "utf8"));

// summarize matches the demo snapshot overview computed by the Python collector
const s = M.summarize(history);
assert.strictEqual(s.clicks, snapshot.overview.clicks);
assert.strictEqual(s.impressions, snapshot.overview.impressions);
assert.ok(Math.abs(s.ctr - snapshot.overview.ctr) < 1e-6);
assert.ok(Math.abs(s.position - snapshot.overview.position) < 0.01);

// empty input is handled, never NaN
const empty = M.summarize([]);
assert.deepStrictEqual(empty, { clicks: 0, impressions: 0, ctr: 0, position: 0, days: 0 });

// 28d range on 7 days of history: current = all rows, previous = null
const cmp = M.periodComparison(history, 28);
assert.strictEqual(cmp.current.clicks, snapshot.overview.clicks);
assert.strictEqual(cmp.previous, null);
assert.strictEqual(cmp.rows.length, 7);

// synthetic 60 days: previous period exists and comparison is sane
const sixty = Array.from({ length: 60 }, (_, i) => ({
  date: `2026-01-${String((i % 28) + 1).padStart(2, "0")}`,
  clicks: i < 30 ? 10 : 20, impressions: 100, ctr: 0.1, position: 10
})).sort((a, b) => (a.date < b.date ? -1 : 1));
const cmp60 = M.periodComparison(sixty, 28);
assert.ok(cmp60.previous !== null);
assert.strictEqual(M.percentChange(20, 10), 1);
assert.strictEqual(M.percentChange(5, 0), null);

// snapshot filename derives from meta.lastRunDate
assert.strictEqual(M.latestSnapshotFile(meta), "snapshots/2026-11-25.json");
assert.strictEqual(M.latestSnapshotFile({}), null);

console.log("dashboard metrics: all tests passed");
