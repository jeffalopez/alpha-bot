"""Borrow-fee forward archive (data/borrow_fees.py) and its fail-soft monitor step. Offline: no network."""
from __future__ import annotations

import gzip
import io
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import yaml

from alpha_bot.data import borrow_fees as bf

REPO = Path(__file__).resolve().parents[1]
SAMPLE = (REPO / "tests" / "fixtures" / "borrow_fees" / "usa_sample.txt").read_text()
NOW = datetime(2026, 11, 3, 21, 40, tzinfo=UTC)


def test_parse_header_columns_timestamp_and_eof():
    snap = bf.parse(SAMPLE)
    assert snap.asof_raw == "2026.11.03 16:45:02" and snap.asof == datetime(2026, 11, 3, 16, 45, 2)
    assert snap.declared_rows == 7 and len(snap.rows) == 7            # blank and short lines skipped
    gme = next(r for r in snap.rows if r["SYM"] == "GME")
    assert gme["FEERATE"] == "16.0000" and gme["REBATERATE"] == "-12.4197" and gme["AVAILABLE"] == "450000"


def test_parse_reads_columns_by_name_and_falls_back_to_legacy_order():
    reordered = ("#BOF|2026.11.04|09:00\n"
                 "#SYM|CUR|NAME|CON|ISIN|FEERATE|REBATERATE|AVAILABLE\nX|USD|X CORP|1|US1|9.5|-5|10\n")
    r = bf.parse(reordered).rows[0]
    assert r["FEERATE"] == "9.5" and r["REBATERATE"] == "-5"
    no_header = "X|USD|X CORP|1|US1|-5|9.5|10|\n"
    snap = bf.parse(no_header)
    assert snap.rows[0]["FEERATE"] == "9.5" and snap.asof is None and snap.asof_raw == ""


def test_filter_keeps_usd_common_stock_only():
    rows = bf.us_common(bf.parse(SAMPLE).rows)
    assert [r["symbol"] for r in rows] == ["AAPL", "BRK B", "GME"]    # ETF, ADR, warrant, CAD line dropped
    assert rows[2] == {"symbol": "GME", "fee": "16", "rebate": "-12.4197", "available": "450000"}
    assert rows[0]["available"] == ">10000000"


def test_file_named_by_snapshot_date_else_fetch_date(tmp_path):
    assert bf.day_path(tmp_path, bf.parse(SAMPLE), NOW).name == "2026-11-03.csv.gz"
    late = bf.parse(SAMPLE.replace("2026.11.03", "2026.11.02"))
    assert bf.day_path(tmp_path, late, NOW).name == "2026-11-02.csv.gz"   # a stale file keeps its own date
    assert bf.day_path(tmp_path, bf.parse("A|USD|A INC|1|US1|0|0|1\n"), NOW).name == "2026-11-03.csv.gz"


def test_archive_writes_compact_gzip_csv_once(tmp_path):
    p = bf.archive(tmp_path, text=SAMPLE, now=NOW)
    assert p == tmp_path / "2026-11-03.csv.gz"
    raw = gzip.decompress(p.read_bytes()).decode()
    head = raw.splitlines()[0]
    assert head.startswith("# source=ibkr usa.txt asof=2026-11-03T16:45:02")
    assert "fetched_utc=2026-11-03T21:40:00Z" in head
    df = pd.read_csv(io.StringIO(raw), comment="#", dtype=str)
    assert list(df.columns) == ["symbol", "fee", "rebate", "available"] and len(df) == 3
    before = p.read_bytes()
    assert bf.archive(tmp_path, text=SAMPLE.replace("16.0000", "99"), now=NOW) is None   # first snapshot wins
    assert p.read_bytes() == before and not list(tmp_path.glob("*.tmp"))


def test_daily_size_stays_small(tmp_path):
    # 8,000 common-stock lines (about the US file's common-stock count) must stay well under 100 KB gzipped
    lines = ["#BOF|2026.11.03|16:45:02", "#SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|"]
    for i in range(8000):
        fee = "0.2500" if i % 10 else f"{(i % 97) * 0.731:.4f}"
        lines.append(f"S{i:05d}|USD|COMPANY {i} INC|{100000 + i}|US{i:010d}|3.5803|{fee}|{(i * 7919) % 5000000}|")
    p = bf.archive(tmp_path, text="\n".join(lines) + "\n#EOF|8000\n", now=NOW)
    assert p.stat().st_size < 100_000


class _BoomFTP:
    def __init__(self, fail_at):
        self.fail_at, self.quit_called = fail_at, False

    def login(self, user, pw):
        assert user == "shortstock" and pw == ""
        if self.fail_at == "login":
            raise OSError("530 login refused")

    def retrbinary(self, cmd, cb):
        assert cmd == "RETR usa.txt"
        if self.fail_at == "retr":
            raise TimeoutError("timed out")
        cb(SAMPLE.encode())

    def quit(self):
        self.quit_called = True
        raise EOFError("already closed")      # quit errors are swallowed too


def test_fetch_is_fail_soft(tmp_path, capsys):
    def refused(host, timeout):
        raise ConnectionRefusedError("no route")
    assert bf.fetch(ftp_factory=refused) is None
    for where in ("login", "retr"):
        ftp = _BoomFTP(where)
        assert bf.fetch(ftp_factory=lambda h, t, f=ftp: f) is None and ftp.quit_called
    assert "fetch failed" in capsys.readouterr().err
    assert bf.archive(tmp_path, ftp_factory=refused, now=NOW) is None and not any(tmp_path.iterdir())
    ok = _BoomFTP(None)
    assert bf.fetch(ftp_factory=lambda h, t: ok).startswith("#BOF")


def test_fetch_deadline_cuts_a_slow_download():
    class Slow(_BoomFTP):
        def retrbinary(self, cmd, cb):
            cb(b"x")
            cb(b"y")
    assert bf.fetch(ftp_factory=lambda h, t: Slow(None), deadline=-1) is None


def test_cli_always_exits_zero(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "fetch", lambda **kw: None)
    assert bf.main(["archive", "--out", str(tmp_path / "a")]) == 0 and not (tmp_path / "a").exists()
    monkeypatch.setattr(bf, "archive", lambda *a, **k: 1 / 0)
    assert bf.main(["archive", "--out", str(tmp_path)]) == 0
    src = tmp_path / "usa.txt"
    src.write_text(SAMPLE)
    monkeypatch.undo()
    assert bf.main(["archive", "--out", str(tmp_path / "b"), "--from-file", str(src)]) == 0
    assert (tmp_path / "b" / "2026-11-03.csv.gz").exists()


def test_monitor_step_is_fail_soft_inert_safe_and_committed():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())
    steps = wf["jobs"]["combined"]["steps"]
    runs = [s.get("run", "") for s in steps]
    i_bf = next(i for i, r in enumerate(runs) if "alpha_bot.data.borrow_fees archive" in r)
    i_commit = next(i for i, r in enumerate(runs) if "push_paper_reports.sh" in r)
    assert i_bf < i_commit and i_commit == len(steps) - 1
    step = steps[i_bf]
    assert step.get("continue-on-error") is True and "always()" in step["if"] and step["timeout-minutes"] <= 1
    run = step["run"]
    assert "[ ! -f src/alpha_bot/data/borrow_fees.py ]" in run and "exit 0" in run     # older release: skip
    assert run.index("exit 0") < run.index("python -m")
    assert "timeout 50 " in run and run.rstrip().endswith("|| true")
    assert '--out "$OUT/data/forward/borrow_fees"' in run
    assert " data/forward/borrow_fees" in runs[i_commit]                           # same commit as the monitor
    assert all(s.get("env") is None or not any("secrets." in str(v) for v in s["env"].values()) for s in [step])
