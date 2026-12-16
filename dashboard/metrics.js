// Pure metric helpers for the SEOLibre dashboard.
// No DOM, no network: this file is unit-tested offline with Node (tests/js/).
(function (global) {
  "use strict";

  function summarize(rows) {
    var clicks = 0, impressions = 0, weightedPosition = 0;
    rows.forEach(function (r) {
      clicks += r.clicks || 0;
      impressions += r.impressions || 0;
      weightedPosition += (r.position || 0) * (r.impressions || 0);
    });
    return {
      clicks: clicks,
      impressions: impressions,
      ctr: impressions > 0 ? clicks / impressions : 0,
      position: impressions > 0 ? weightedPosition / impressions : 0,
      days: rows.length
    };
  }

  // Compare the last `rangeDays` of history against the period right before it.
  // Returns null for the previous period when history is too short.
  function periodComparison(history, rangeDays) {
    var sorted = history.slice().sort(function (a, b) { return a.date < b.date ? -1 : 1; });
    var currentRows = rangeDays === "all" ? sorted : sorted.slice(-rangeDays);
    var previous = null;
    if (rangeDays !== "all" && sorted.length > currentRows.length) {
      previous = summarize(sorted.slice(Math.max(0, sorted.length - 2 * rangeDays), sorted.length - rangeDays));
    }
    return { current: summarize(currentRows), previous: previous, rows: currentRows };
  }

  function percentChange(current, previous) {
    if (previous === null || previous === undefined || previous === 0) return null;
    return (current - previous) / Math.abs(previous);
  }

  function latestSnapshotFile(meta) {
    // Snapshots are named by run date; the dashboard fetches the one matching
    // meta.lastRunDate. Returns null when meta carries no run date.
    if (!meta || !meta.lastRunDate) return null;
    return "snapshots/" + meta.lastRunDate + ".json";
  }

  var api = { summarize: summarize, periodComparison: periodComparison, percentChange: percentChange, latestSnapshotFile: latestSnapshotFile };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.SEOLibreMetrics = api;
})(typeof window !== "undefined" ? window : globalThis);
