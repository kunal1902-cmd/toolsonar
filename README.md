# ToolSonar

ToolSonar is an open-source Python CLI and GitHub Action for detecting MCP (Model Context Protocol) tool-routing regressions and confusable tools ("tool soup") after upstream server updates.

Existing MCP tooling checks whether a server's tool definition text changed (lockfiles) or whether tool responses changed (replay). ToolSonar checks agent-side tool-routing stability: when a server modifies tool descriptions or introduces overlapping tools, does a query still route to the expected tool? ToolSonar runs completely offline with zero API keys, using deterministic BM25 ranking and local tokenization.

## Features

- **Snapshot (`toolsonar snapshot`)**: Reads MCP `tools/list` JSON or server configurations and writes a deterministic, redacted snapshot.
- **Token X-ray (`toolsonar xray`)**: Measures per-tool schema token cost using an offline tokenizer to surface context-window bloat.
- **Tool Soup Scanner (`toolsonar scan`)**: Computes BM25 similarity across tool descriptions to flag confusable tool pairs.
- **Routing Regression Tests (`toolsonar test`)**: Evaluates YAML routing assertions (`query` -> `expected_tool`) against a snapshot, diffs routing flips against a `--baseline` snapshot, and outputs a Markdown report suitable for pull request comments.
- **Plugin Directories (`readers/`, `redactors/`)**: Automatically discovers standalone Python modules dropped into `src/toolsonar/readers/` and `src/toolsonar/redactors/`.

## Installation

```bash
pip install .
# Or editable install with development dependencies
pip install -e ".[dev]"
```

Requires Python 3.11 or newer.

## Quickstart

Sample fixtures are included in `examples/` so you can test every command offline:

```bash
# 1. Create clean, redacted snapshots
toolsonar snapshot examples/demo_v1.json -o snapshot_v1.json
toolsonar snapshot examples/demo_v2.json -o snapshot_v2.json

# 2. Inspect per-tool token footprint
toolsonar xray snapshot_v2.json

# 3. Scan for confusable tool pairs
toolsonar scan snapshot_v2.json --threshold 0.65

# 4. Run routing tests and report flips vs baseline (outputs Markdown)
toolsonar test snapshot_v2.json examples/routing_tests.yaml --baseline snapshot_v1.json
```

## Quick CI Recipe

Combine `snapshot`, `xray`, `scan`, and `test` in one GitHub Actions workflow. The example below uses the bundled fixtures so it can be copied and run as-is; replace the paths with your own snapshots and routing tests for a production pipeline.

```yaml
name: ToolSonar CI

on:
  pull_request:
  push:
    branches: [main]

jobs:
  toolsonar:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Install ToolSonar
        run: pip install .
      - name: Generate baseline and current snapshots
        run: |
          toolsonar snapshot examples/demo_v1.json -o snapshot_v1.json
          toolsonar snapshot examples/demo_v2.json -o snapshot_v2.json
      - name: Token X-ray
        run: toolsonar xray snapshot_v2.json
      - name: Scan for tool soup
        run: toolsonar scan snapshot_v2.json --threshold 0.65
      - name: Run routing regression tests
        run: |
          toolsonar test snapshot_v2.json examples/routing_tests.yaml \
            --baseline snapshot_v1.json \
            --output toolsonar-report.md
```

To enforce the gates in CI, add `--fail-on-soup` to `toolsonar scan` and `--fail-on-regression` to `toolsonar test`. The bundled `examples/demo_v2.json` intentionally introduces a routing regression, so those strict flags will exit non-zero against the demo fixture.

> **Upcoming workflow extensions:** once `toolsonar optimize` (zero-flip schema shrinking) and the offline cost estimator in `toolsonar xray` are available, add an optimization step after `snapshot` and read the estimated monthly spend directly from the X-ray table. The recipe above intentionally stays limited to commands that run cleanly offline against `examples/` today.

### Reproducible local run

Every command in this walkthrough runs offline against the bundled `examples/` files:

```bash
toolsonar snapshot examples/demo_v1.json -o snapshot_v1.json
toolsonar snapshot examples/demo_v2.json -o snapshot_v2.json
toolsonar xray snapshot_v2.json
toolsonar scan snapshot_v2.json --threshold 0.65
toolsonar test snapshot_v2.json examples/routing_tests.yaml --baseline snapshot_v1.json
```

Sample `toolsonar xray` output for `examples/demo_v2.json`:

```text
                            Tool Schema Token X-ray
+-----------------------------------------------------------------------------+
| Tool Name               | Token Cost | Description Preview                  |
|-------------------------+------------+--------------------------------------|
| send_email_notification |        152 | Send an email message to a           |
| query_db_records        |         89 | Query records and rows in the        |
| get_user_profile        |         87 | Fetch user profile details including |
| search_database         |         85 | Search records in the primary        |
+-----------------------------------------------------------------------------+

Total Context Footprint: 413 tokens across 4 tools.
```

Sample `toolsonar test` routing flip report for `examples/demo_v2.json` against `examples/demo_v1.json`:

```markdown
## ToolSonar Routing Regression Report

**Summary:** 3/4 tests passed | 1 routing flip(s) detected (1 regression(s))

| Query | Expected Tool | Actual Routed | Baseline Routed | Status |
| --- | --- | --- | --- | --- |
| Can you look up profile information for user 42? | `get_user_profile` | `get_user_profile` | `get_user_profile` | PASS |
| Search the database for active customer accounts | `search_database` | `search_database` | `search_database` | PASS |
| Dispatch an email to test@example.com about the alert | `send_email_notification` | `send_email_notification` | `send_email_notification` | PASS |
| Run a sql statement to fetch recent orders | `search_database` | `query_db_records` | `search_database` | FAIL (REGRESSION) |

### Routing Flips vs Baseline

- **Query:** `Run a sql statement to fetch recent orders`
  - **Expected:** `search_database` | **Baseline:** `search_database` -> **Current:** `query_db_records` (Regression)
```

## GitHub Action Integration

Run ToolSonar in CI to catch routing regressions on pull requests and generate a Markdown summary for PR comments:

```yaml
name: ToolSonar CI

on:
  pull_request:
    paths:
      - 'mcp-servers/**'

jobs:
  routing-regression:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - name: Install ToolSonar
        run: pip install .
      - name: Run Routing Regression Test
        run: |
          toolsonar test current_snapshot.json tests/routing.yaml \
            --baseline baseline_snapshot.json \
            --fail-on-regression > toolsonar-report.md
```

## Contributing

Contributions are welcome. Before opening an issue or pull request, read [CONTRIBUTING.md](CONTRIBUTING.md) and our [Code of Conduct](CODE_OF_CONDUCT.md). In particular:

- Comment `/assign` on an open issue to claim it (maximum 2 open assigned issues per contributor).
- Assigned issues without a linked pull request are automatically unassigned after 24 hours of inactivity.
- Contributors may open up to 5 pull requests per 24 hours.
- Run `ruff check .` and `pytest` locally before submitting a pull request.

## License

Apache-2.0. See [LICENSE](LICENSE).
