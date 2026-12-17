// SEOLibre dashboard: loads history + latest snapshot JSON and renders them.
// English first (Eric's rule). No trackers, no framework.
(function () {
  "use strict";
  var M = window.SEOLibreMetrics;
  var DS = window.SEOLibreDataSource;
  // Demo data by default; a stored "Connect your data" connection (token in
  // this browser's localStorage only) switches every fetch to the private repo.
  var source = DS.resolveSource(window.SEOLIBRE_CONFIG || {}, DS.loadConnection());
  var state = { history: [], snapshot: null, opportunities: null, range: 28 };

  function fetchData(path) {
    return DS.fetchJson(source, path, function (url, options) { return window.fetch(url, options); });
  }

  function fmtInt(n) { return Math.round(n).toLocaleString("en-US"); }
  function fmtCtr(v) { return (v * 100).toFixed(1) + "%"; }
  function fmtPos(v) { return v.toFixed(1); }

  function setDelta(id, current, previous, invert) {
    var el = document.getElementById(id);
    var change = M.percentChange(current, previous);
    if (change === null) { el.textContent = ""; return; }
    var good = invert ? change < 0 : change > 0;
    el.textContent = (change >= 0 ? "▲ " : "▼ ") + Math.abs(change * 100).toFixed(1) + "% vs previous period";
    el.className = "delta " + (change === 0 ? "" : good ? "up" : "down");
  }

  function drawChart(rows) {
    var canvas = document.getElementById("trend");
    var ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!rows.length) return;
    var max = Math.max.apply(null, rows.map(function (r) { return r.clicks; }).concat([1]));
    var pad = 6, w = canvas.width - pad * 2, h = canvas.height - pad * 2;
    ctx.beginPath();
    rows.forEach(function (r, i) {
      var x = pad + (rows.length === 1 ? w / 2 : (i / (rows.length - 1)) * w);
      var y = pad + h - (r.clicks / max) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = "#2563eb"; ctx.lineWidth = 2; ctx.stroke();
  }

  function fillTable(id, rows, key) {
    var tbody = document.querySelector("#" + id + " tbody");
    tbody.innerHTML = "";
    rows.forEach(function (r) {
      var tr = document.createElement("tr");
      [r[key], fmtInt(r.clicks), fmtInt(r.impressions), fmtCtr(r.ctr), fmtPos(r.position)].forEach(function (v) {
        var td = document.createElement("td"); td.textContent = v; tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    if (!rows.length) {
      var tr = document.createElement("tr");
      var td = document.createElement("td"); td.colSpan = 5; td.textContent = "No data yet.";
      tr.appendChild(td); tbody.appendChild(tr);
    }
  }

  function render() {
    var result = M.periodComparison(state.history, state.range);
    var c = result.current, p = result.previous;
    document.getElementById("m-clicks").textContent = fmtInt(c.clicks);
    document.getElementById("m-impressions").textContent = fmtInt(c.impressions);
    document.getElementById("m-ctr").textContent = fmtCtr(c.ctr);
    document.getElementById("m-position").textContent = fmtPos(c.position);
    if (p) {
      setDelta("d-clicks", c.clicks, p.clicks, false);
      setDelta("d-impressions", c.impressions, p.impressions, false);
      setDelta("d-ctr", c.ctr, p.ctr, false);
      setDelta("d-position", c.position, p.position, true); // lower position is better
    } else {
      ["d-clicks", "d-impressions", "d-ctr", "d-position"].forEach(function (id) { document.getElementById(id).textContent = ""; });
    }
    drawChart(result.rows);
    if (state.snapshot) {
      fillTable("top-pages", state.snapshot.topPages || [], "page");
      fillTable("top-queries", state.snapshot.topQueries || [], "query");
    }
  }

  function renderSignals(doc) {
    var container = document.getElementById("signals");
    container.innerHTML = "";
    if (!doc || !doc.keywords || !doc.keywords.length) {
      container.innerHTML = '<p class="muted">No signals yet — they are collected with the daily run.</p>';
      return;
    }
    doc.keywords.forEach(function (entry) {
      var block = document.createElement("article");
      var title = document.createElement("h3");
      var trends = window.SEOLibreSignals.latestTrendsValue(entry);
      title.textContent = entry.keyword + (trends !== null ? " — Trends interest: " + trends + "/100" : "");
      block.appendChild(title);
      function suggestionList(label, items) {
        var p = document.createElement("p");
        p.textContent = label + ": " + (items && items.length ? items.join(" · ") : "none this run");
        block.appendChild(p);
      }
      suggestionList("Google", entry.googleSuggestions);
      if (entry.etsyStatus === "ok") {
        suggestionList("Etsy", entry.etsySuggestions);
      } else {
        var p = document.createElement("p");
        p.textContent = "Etsy: unavailable this run (Etsy often blocks automated suggestions).";
        block.appendChild(p);
      }
      var enriched = entry.enrichedSuggestions || [];
      if (enriched.length) {
        var heading = document.createElement("p");
        heading.textContent = "Enriched (ranked by appearances across expansions and sources — a demand proxy, not a volume), grouped by search intent (heuristic labels, see collector/intent.py):";
        block.appendChild(heading);
        // Grouped by intent (piece 8): heading count is the group's full
        // size; up to 5 suggestions are listed per group.
        window.SEOLibreSignals.groupEnrichedByIntent(enriched).forEach(function (group) {
          var groupHeading = document.createElement("p");
          groupHeading.className = "intent-heading";
          groupHeading.textContent = group.label + " (" + group.items.length + "):";
          block.appendChild(groupHeading);
          var list = document.createElement("ul");
          group.items.slice(0, 5).forEach(function (item) {
            var li = document.createElement("li");
            li.textContent = item.text + " — " + item.appearances + "× (" + item.sources.join(", ") + ")" + (item.isNew ? " — NEW" : "");
            list.appendChild(li);
          });
          block.appendChild(list);
        });
      }
      // Trends related queries (piece 8): shown only when Trends actually
      // answered this run — the field is absent on rate-limited runs.
      var related = entry.trendsRelated;
      if (related && ((related.top || []).length || (related.rising || []).length)) {
        if ((related.top || []).length) {
          var topLine = document.createElement("p");
          topLine.textContent = "Trends related: " + related.top.slice(0, 5).map(function (r) { return r.query; }).join(" · ");
          block.appendChild(topLine);
        }
        if ((related.rising || []).length) {
          var risingLine = document.createElement("p");
          risingLine.textContent = "Trends rising: " + related.rising.slice(0, 5).map(function (r) { return r.query; }).join(" · ");
          block.appendChild(risingLine);
        }
      }
      container.appendChild(block);
    });
  }

  function loadSignals() {
    fetchData("signals.json")
      .then(renderSignals)
      .catch(function () { renderSignals(null); });
  }

  function fail(message) {
    document.getElementById("status").textContent = message;
    document.getElementById("property-line").textContent = "No data loaded.";
  }

  function load() {
    Promise.all([
      fetchData("history/daily.json"),
      fetchData("meta.json")
    ]).then(function (results) {
      state.history = results[0] || [];
      var meta = results[1] || {};
      document.getElementById("property-line").textContent =
        (meta.property || "Unknown property") + " — " + (meta.totalDays || state.history.length) + " days of history" +
        (meta.lastRunDate ? ", last updated " + meta.lastRunDate : "") +
        (source.mode === "demo" ? " (demo data)" : " (private repo: " + source.repo + ")");
      var snapshotFile = M.latestSnapshotFile(meta);
      if (!snapshotFile) { render(); return; }
      return fetchData(snapshotFile).then(function (snap) {
        state.snapshot = snap; render();
      }).catch(function () { render(); });
    }).catch(function () {
      fail(source.mode === "demo"
        ? "Could not load demo data — check dataSourceBaseUrl in config.js."
        : "Could not load data from private repo " + source.repo + " — check the token under \"Connect your data\" (read-only, Contents permission).");
    });
  }

  document.querySelectorAll(".range-picker button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".range-picker button").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
      state.range = btn.dataset.range === "all" ? "all" : parseInt(btn.dataset.range, 10);
      render();
    });
  });

  function listInto(container, title, items, format) {
    if (!items || !items.length) return;
    var h = document.createElement("h3");
    h.textContent = title;
    container.appendChild(h);
    var ul = document.createElement("ul");
    items.forEach(function (item) {
      var li = document.createElement("li");
      li.textContent = format(item);
      ul.appendChild(li);
    });
    container.appendChild(ul);
  }

  function loadOpportunities() {
    var container = document.getElementById("opportunities");
    // Fixed: this used to read the undefined `SEOLibreConfig`; it now goes
    // through the same fetchData/source logic as every other file.
    fetchData("opportunities.json")
      .then(function (doc) { return doc; }, function () { return null; })
      .then(function (doc) {
        if (!doc) {
          container.innerHTML = "<p class=\"muted\">No opportunities file yet — it is written by the collector on each run.</p>";
          return;
        }
        state.opportunities = doc;
        container.innerHTML = "";
        listInto(container, "Striking distance (position 8–20)", doc.strikingDistance, function (q) {
          return q.query + " — pos " + q.position + ", " + q.impressions + " impr.";
        });
        listInto(container, "CTR opportunities (queries)", (doc.ctrOpportunities || {}).queries, function (q) {
          return q.query + " — CTR " + (q.ctr * 100).toFixed(1) + "% vs ~" + (q.expectedCtr * 100).toFixed(0) + "% expected, ≈" + q.potentialClicks + " clicks to gain";
        });
        listInto(container, "Cannibalization", doc.cannibalization, function (c) {
          return c.query + " — " + c.pages.length + " pages split " + c.totalImpressions + " impr.";
        });
        listInto(container, "Best keywords (scorecard)", (doc.keywordScorecard || []).slice(0, 10), function (q) {
          return q.query + " — score " + q.score + " (" + q.verdict + ")" + (q.isOpportunity ? " — opportunity" : "");
        });
        listInto(container, "Suggested keywords to track", doc.suggestedKeywords, function (c) {
          return c.keyword + " — via " + c.source;
        });
        if (!container.children.length) {
          container.innerHTML = "<p class=\"muted\">Nothing flagged this run.</p>";
        }
      })
      .catch(function () {
        container.innerHTML = "<p class=\"muted\">Opportunities unavailable.</p>";
      });
  }

  // Site audit + keyword bootstrap (piece 9). Both files are optional:
  // when audit.json is missing the whole section hides, like the other
  // optional sections degrade. The audit is a REAL public crawl even in
  // the demo data (unlike the fictional demo metrics) — say so in demo
  // mode so nobody mistakes it for invented numbers.
  function loadAudit() {
    var section = document.getElementById("audit-section");
    var auditContainer = document.getElementById("audit");
    var bootstrapContainer = document.getElementById("bootstrap");
    var A = window.SEOLibreAudit;
    fetchData("audit.json")
      .then(function (doc) { return A.summarizeAudit(doc); }, function () { return null; })
      .then(function (audit) {
        if (!audit) { section.style.display = "none"; return; }
        auditContainer.innerHTML = "";
        var summary = document.createElement("p");
        summary.textContent =
          audit.siteUrl + " — " + audit.pagesAudited + " pages audited on " + audit.auditedAt +
          ": " + audit.warnings + " warning(s), " + audit.infos + " info(s).";
        auditContainer.appendChild(summary);
        if (source.mode === "demo") {
          var note = document.createElement("p");
          note.className = "muted";
          note.textContent = "Demo note: unlike the fictional demo metrics above, this audit is a real crawl of considertaskdone.com made on the date shown.";
          auditContainer.appendChild(note);
        }
        if (!audit.issues.length) {
          var clean = document.createElement("p");
          clean.textContent = "No issues found — every check passed.";
          auditContainer.appendChild(clean);
        }
        var list = document.createElement("ul");
        A.sortIssues(audit.issues).forEach(function (issue) {
          var li = document.createElement("li");
          li.className = "audit-issue severity-" + issue.severity;
          var head = document.createElement("strong");
          head.textContent = (issue.severity === "warning" ? "Warning" : "Info") + " — " + issue.page;
          li.appendChild(head);
          li.appendChild(document.createElement("br"));
          li.appendChild(document.createTextNode(issue.message + " "));
          var fix = document.createElement("em");
          fix.textContent = issue.suggestion;
          li.appendChild(fix);
          list.appendChild(li);
        });
        auditContainer.appendChild(list);
        return fetchData("bootstrap.json")
          .then(function (doc) { return A.summarizeBootstrap(doc); }, function () { return null; })
          .then(function (bootstrap) {
            if (!bootstrap || !bootstrap.proposals.length) return;
            var heading = document.createElement("h3");
            heading.textContent = "Proposed keywords to track";
            bootstrapContainer.appendChild(heading);
            var note = document.createElement("p");
            note.className = "muted";
            note.textContent = "Proposal only — nothing was changed. Adopt a keyword by adding it to collector/tracked_keywords.json. Scores are transparent: suggestion-source demand proxy + intent bonus + page-fit bonus (see collector/bootstrap.py).";
            bootstrapContainer.appendChild(note);
            var ol = document.createElement("ol");
            bootstrap.proposals.forEach(function (proposal) {
              var li = document.createElement("li");
              li.textContent =
                proposal.keyword + " — score " + proposal.score +
                " (" + proposal.reason + ")";
              ol.appendChild(li);
            });
            bootstrapContainer.appendChild(ol);
            if (bootstrap.alreadyTracked.length) {
              var tracked = document.createElement("p");
              tracked.className = "muted";
              tracked.textContent = "Already tracked, so not proposed: " + bootstrap.alreadyTracked.join(", ") + ".";
              bootstrapContainer.appendChild(tracked);
            }
          });
      })
      .catch(function () { section.style.display = "none"; });
  }

  // Weekly reports (piece 11). reports/index.json is optional: when it
  // is missing the whole section hides, like the audit section. In demo
  // mode the sample report is fictional (generated from the demo data)
  // — say so, like the audit section does for its real crawl.
  function renderReport(view) {
    var container = document.getElementById("reports");
    container.innerHTML = "";
    var head = document.createElement("p");
    head.textContent = "Report of " + view.reportDate + (view.property ? " — " + view.property : "");
    container.appendChild(head);
    if (source.mode === "demo") {
      var demoNote = document.createElement("p");
      demoNote.className = "muted";
      demoNote.textContent = "Demo note: this sample report is fictional — it was generated from the fictional demo data so the section can be previewed.";
      container.appendChild(demoNote);
    }
    var overview = view.overview || {};
    var overviewHeading = document.createElement("h3");
    overviewHeading.textContent = "Overview — last 7 days vs previous 7 days";
    container.appendChild(overviewHeading);
    var overviewLine = document.createElement("p");
    if (!overview.currentPeriod) {
      overviewLine.textContent = overview.note || "No data yet.";
      container.appendChild(overviewLine);
    } else {
      var t = overview.currentPeriod.totals;
      overviewLine.textContent =
        overview.currentPeriod.startDate + " to " + overview.currentPeriod.endDate + ": " +
        fmtInt(t.clicks) + " clicks, " + fmtInt(t.impressions) + " impressions, CTR " +
        fmtCtr(t.ctr) + ", avg. position " + fmtPos(t.avgPosition) + ".";
      container.appendChild(overviewLine);
      if (overview.changePercent) {
        var changeLine = document.createElement("p");
        var fmtChange = function (v) { return v === null || v === undefined ? "n/a" : (v >= 0 ? "+" : "") + v.toFixed(1) + "%"; };
        changeLine.textContent =
          "Change vs previous period: clicks " + fmtChange(overview.changePercent.clicks) +
          ", impressions " + fmtChange(overview.changePercent.impressions) +
          ", CTR " + fmtChange(overview.changePercent.ctr) +
          ", position " + fmtChange(overview.changePercent.avgPosition) + ".";
        container.appendChild(changeLine);
      }
      if (overview.note) {
        var noteLine = document.createElement("p");
        noteLine.className = "muted";
        noteLine.textContent = overview.note;
        container.appendChild(noteLine);
      }
    }

    if (view.coverage) {
      var coverageHeading = document.createElement("h3");
      coverageHeading.textContent = "Keyword coverage (" + view.coverage.pagesChecked + " pages checked)";
      container.appendChild(coverageHeading);
      var table = document.createElement("table");
      table.innerHTML = "<thead><tr><th>Keyword</th><th>Verdict</th><th>Best page</th><th>Evidence</th></tr></thead>";
      var tbody = document.createElement("tbody");
      var labels = { "well-covered": "Well covered", "thin": "Thin", "no-page": "No page" };
      window.SEOLibreReports.sortCoverage(view.coverage.keywords).forEach(function (entry) {
        var tr = document.createElement("tr");
        var best = entry.bestPage;
        var cells = [
          entry.keyword,
          labels[entry.verdict] || entry.verdict,
          best ? best.url : "—",
          best
            ? "title: " + (best.inTitle ? "yes" : "no") + ", H1: " + (best.inH1 ? "yes" : "no") + ", " + best.occurrences + " occurrence(s)"
            : "exact phrase found nowhere"
        ];
        cells.forEach(function (value) {
          var td = document.createElement("td"); td.textContent = value; tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      container.appendChild(table);
    }

    if (view.opportunities) {
      listInto(container, "Striking distance (position 8–20)", view.opportunities.strikingDistance, function (q) {
        return q.query + " — pos " + q.position + ", " + q.impressions + " impr.";
      });
      listInto(container, "Best keywords (scorecard)", (view.opportunities.keywordScorecard || []).slice(0, 5), function (q) {
        return q.query + " — score " + q.score + " (" + q.verdict + ")";
      });
      listInto(container, "Suggested keywords to track", view.opportunities.suggestedKeywords, function (c) {
        return c.keyword + " — via " + c.source;
      });
    }

    if (view.audit) {
      var auditHeading = document.createElement("h3");
      auditHeading.textContent = "Site audit changes";
      container.appendChild(auditHeading);
      var auditLine = document.createElement("p");
      if (!view.audit.changes) {
        auditLine.textContent = "First report — no previous audit to compare against. Current audit: " +
          view.audit.warnings + " warning(s), " + view.audit.infos + " info(s).";
      } else {
        auditLine.textContent = "New since the previous report: " + view.audit.changes.new.length +
          ". Resolved: " + view.audit.changes.resolved.length + ".";
      }
      container.appendChild(auditLine);
      if (view.audit.changes) {
        listInto(container, "New issues", view.audit.changes.new, function (issue) {
          return issue.page + " — " + issue.message;
        });
        listInto(container, "Resolved issues", view.audit.changes.resolved, function (issue) {
          return issue.page + " — " + issue.message;
        });
      }
    }

    var actionsHeading = document.createElement("h3");
    actionsHeading.textContent = "Action proposals";
    container.appendChild(actionsHeading);
    if (!view.actions.length) {
      var none = document.createElement("p");
      none.textContent = "No action proposed this week.";
      container.appendChild(none);
    } else {
      var ol = document.createElement("ol");
      view.actions.forEach(function (action) {
        var li = document.createElement("li");
        li.textContent = "[" + action.priority + "] " + action.text;
        ol.appendChild(li);
      });
      container.appendChild(ol);
    }
  }

  function loadReports() {
    var section = document.getElementById("reports-section");
    var picker = document.getElementById("report-picker");
    var R = window.SEOLibreReports;
    fetchData("reports/index.json")
      .then(function (doc) { return R.summarizeReportIndex(doc); }, function () { return null; })
      .then(function (index) {
        if (!index || !index.dates.length) { section.style.display = "none"; return; }
        picker.innerHTML = "";
        index.dates.forEach(function (reportDate) {
          var option = document.createElement("option");
          option.value = reportDate;
          option.textContent = reportDate;
          picker.appendChild(option);
        });
        function showSelected() {
          fetchData("reports/" + picker.value + ".json")
            .then(function (doc) { return R.summarizeReport(doc); }, function () { return null; })
            .then(function (view) {
              if (!view) {
                document.getElementById("reports").innerHTML = '<p class="muted">This report could not be loaded.</p>';
                return;
              }
              renderReport(view);
            });
        }
        picker.addEventListener("change", showSelected);
        showSelected();
      })
      .catch(function () { section.style.display = "none"; });
  }

  // "Connect your data" panel: save/clear the private-repo connection.
  // The token input is never pre-filled with the stored value.
  function initConnectPanel() {
    var repoInput = document.getElementById("data-repo");
    var tokenInput = document.getElementById("data-token");
    var status = document.getElementById("connection-status");
    var connection = DS.loadConnection();
    repoInput.value = connection ? connection.repo : DS.DEFAULT_REPO;
    status.textContent = connection
      ? "Connected to private repo " + connection.repo + " — showing your data."
      : "Not connected — showing fictional demo data.";
    document.getElementById("data-connect").addEventListener("click", function () {
      var saved = DS.saveConnectionHere(repoInput.value, tokenInput.value.trim());
      if (!saved) {
        status.textContent = "Enter a repository as owner/repo and paste a token first.";
        return;
      }
      window.location.reload();
    });
    document.getElementById("data-disconnect").addEventListener("click", function () {
      DS.clearConnectionHere();
      window.location.reload();
    });
  }

  // CSV export (piece 8): client-side only, built from the data already
  // loaded in the page via the pure SEOLibreCsv builder.
  function initCsvButtons() {
    var C = window.SEOLibreCsv;
    function rankedRows(rows, key) {
      return (rows || []).map(function (r) {
        return [r[key], r.clicks, r.impressions, r.ctr, r.position];
      });
    }
    document.getElementById("csv-top-pages").addEventListener("click", function () {
      C.downloadCsv(
        "seolibre-top-pages.csv",
        ["Page", "Clicks", "Impressions", "CTR", "Position"],
        rankedRows(state.snapshot && state.snapshot.topPages, "page")
      );
    });
    document.getElementById("csv-top-queries").addEventListener("click", function () {
      C.downloadCsv(
        "seolibre-top-queries.csv",
        ["Query", "Clicks", "Impressions", "CTR", "Position"],
        rankedRows(state.snapshot && state.snapshot.topQueries, "query")
      );
    });
    document.getElementById("csv-scorecard").addEventListener("click", function () {
      var rows = ((state.opportunities || {}).keywordScorecard || []).map(function (q) {
        return [q.query, q.clicks, q.impressions, q.ctr, q.position, q.score, q.verdict, q.isOpportunity ? "yes" : "no"];
      });
      C.downloadCsv(
        "seolibre-keyword-scorecard.csv",
        ["Query", "Clicks", "Impressions", "CTR", "Position", "Score", "Verdict", "Opportunity"],
        rows
      );
    });
  }

  initConnectPanel();
  initCsvButtons();
  load();
  loadSignals();
  loadOpportunities();
  loadAudit();
  loadReports();
})();
