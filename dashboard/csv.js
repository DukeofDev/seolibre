// SEOLibre CSV export (piece 8): pure CSV building, unit-tested offline
// (tests/js/test_csv.js). The download itself is a thin browser wrapper
// around the pure function — client-side only, no server involved.
(function (global) {
  "use strict";

  // RFC 4180 escaping: a field containing a comma, a double quote or a
  // newline is wrapped in double quotes, and inner quotes are doubled.
  function escapeCsvField(value) {
    if (value === null || value === undefined) return "";
    var text = String(value);
    if (/[",\n\r]/.test(text)) {
      return '"' + text.replace(/"/g, '""') + '"';
    }
    return text;
  }

  // Headers + rows (arrays of values) -> CSV text, CRLF line endings.
  // With no rows, the result is the header row alone.
  function toCsv(headers, rows) {
    var lines = [headers.map(escapeCsvField).join(",")];
    (rows || []).forEach(function (row) {
      lines.push(row.map(escapeCsvField).join(","));
    });
    return lines.join("\r\n");
  }

  // Browser-only: download CSV text as a file. The UTF-8 BOM makes
  // spreadsheet apps (Excel) detect the encoding correctly.
  function downloadCsv(filename, headers, rows) {
    var blob = new Blob(["\ufeff" + toCsv(headers, rows)], { type: "text/csv;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(function () { URL.revokeObjectURL(url); }, 0);
  }

  var api = { escapeCsvField: escapeCsvField, toCsv: toCsv, downloadCsv: downloadCsv };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.SEOLibreCsv = api;
})(typeof window !== "undefined" ? window : globalThis);
