// SEOLibre signals helpers: pure functions over signals.json.
// Trends values are relative interest (0-100), never search volume.
(function () {
  "use strict";

  function latestTrendsValue(entry) {
    var series = entry.trendsInterest;
    if (!series || !series.length) return null;
    return series[series.length - 1].value;
  }

  function summarizeSignals(doc) {
    if (!doc || !doc.keywords) return [];
    return doc.keywords.map(function (entry) {
      return {
        keyword: entry.keyword,
        googleCount: (entry.googleSuggestions || []).length,
        etsyCount: (entry.etsySuggestions || []).length,
        etsyStatus: entry.etsyStatus || "unavailable",
        trendsLatest: latestTrendsValue(entry)
      };
    });
  }

  var api = { summarizeSignals: summarizeSignals, latestTrendsValue: latestTrendsValue };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.SEOLibreSignals = api;
})();
