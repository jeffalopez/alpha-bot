"""G5 forward-data archive (data/forward_archive.py) and its fail-soft monitor step. Offline: recorded samples only."""
from __future__ import annotations

import csv
import gzip
import io
import urllib.error
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
import yaml

from alpha_bot.data import forward_archive as fa

REPO = Path(__file__).resolve().parents[1]
FIX = REPO / "tests" / "fixtures" / "forward_archive"
CNMS = (FIX / "CNMSshvol20261117_sample.txt").read_bytes()
IDX = (FIX / "form.20261117_sample.idx").read_bytes()
NOW = datetime(2026, 11, 18, 21, 40, tzinfo=UTC)       # Wednesday, after the monitor's close run


def _spy_grid() -> list[list]:
    rows = list(csv.reader(io.StringIO((FIX / "navhist-us-en-spy_head.csv").read_text())))
    return [[float(c) if c.replace(".", "", 1).isdigit() else c for c in r] for r in rows]


def _xlsx(grid: list[list]) -> bytes:
    """A minimal real .xlsx (inline strings) of the recorded SSGA sheet head, read back by data/xlsx.py."""
    def cell(j, i, v):
        ref = f"{chr(65 + j)}{i}"
        if isinstance(v, float):
            return f'<c r="{ref}"><v>{v!r}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>' if v != "" else ""
    rows = "".join(f'<row r="{i}">' + "".join(cell(j, i, v) for j, v in enumerate(r)) + "</row>"
                   for i, r in enumerate(grid, 1))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rel}><sheets><sheet name="navhist" sheetId="1" '
                                      f'r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="http://schemas.openxmlformats.org/'
                   'officeDocument/2006/relationships/worksheet"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{rows}</sheetData></worksheet>")
    return buf.getvalue()


def _read(path: Path) -> tuple[str, pd.DataFrame]:
    raw = gzip.decompress(path.read_bytes()).decode()
    return raw.splitlines()[0], pd.read_csv(io.StringIO(raw), comment="#", dtype=str)


class FakeWeb:
    """url -> bytes; anything else is 'not posted' (None), like a 403/404."""

    def __init__(self, pages: dict[str, bytes]):
        self.pages, self.calls = pages, []

    def __call__(self, url):
        self.calls.append(url)
        return self.pages.get(url)


def test_recent_weekdays_skip_weekends():
    assert fa.recent_weekdays(datetime(2026, 11, 16, tzinfo=UTC), 3) == [date(2026, 11, 16), date(2026, 11, 13),
                                                                          date(2026, 11, 12)]
    assert fa.recent_weekdays(NOW, 2, include_today=False) == [date(2026, 11, 17), date(2026, 11, 16)]


def test_parse_finra_rounds_filters_and_validates():
    rows = fa.parse_finra(CNMS.decode(), date(2026, 11, 17))
    assert [r[0] for r in rows] == ["A", "AA", "AAPL", "GME", "SPY"]       # < 100k total volume dropped, trailer too
    assert rows[2] == ["AAPL", 4913441, 53683, 11632336, "B Q N"]
    assert fa.parse_finra(CNMS.decode(), date(2026, 11, 16)) is None       # a file for another date is rejected
    assert fa.parse_finra("<html>Access Denied</html>") is None
    assert len(fa.parse_finra(CNMS.decode(), min_volume=0)) == 9


def test_finra_archive_point_in_time_and_revisions(tmp_path):
    url = fa.FINRA_URL.format(ymd="20261117")
    web = FakeWeb({url: CNMS})
    [p] = fa.archive_finra(tmp_path, web, NOW)
    assert p == tmp_path / "finra_shvol" / "2026-11-17.csv.gz" and len(web.calls) == fa.FINRA_LOOKBACK
    head, df = _read(p)
    assert "source_date=2026-11-17" in head and "fetched_utc=2026-11-18T21:40:00Z" in head and url in head
    assert list(df.columns) == ["symbol", "short_volume", "short_exempt_volume", "total_volume", "market"]
    assert fa.archive_finra(tmp_path, web, NOW) == []                       # same content: nothing new
    later = datetime(2026, 11, 19, 21, 40, tzinfo=UTC)
    web.pages[url] = CNMS.replace(b"4913440.832171", b"5000000")           # FINRA re-posted an "Updated" file
    [rev] = fa.archive_finra(tmp_path, web, later)
    assert rev.name == "2026-11-17.rev-20261119T2140Z.csv.gz"
    assert _read(rev)[1].set_index("symbol").loc["AAPL", "short_volume"] == "5000000"
    assert _read(p)[1].set_index("symbol").loc["AAPL", "short_volume"] == "4913441"   # first copy kept
    assert fa.archive_finra(tmp_path, web, later) == []


def test_parse_form144_keeps_only_144_lines():
    rows = fa.parse_form144(IDX.decode("latin-1"))
    assert [r[0] for r in rows] == ["144", "144", "144", "144/A"]
    assert rows[0] == ["144", '"ACM Research, Inc."', "1680062", "20261117",
                       "edgar/data/1680062/0001950047-26-011202.txt"]
    assert fa.parse_form144("<html>Request Rate Threshold Exceeded</html>") is None


def test_form144_archive_once_per_day(tmp_path):
    url = fa.SEC_URL.format(y=2026, q=4, ymd="20261117")
    web = FakeWeb({url: IDX})
    [p] = fa.archive_form144(tmp_path, web, NOW)
    assert p.name == "2026-11-17.csv.gz" and fa.SEC_URL.format(y=2026, q=4, ymd="20261118") not in web.calls
    head, df = _read(p)
    assert "source=sec_edgar_form_idx_144" in head and len(df) == 4 and df.loc[0, "company"] == "ACM Research, Inc."
    n = len(web.calls)
    assert fa.archive_form144(tmp_path, web, NOW) == [] and url not in web.calls[n:]   # archived days not re-fetched


def test_parse_ssga_and_xlsx_roundtrip():
    grid = _spy_grid()
    rows = fa.parse_ssga(grid, "SPY")
    assert len(rows) == fa.SSGA_KEEP_ROWS and rows[0] == ["SPY", "2026-11-17", "732.155066", "1070632116",
                                                          "783868727343.53"]
    assert fa.parse_ssga(grid, "BIL") is None                              # someone else's sheet
    assert fa.parse_ssga([["<html>"]], "SPY") is None
    assert fa.parse_ssga(fa._xlsx_grid(_xlsx(grid)), "SPY") == rows
    serial = [r[:] for r in grid]
    serial[3][0] = 46343.0                                                 # Excel serial for 2026-11-17
    assert fa.parse_ssga(serial, "SPY")[0][1] == "2026-11-17"


def test_etf_archive_tolerates_bad_pages(tmp_path):
    good = _xlsx(_spy_grid())
    web = FakeWeb({fa.SSGA_URL.format(t="spy"): good, fa.SSGA_URL.format(t="bil"): b"<html>moved</html>"})
    [p] = fa.archive_etf(tmp_path, web, NOW, tickers=("SPY", "BIL", "XLK"))
    head, df = _read(p)
    assert p.name == "2026-11-18.csv.gz" and set(df["ticker"]) == {"SPY"} and "source_date=2026-11-17" in head
    assert fa.archive_etf(tmp_path, web, NOW) == []                          # one file per fetch day
    assert fa.archive_etf(tmp_path / "x", FakeWeb({}), NOW) == [] and not (tmp_path / "x").exists()


def test_daily_footprint_is_small(tmp_path):
    lines = [fa.FINRA_HEADER] + [f"20261117|S{i:05d}|{i * 37 % 900000}.5|{i % 50}|{100000 + i * 911}.25|B,Q,N"
                                 for i in range(6000)]
    web = FakeWeb({fa.FINRA_URL.format(ymd="20261117"): "\n".join(lines).encode()})
    [p] = fa.archive_finra(tmp_path, web, NOW)
    assert p.stat().st_size < 150_000


def test_http_getter_is_fail_soft(capsys):
    def boom(req, timeout):
        assert req.get_header("User-agent") == fa.USER_AGENT and "@" not in fa.USER_AGENT
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)
    assert fa.HttpGetter(opener=boom)("https://example.test/a") is None
    assert "403 (not posted)" in capsys.readouterr().err

    def refused(req, timeout):
        raise ConnectionRefusedError("no route")
    assert fa.HttpGetter(opener=refused)("https://example.test/b") is None
    assert fa.HttpGetter(deadline=-1, opener=lambda r, timeout: 1 / 0)("https://example.test/c") is None

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    assert fa.HttpGetter(opener=lambda r, timeout: Resp(b"ok"))("https://example.test/d") == b"ok"


def test_run_isolates_sources_and_cli_exits_zero(tmp_path, monkeypatch):
    def bad(out, get, now):
        raise RuntimeError("parser exploded")
    monkeypatch.setitem(fa.SOURCES, "finra", bad)
    url = fa.SEC_URL.format(y=2026, q=4, ymd="20261117")
    done = fa.run(tmp_path, ("finra", "form144"), get=FakeWeb({url: IDX}), now=NOW)
    assert done["finra"] == [] and len(done["form144"]) == 1
    monkeypatch.setattr(fa, "run", lambda *a, **k: 1 / 0)
    assert fa.main(["run", "--out", str(tmp_path)]) == 0
    monkeypatch.undo()
    monkeypatch.setattr(fa, "HttpGetter", lambda: FakeWeb({}))
    assert fa.main(["run", "--out", str(tmp_path / "n"), "--sources", "finra,bogus"]) == 0


def test_monitor_step_is_fail_soft_keyless_and_committed():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())
    steps = wf["jobs"]["combined"]["steps"]
    runs = [s.get("run", "") for s in steps]
    i_fa = next(i for i, r in enumerate(runs) if "alpha_bot.data.forward_archive run" in r)
    i_commit = next(i for i, r in enumerate(runs) if "push_paper_reports.sh" in r)
    assert i_fa < i_commit and i_commit == len(steps) - 1
    step = steps[i_fa]
    assert step.get("continue-on-error") is True and "always()" in step["if"] and step["timeout-minutes"] <= 2
    run = step["run"]
    assert "[ ! -f src/alpha_bot/data/forward_archive.py ]" in run and run.index("exit 0") < run.index("python -m")
    assert "timeout 100 " in run and run.rstrip().endswith("|| true") and '--out "$OUT/data/forward"' in run
    assert fa.DEADLINE_S < 100
    for d in ("finra_shvol", "form144", "etf_shares"):
        assert f" data/forward/{d}" in runs[i_commit]
    assert step.get("env") is None                                          # keyless: no secrets in this step
