# SEOLibre MCP server

Connect any MCP-compatible AI agent (Claude, and other MCP clients) to your SEOLibre data with one small Python file. **Zero dependencies** — Python 3.10+ standard library only.

## What it exposes

| Tool | What it answers |
|---|---|
| `get_overview` | Totals + daily rows for the last N days (default 28) |
| `get_top_pages` | Top pages from the latest snapshot |
| `get_top_queries` | Top queries from the latest snapshot |
| `compare_periods` | Last N days vs the previous N days, with change % |
| `get_signals` | Tracked keywords, raw suggestions, Trends interest |
| `get_enriched_suggestions` | Suggestions ranked by appearance frequency (a demand proxy, never a volume), optionally for one keyword |
| `get_opportunities` | Striking distance, CTR opportunities, cannibalization, suggested keywords |
| `get_keyword_analysis` | Best-keywords scorecard (transparent 0-100 score) |
| `get_audit` | Site audit from the public crawl: issues with suggested fixes (piece 9) |
| `get_keyword_bootstrap` | Proposed starter keywords to track, ranked with reasons — proposal only (piece 9) |
| `get_reports` | Weekly report dates available in the data source, newest first (piece 11) |
| `get_latest_report` | The newest weekly report: trend, keyword coverage verdicts, opportunities, audit changes, action proposals (piece 11) |

## Setup

Pick **one** data source:

**A. Local folder** — clone your private data repository anywhere, then point the server at it:

```json
{
  "mcpServers": {
    "seolibre": {
      "command": "python3",
      "args": ["/path/to/seolibre/mcp/seolibre_mcp.py"],
      "env": { "SEOLIBRE_DATA_DIR": "/path/to/seolibre-data" }
    }
  }
}
```

**B. Base URL** — serve or fetch the files over HTTPS. For a private GitHub data repository, add your token; it stays in this local config and is only sent to GitHub:

```json
{
  "mcpServers": {
    "seolibre": {
      "command": "python3",
      "args": ["/path/to/seolibre/mcp/seolibre_mcp.py"],
      "env": {
        "SEOLIBRE_DATA_BASE_URL": "https://raw.githubusercontent.com/your-username/seolibre-data/main/",
        "GITHUB_TOKEN": "github_pat_..."
      }
    }
  }
}
```

That JSON block is the standard MCP client configuration (Claude Desktop: `claude_desktop_config.json`; other clients use the same shape in their own settings). Restart the client, then ask your agent things like:

- "Using SEOLibre, compare my last 28 days to the previous 28."
- "What are my top pages, and which enriched suggestions are new?"

## Privacy

The server runs **on your machine**, reads **your** data repository, and sends nothing anywhere else. Your Search Console numbers never pass through SEOLibre-the-project — there is no SEOLibre server. See the full data contract in [`../api/api.md`](../api/api.md).
