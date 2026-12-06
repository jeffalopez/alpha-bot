# Cloud capability probe — 2026-11-01 (scheduled routine, Claude Code on the web)

No secret values recorded. Start time 19:21 UTC.

| Check | Result |
|---|---|
| `PROBE_VAR` | **not visible** (empty) |
| Env var names | 160 total; includes GH_TOKEN, GITHUB_TOKEN, HTTPS_PROXY, AWS_*, CLAUDE_CODE_*; no ALPACA_*, FRED_*, or PROBE_VAR |
| CPU / RAM | 4 vCPU / 15 GiB, no swap |
| Disk | `/` and `/tmp` the same volume: 31G available (252G device, 8.5G used) |
| Python | 3.11.18 (no python3.12 on PATH; the repo works on 3.11) |
| Kernel | Linux vm 6.18.44-fc-v185 x86_64 |
| ulimit | core 0, data/file size unlimited |
| Tools | gh, git, pip3, uv all present |
| `gh auth status` | **fails**: "The token in GH_TOKEN is invalid" (GitHub MCP tools work instead) |
| venv + `pip install -e '.[dev]'` | OK, 27 s (pypi.org reachable, not proxied) |
| `pytest -q` | 926 passed, 2 skipped, 2 deselected, 15 warnings; 111 s |
| data.alpaca.markets | **000, proxy CONNECT 403 (blocked)** |
| paper-api.alpaca.markets | **000, blocked (403)** |
| www.sec.gov company_tickers.json | **000, blocked (403)** |
| data.sec.gov companyfacts | **000, blocked (403)** |
| query1.finance.yahoo.com | **000, blocked (403)** |
| api.stlouisfed.org | **000, blocked (403)** |
| github.com | 400 (reachable; bare GET of the root through proxy) |
| api.github.com/repos/jeffalopez/alpha-bot | 200 |
| SEC 50 MB download speed | **not measurable**, host blocked (code 000) |

Cause of the network failures: the environment's network policy (agent proxy) rejects CONNECT to
these hosts. Fix: environment settings → Network access → add the hosts under Allowed domains
(keep "Allow package managers" ticked), or choose a broader level.
See https://code.claude.com/docs/en/cloud-environments#network-access
