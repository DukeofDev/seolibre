// SEOLibre site audit helpers: pure functions over audit.json and
// bootstrap.json (piece 9). Both files are optional — a null or
// malformed document summarizes to null so the section can hide.
(function () {
  "use strict";

  function summarizeAudit(doc) {
    if (!doc || !Array.isArray(doc.issues) || !Array.isArray(doc.pages)) return null;
    var warnings = 0, infos = 0;
    doc.issues.forEach(function (issue) {
      if (issue.severity === "warning") warnings += 1;
      else if (issue.severity === "info") infos += 1;
    });
    return {
      siteUrl: doc.siteUrl || "",
      auditedAt: doc.auditedAt || "",
      pagesAudited: typeof doc.pagesAudited === "number" ? doc.pagesAudited : doc.pages.length,
      warnings: warnings,
      infos: infos,
      issues: doc.issues
    };
  }

  // Warnings first (they matter more), then infos; stable within each.
  var SEVERITY_RANK = { warning: 0, info: 1 };
  function sortIssues(issues) {
    function rankOf(issue) {
      return Object.prototype.hasOwnProperty.call(SEVERITY_RANK, issue.severity)
        ? SEVERITY_RANK[issue.severity]
        : 2;
    }
    return (issues || []).slice().sort(function (a, b) { return rankOf(a) - rankOf(b); });
  }

  function summarizeBootstrap(doc) {
    if (!doc || !Array.isArray(doc.proposals)) return null;
    return {
      generatedAt: doc.generatedAt || "",
      siteUrl: doc.siteUrl || "",
      proposals: doc.proposals.slice().sort(function (a, b) { return b.score - a.score; }),
      alreadyTracked: doc.alreadyTracked || []
    };
  }

  var api = {
    summarizeAudit: summarizeAudit,
    sortIssues: sortIssues,
    summarizeBootstrap: summarizeBootstrap
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.SEOLibreAudit = api;
})();
