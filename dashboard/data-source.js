// SEOLibre dashboard data source: demo files (default) or the user's own
// private data repo on GitHub ("Connect your data").
// Pure logic (URL building, headers, storage) is unit-tested offline with
// Node (tests/js/test_data_source.js); this file holds no DOM code.
//
// Privacy rules:
// - The GitHub token is stored ONLY in this browser's localStorage.
// - The token is sent ONLY as an Authorization header to GitHub hosts.
// - The token is NEVER placed in a URL and NEVER logged.
(function (global) {
  "use strict";

  var DEFAULT_REPO = "DukeofDev/seolibre-data";
  var DEFAULT_BRANCH = "main";
  var REPO_STORAGE_KEY = "seolibre.dataRepo";
  var TOKEN_STORAGE_KEY = "seolibre.dataToken";
  var RAW_BASE = "https://raw.githubusercontent.com/";
  var API_BASE = "https://api.github.com/repos/";

  // Accept "owner/repo" or a full "https://github.com/owner/repo" URL
  // (with optional trailing slash or .git). Returns "owner/repo" or null.
  function parseRepo(input) {
    if (!input || typeof input !== "string") return null;
    var value = input.trim();
    var match = value.match(/^https?:\/\/github\.com\/([^/]+)\/([^/]+?)(?:\.git)?\/?$/);
    if (match) value = match[1] + "/" + match[2];
    var parts = value.split("/");
    if (parts.length !== 2) return null;
    var namePattern = /^[A-Za-z0-9][A-Za-z0-9_.-]*$/;
    if (!namePattern.test(parts[0]) || !namePattern.test(parts[1])) return null;
    if (parts[1] === "." || parts[1] === "..") return null;
    return parts[0] + "/" + parts[1];
  }

  // Raw-content URL for a file in the repo. Carries no credential: the
  // token travels in the Authorization header instead (see buildHeaders).
  function buildRawUrl(repo, path, branch) {
    var cleanPath = String(path).replace(/^\/+/, "").split("/").map(encodeURIComponent).join("/");
    return RAW_BASE + repo + "/" + (branch || DEFAULT_BRANCH) + "/" + cleanPath;
  }

  // Contents-API URL for the same file (alternative route; the caller asks
  // for the raw media type so the response body is the file itself).
  function buildContentsApiUrl(repo, path, branch) {
    var cleanPath = String(path).replace(/^\/+/, "").split("/").map(encodeURIComponent).join("/");
    return API_BASE + repo + "/contents/" + cleanPath + "?ref=" + encodeURIComponent(branch || DEFAULT_BRANCH);
  }

  function buildHeaders(token) {
    if (!token) return {};
    return { Authorization: "Bearer " + token, Accept: "application/vnd.github.raw+json" };
  }

  function getStoredConnection(storage) {
    if (!storage) return null;
    var repo = parseRepo(storage.getItem(REPO_STORAGE_KEY) || "");
    var token = storage.getItem(TOKEN_STORAGE_KEY) || "";
    if (!repo || !token) return null;
    return { repo: repo, token: token };
  }

  function saveConnection(storage, repoInput, token) {
    var repo = parseRepo(repoInput || "");
    if (!repo || !token) return null;
    storage.setItem(REPO_STORAGE_KEY, repo);
    storage.setItem(TOKEN_STORAGE_KEY, token);
    return { repo: repo, token: token };
  }

  function clearConnection(storage) {
    if (!storage) return;
    storage.removeItem(REPO_STORAGE_KEY);
    storage.removeItem(TOKEN_STORAGE_KEY);
  }

  // Demo mode unless a valid stored connection exists.
  function resolveSource(config, connection) {
    if (connection && connection.repo && connection.token) {
      return { mode: "private", repo: connection.repo, token: connection.token, branch: DEFAULT_BRANCH };
    }
    return { mode: "demo", baseUrl: (config && config.dataSourceBaseUrl) || "../data/demo/" };
  }

  // Fetch and parse one data file (e.g. "history/daily.json") from the
  // resolved source. Rejects on a non-OK response so callers can degrade.
  function fetchJson(source, path, fetchImpl) {
    var url, options;
    if (source.mode === "private") {
      url = buildRawUrl(source.repo, path, source.branch);
      options = { headers: buildHeaders(source.token) };
    } else {
      url = source.baseUrl + path;
      options = {};
    }
    return fetchImpl(url, options).then(function (r) {
      if (!r.ok) throw new Error("fetch failed: " + path);
      return r.json();
    });
  }

  function defaultStorage() {
    try { return global.localStorage || null; } catch (e) { return null; }
  }

  function loadConnection() { return getStoredConnection(defaultStorage()); }

  var api = {
    DEFAULT_REPO: DEFAULT_REPO,
    DEFAULT_BRANCH: DEFAULT_BRANCH,
    REPO_STORAGE_KEY: REPO_STORAGE_KEY,
    TOKEN_STORAGE_KEY: TOKEN_STORAGE_KEY,
    parseRepo: parseRepo,
    buildRawUrl: buildRawUrl,
    buildContentsApiUrl: buildContentsApiUrl,
    buildHeaders: buildHeaders,
    getStoredConnection: getStoredConnection,
    saveConnection: saveConnection,
    clearConnection: clearConnection,
    resolveSource: resolveSource,
    fetchJson: fetchJson,
    loadConnection: loadConnection,
    saveConnectionHere: function (repoInput, token) { return saveConnection(defaultStorage(), repoInput, token); },
    clearConnectionHere: function () { clearConnection(defaultStorage()); }
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.SEOLibreDataSource = api;
})(typeof window !== "undefined" ? window : globalThis);
