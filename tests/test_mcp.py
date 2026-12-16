"""Offline tests for the MCP server: a real stdio JSON-RPC roundtrip
against the shipped demo data. No network."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SERVER = REPO / "mcp" / "seolibre_mcp.py"
DEMO_DIR = REPO / "data" / "demo"


def rpc(proc, request):
    proc.stdin.write(json.dumps(request) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


class McpServerTest(unittest.TestCase):
    def setUp(self):
        env = dict(os.environ, SEOLIBRE_DATA_DIR=str(DEMO_DIR))
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env=env,
        )

    def tearDown(self):
        self.proc.stdin.close()
        self.proc.terminate()

    def test_initialize_and_tools_list(self):
        response = rpc(self.proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(response["result"]["serverInfo"]["name"], "seolibre")
        response = rpc(self.proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertEqual(
            names,
            {
                "get_overview",
                "get_top_pages",
                "get_top_queries",
                "compare_periods",
                "get_signals",
                "get_enriched_suggestions",
                "get_opportunities",
                "get_keyword_analysis",
            },
        )

    def test_tool_calls_against_demo_data(self):
        rpc(self.proc, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})

        def call(request_id, name, arguments=None):
            response = rpc(
                self.proc,
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments or {}},
                },
            )
            self.assertFalse(response["result"]["isError"], response)
            return json.loads(response["result"]["content"][0]["text"])

        overview = call(2, "get_overview", {"days": 28})
        self.assertEqual(overview["totals"]["clicks"], 369)
        self.assertEqual(overview["totals"]["impressions"], 7940)

        comparison = call(3, "compare_periods", {"days": 7})
        self.assertIn("current", comparison)

        pages = call(4, "get_top_pages", {"limit": 3})
        self.assertEqual(len(pages["pages"]), 3)

        enriched = call(5, "get_enriched_suggestions", {"keyword": "adhd task app"})
        self.assertEqual(len(enriched["keywords"]), 1)
        self.assertTrue(enriched["keywords"][0]["enrichedSuggestions"])

    def test_unknown_tool_is_an_error(self):
        response = rpc(
            self.proc,
            {
                "jsonrpc": "2.0",
                "id": 9,
                "method": "tools/call",
                "params": {"name": "nope", "arguments": {}},
            },
        )
        self.assertIn("error", response)


if __name__ == "__main__":
    unittest.main()
