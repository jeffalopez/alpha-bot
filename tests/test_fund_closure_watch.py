"""scripts/fund_closure_watch.py on recorded EDGAR full-text-search responses (offline)."""
from __future__ import annotations

import importlib.util
import json
import sys
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "fund_watch"
_spec = importlib.util.spec_from_file_location("fund_watch", ROOT / "scripts" / "fund_closure_watch.py")
W = importlib.util.module_from_spec(_spec)
sys.modules["fund_watch"] = W
_spec.loader.exec_module(W)


def test_funds_are_slot5s_leveraged_etfs():
    funds = W.slot5_funds()
    assert sorted(funds) == ["EFO", "TMF", "TYD", "UGL", "UPRO"]
    assert funds["UPRO"] == "ProShares UltraPro S&P500" and funds["UGL"] == "ProShares Ultra Gold"
    assert "(" not in funds["EFO"]


def test_user_agent_is_generic_and_queries_are_polite():
    assert "@" not in W.USER_AGENT and W.MIN_INTERVAL_S >= 0.1          # SEC fair access: ≤ 10 requests/s
    url = W.query_url("Direxion Daily 20+ Year Treasury Bull 3X", W.date(2026, 11, 4), W.date(2026, 11, 18))
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert q["q"][0].startswith('"Direxion Daily 20+ Year Treasury Bull 3X" (liquidate OR')
    assert q["forms"] == ["497,497K,424B3,8-K"] and q["startdt"] == ["2026-11-04"] and q["enddt"] == ["2026-11-18"]


def test_hits_reported_with_filing_links(capsys):
    seen: list[str] = []

    def get(url: str) -> bytes:
        seen.append(url)
        name = "efts_ugl_2026-03.json" if "Ultra+Gold" in url or "Ultra%20Gold" in url else "efts_empty.json"
        return (FIX / name).read_bytes()

    assert W.main(["--today", "2026-03-31", "--days", "30"], get=get) == 1
    out = capsys.readouterr().out
    assert len(seen) == 5
    assert "2 filing(s) to READ" in out and "UGL: 424B3 2026-03-26" in out
    assert "https://www.sec.gov/Archives/edgar/data/1415311/000119312526126553/d86378d424b3.htm" in out


def test_no_hits_and_failed_query():
    empty = (FIX / "efts_empty.json").read_bytes()
    assert W.main(["--today", "2026-11-18"], get=lambda url: empty) == 0

    def flaky(url: str) -> bytes:
        if "UltraPro" in url:
            raise urllib.error.URLError("timeout")
        return empty

    res = W.scan(W.slot5_funds(), W.date(2026, 11, 4), W.date(2026, 11, 18), flaky)
    assert res["hits"] == [] and len(res["errors"]) == 1 and res["errors"][0].startswith("UPRO")
    assert W.main(["--today", "2026-11-18", "--json"], get=flaky) == 2


def test_parse_hits_fixture_fields():
    hits = W.parse_hits(json.loads((FIX / "efts_ugl_2026-03.json").read_text()), "UGL")
    assert [h["file_date"] for h in hits] == sorted([h["file_date"] for h in hits], reverse=True)
    assert all(h["form"] == "424B3" and h["filer"].startswith("ProShares Trust II") for h in hits)


# ---------------------------------------------------------------------- automation (monitor.yml combined, 2026-11-18)
def _combined_steps():
    import yaml

    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "monitor.yml").read_text())
    return wf["jobs"]["combined"]["steps"]


def test_monitor_runs_the_watch_keyless_fail_soft_on_fridays_before_the_combined_health():
    steps = _combined_steps()
    runs = [s.get("run", "") for s in steps]
    i = next(k for k, r in enumerate(runs) if "fund_closure_watch.py" in r)
    i_comb = next(k for k, r in enumerate(runs) if "alpha_bot.monitor.combined" in r)
    i_push = next(k for k, r in enumerate(runs) if "push_paper_reports.sh" in r)
    assert i < i_comb < i_push                                   # combined.py reads the record it just wrote
    s, run = steps[i], runs[i]
    assert not s.get("env") and "secrets." not in str(s)         # keyless
    assert s.get("continue-on-error") is True and "always()" in s["if"] and s["timeout-minutes"] <= 2
    assert "[ ! -f scripts/fund_closure_watch.py ]" in run and run.index("exit 0") < run.index("timeout 90 ")
    assert 'TZ=America/New_York date +%u)" != 5' in run and '"$WEEKLY" != force' in run       # Fridays (ET) / forced
    assert run.index("date +%u") < run.index("timeout 90 ")
    assert "|| rc=$?" in run and run.rstrip().endswith("exit 0")  # never fails the job
    assert " reports/fund_watch " in runs[i_push]


def test_monitor_step_record_writer_handles_a_result_and_a_crash(tmp_path):
    """The step's inline `python3 -c` writer: {day, exit_code, result}; no/garbled JSON (timeout, crash) → null."""
    import re
    import subprocess

    run = next(s["run"] for s in _combined_steps() if "fund_closure_watch.py" in s.get("run", ""))
    prog = re.search(r"python3 -c '(.*?)' \"\$DAY\"", run, re.S).group(1)
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps({"hits": [], "errors": []}))
    bad.write_text("Traceback ...")
    for src, rc, want in ((good, "0", {"hits": [], "errors": []}), (bad, "124", None)):
        dst = tmp_path / f"{rc}.json"
        subprocess.run([sys.executable, "-c", prog, "2026-11-20", rc, str(src), str(dst)], check=True)
        assert json.loads(dst.read_text()) == {"day": "2026-11-20", "exit_code": int(rc), "result": want}


def _record(tmp_path, day: str, rc: int, result) -> None:
    d = tmp_path / "reports" / "fund_watch"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{day}.json").write_text(json.dumps({"day": day, "exit_code": rc, "result": result}))


def test_combined_raises_log_alerts_for_hits_and_failures(tmp_path):
    from alpha_bot.monitor.combined import fund_watch_block

    today = W.date(2026, 11, 20)
    assert fund_watch_block(tmp_path, today) is None                       # never ran: no alert
    hits = W.parse_hits(json.loads((FIX / "efts_ugl_2026-03.json").read_text()), "UGL")
    _record(tmp_path, "2026-11-13", 0, {"hits": [], "errors": []})
    b = fund_watch_block(tmp_path, today)
    assert b["day"] == "2026-11-13" and b["alerts"] == []
    _record(tmp_path, "2026-11-20", 1, {"hits": hits, "errors": []})       # newest record wins
    b = fund_watch_block(tmp_path, today)
    assert [a["id"] for a in b["alerts"]] == ["fund_watch_hits"] and b["alerts"][0]["tier"] == "LOG"
    assert "UGL 424B3" in b["alerts"][0]["detail"] and "https://www.sec.gov/Archives/" in b["alerts"][0]["detail"]
    _record(tmp_path, "2026-11-20", 2, {"hits": [], "errors": ["UPRO: URLError: timeout"]})
    assert [a["id"] for a in fund_watch_block(tmp_path, today)["alerts"]] == ["fund_watch_failed"]
    _record(tmp_path, "2026-11-20", 124, None)                              # timeout: no JSON result
    a = fund_watch_block(tmp_path, today)["alerts"][0]
    assert a["id"] == "fund_watch_failed" and "124" in a["detail"]
    assert fund_watch_block(tmp_path, W.date(2026, 12, 15)) is None        # stale (> 10 days): no alert


def test_combined_health_lists_the_alert_without_changing_the_tier(tmp_path):
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.monitor.combined import build_health

    cfg = load_slots()
    base = build_health(tmp_path, cfg, W.date(2026, 11, 20))
    _record(tmp_path, "2026-11-20", 2, {"hits": [], "errors": ["UPRO: URLError: timeout"]})
    h = build_health(tmp_path, cfg, W.date(2026, 11, 20))
    assert "fund_watch:fund_watch_failed" in h["open_alerts"] and h["tier"] == base["tier"]
    assert h["fund_watch"]["exit_code"] == 2
    _record(tmp_path, "2026-11-20", 1, {"hits": 7, "errors": None})            # malformed: health.json still builds
    h = build_health(tmp_path, cfg, W.date(2026, 11, 20))
    assert "error" in h["fund_watch"] and h["tier"] == base["tier"]


def test_http_getter_retries_server_errors_not_client_errors(monkeypatch):
    """2026-12-25: one HTTP 500 from EDGAR full-text search left the weekly check incomplete (UGL)."""
    import urllib.error

    calls = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b'{"hits": {"hits": []}}'

    def fake_urlopen(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError(req.full_url, 500, "Internal Server Error", {}, None)
        return Resp()
    monkeypatch.setattr(W.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(W.time, "sleep", lambda s: None)
    assert W.http_getter()("https://example.invalid/x") == b'{"hits": {"hits": []}}' and len(calls) == 2

    calls.clear()

    def not_found(req, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)
    monkeypatch.setattr(W.urllib.request, "urlopen", not_found)
    with pytest.raises(urllib.error.HTTPError):
        W.http_getter()("https://example.invalid/x")
    assert len(calls) == 1
