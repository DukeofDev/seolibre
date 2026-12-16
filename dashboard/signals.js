// SEOLibre signals helpers: pure functions over signals.json.
// Trends values are relative interest (0-100), never search volume.
(function () {
  "use strict";

  function latestTrendsValue(entry) {
    var series = entry.trendsInterest;
    if (!series || !series.length) return null;
    return series[series.length - 1].value;
  }

  // Intent groups in display order (piece 8). The collector labels each
  // enriched suggestion with a heuristic `intent` (see collector/intent.py);
  // a missing label — signals written before piece 8 — counts as "other".
  var INTENT_GROUPS = [
    { intent: "informational", label: "Informational" },
    { intent: "transactional", label: "Transactional" },
    { intent: "navigational", label: "Navigational" },
    { intent: "other", label: "Other" }
  ];

  function groupEnrichedByIntent(items) {
    var byIntent = {};
    INTENT_GROUPS.forEach(function (g) { byIntent[g.intent] = []; });
    (items || []).forEach(function (item) {
      var intent = byIntent.hasOwnProperty(item.intent) ? item.intent : "other";
      byIntent[intent].push(item);
    });
    return INTENT_GROUPS
      .map(function (g) { return { intent: g.intent, label: g.label, items: byIntent[g.intent] }; })
      .filter(function (g) { return g.items.length > 0; });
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

  var api = {
    summarizeSignals: summarizeSignals,
    latestTrendsValue: latestTrendsValue,
    groupEnrichedByIntent: groupEnrichedByIntent
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.SEOLibreSignals = api;
})();
