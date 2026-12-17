// SEOLibre weekly report helpers: pure functions over reports/index.json
// and reports/YYYY-MM-DD.json (piece 11). Both files are optional — a
// null or malformed document summarizes to null so the section can hide.
(function () {
  "use strict";

  function summarizeReportIndex(doc) {
    if (!doc || !Array.isArray(doc.reports)) return null;
    var dates = doc.reports.filter(function (d) { return typeof d === "string"; });
    dates.sort();
    dates.reverse(); // newest first, whatever order the file used
    return { dates: dates };
  }

  var VERDICTS = ["well-covered", "thin", "no-page"];

  function summarizeCoverage(coverage) {
    if (!coverage || !Array.isArray(coverage.keywords)) return null;
    return {
      siteUrl: coverage.siteUrl || "",
      checkedAt: coverage.checkedAt || "",
      pagesChecked: typeof coverage.pagesChecked === "number" ? coverage.pagesChecked : 0,
      keywords: coverage.keywords.map(function (entry) {
        return {
          keyword: entry.keyword || "",
          verdict: VERDICTS.indexOf(entry.verdict) >= 0 ? entry.verdict : "no-page",
          bestPage: entry.bestPage || null
        };
      })
    };
  }

  function summarizeReport(doc) {
    if (!doc || typeof doc.reportDate !== "string" || !doc.overview) return null;
    return {
      reportDate: doc.reportDate,
      property: doc.property || "",
      siteUrl: doc.siteUrl || "",
      overview: doc.overview,
      signals: doc.signals || null,
      opportunities: doc.opportunities || null,
      audit: doc.audit || null,
      coverage: summarizeCoverage(doc.coverage),
      actions: Array.isArray(doc.actions) ? doc.actions : []
    };
  }

  // Coverage rows sorted worst-first so the gaps are what the eye lands
  // on: no-page, then thin, then well-covered; stable within a verdict.
  var VERDICT_RANK = { "no-page": 0, "thin": 1, "well-covered": 2 };
  function sortCoverage(keywords) {
    return (keywords || []).slice().sort(function (a, b) {
      return VERDICT_RANK[a.verdict] - VERDICT_RANK[b.verdict];
    });
  }

  var api = {
    summarizeReportIndex: summarizeReportIndex,
    summarizeReport: summarizeReport,
    sortCoverage: sortCoverage
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.SEOLibreReports = api;
})();
