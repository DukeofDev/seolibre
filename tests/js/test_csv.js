// Offline tests for dashboard CSV export (piece 8). Run: node tests/js/test_csv.js
"use strict";
const assert = require("assert");
const C = require("../../dashboard/csv.js");

// plain fields pass through untouched
assert.strictEqual(C.escapeCsvField("task manager app"), "task manager app");
assert.strictEqual(C.escapeCsvField(42), "42");
assert.strictEqual(C.escapeCsvField(0.0533), "0.0533");
assert.strictEqual(C.escapeCsvField(null), "");
assert.strictEqual(C.escapeCsvField(undefined), "");

// commas, quotes and newlines force quoting; inner quotes are doubled
assert.strictEqual(C.escapeCsvField("a,b"), '"a,b"');
assert.strictEqual(C.escapeCsvField('say "hi"'), '"say ""hi"""');
assert.strictEqual(C.escapeCsvField("line1\nline2"), '"line1\nline2"');
assert.strictEqual(C.escapeCsvField("line1\r\nline2"), '"line1\r\nline2"');

// header row + data rows, CRLF line endings
assert.strictEqual(
  C.toCsv(["Page", "Clicks"], [["/home", 10], ["/pricing, plans", 3]]),
  'Page,Clicks\r\n/home,10\r\n"/pricing, plans",3'
);

// empty rows: header alone, no trailing newline
assert.strictEqual(C.toCsv(["Query", "Score"], []), "Query,Score");
assert.strictEqual(C.toCsv(["Query", "Score"], null), "Query,Score");

// null cells become empty fields
assert.strictEqual(C.toCsv(["A", "B"], [[null, "x"]]), "A,B\r\n,x");

console.log("dashboard csv: all tests passed");
