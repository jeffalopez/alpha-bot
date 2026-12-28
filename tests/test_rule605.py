"""Alpaca's monthly SEC Rule 605 summaries (data/rule605.py): index parsing, monthly idempotent archive of the
summary CSV only, fail-soft on every network / format problem, the weekly index interval, and the reader the
GO_LIVE shadow test can use (bp per side). Fake responses only: no network."""
from __future__ import annotations

import gzip
import io
import zipfile
from datetime import UTC, datetime, timedelta

import pytest

from alpha_bot.data import rule605 as r

NOW = datetime(2026, 12, 27, 23, 0, tzinfo=UTC)
BASE = "https://files.alpaca.markets/disclosures/library/SEC+Rule+605/"
HEAD = ("DsgntParticipant,RprtEntityCd,RptDate,Sp500,OrderSize,OrderType,AvgOrderQty,AvgOrderSize,ExctdOrderMidPtAvg,"
        "PctExctdAtQuotOrBetter,PctExctdPI,WghtdAvgPctPI,AvgEffctvSprdPct,AvgPctQuotSprd,AvgEFQPct,"
        "AvgRealSprdPct15sec,AvgRealSprdPct1min,WghtdAvgExctnTime")


def _csv(rep: str, ym: str, eff: float) -> str:
    rows = [f"T,{rep},{ym},Y,{size},M,1,1,1,1,1,0,{eff},0,0,0,0,1" for size in ("0", "1000", "5000", "10000", "20000")]
    rows[0] = rows[0].replace(f",{eff},", ",0.01,")                       # the <$1k bucket: outside the slice
    rows += [f"T,{rep},{ym},N,1000,M,1,1,1,1,1,0,0.002,0,0,0,0,1",
             f"T,{rep},{ym},Y,1000,ML,1,1,1,1,1,0,0.0001,0,0,0,0,1"]
    return HEAD + "\n" + "\n".join(rows) + "\n"


def _zip(rep: str, ymc: str, eff: float = 0.00028) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(f"{rep}{ymc}.csv", _csv(rep, ymc, eff))
        z.writestr(f"{rep}{ymc}.pdf", b"%PDF")
        z.writestr(f"{rep}{ymc}.zip", b"big detail file")
    return buf.getvalue()


PAGE = ("<a href=\"" + BASE + "APCA202610.zip\">Oct</a> <a href=\"" + BASE + "APCA202609.zip\">Sep</a>"
        " <a href=\"" + BASE + "ALPO202610.zip\">x</a> <a href=\"" + BASE + "APCA202610.zip\">dup</a>"
        " <a href=\"https://files.alpaca.markets/disclosures/library/FormCRS.pdf\">crs</a>").encode()


class Get:
    def __init__(self, files: dict[str, bytes | None]):
        self.files, self.calls = files, []

    def __call__(self, url, headers=None):
        self.calls.append(url)
        return self.files.get(url)


def _files(**over):
    f = {r.INDEX_URL: PAGE, BASE + "APCA202610.zip": _zip("APCA", "202610"),
         BASE + "APCA202609.zip": _zip("APCA", "202609", 0.0002), BASE + "ALPO202610.zip": _zip("ALPO", "202610")}
    f.update(over)
    return f


def test_index_links_are_parsed_newest_first_and_deduplicated():
    links = r.zip_links(PAGE.decode())
    assert [(a, b) for a, b, _ in links] == [("APCA", "2026-10"), ("ALPO", "2026-10"), ("APCA", "2026-09")]
    assert links[0][2] == BASE + "APCA202610.zip"


def test_archive_keeps_the_summary_csv_monthly_and_is_idempotent(tmp_path):
    g = Get(_files())
    written = r.archive(tmp_path, g, NOW)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in written) == [
        "ALPO/2026-10.csv.gz", "APCA/2026-09.csv.gz", "APCA/2026-10.csv.gz"]
    with gzip.open(tmp_path / "APCA/2026-10.csv.gz", "rt") as fh:
        head = fh.readline()
        body = fh.read()
    assert head.startswith("# source=rule605_APCA source_date=2026-10 ") and f"url={BASE}APCA202610.zip" in head
    assert body.startswith("DsgntParticipant,") and "big detail" not in body
    assert r.checked_recently(tmp_path, NOW)
    # the same week: no request at all; a week later: the index only (nothing new to download)
    g2 = Get(_files())
    assert r.archive(tmp_path, g2, NOW + timedelta(days=3)) == [] and g2.calls == []
    assert r.archive(tmp_path, g2, NOW + timedelta(days=8)) == [] and g2.calls == [r.INDEX_URL]
    # a new month appears: only it is downloaded; existing files are never rewritten
    before = (tmp_path / "APCA/2026-10.csv.gz").read_bytes()
    page = PAGE + f'<a href="{BASE}APCA202611.zip">Nov</a>'.encode()
    g3 = Get(_files(**{r.INDEX_URL: page, BASE + "APCA202611.zip": _zip("APCA", "202611")}))
    assert [p.name for p in r.archive(tmp_path, g3, NOW, force=True)] == ["2026-11.csv.gz"]
    assert g3.calls == [r.INDEX_URL, BASE + "APCA202611.zip"]
    assert (tmp_path / "APCA/2026-10.csv.gz").read_bytes() == before


@pytest.mark.parametrize("problem", ["index_down", "no_links", "zip_down", "bad_zip", "no_summary"])
def test_every_problem_is_soft_and_retried_next_run(tmp_path, problem):
    over = {"index_down": {r.INDEX_URL: None}, "no_links": {r.INDEX_URL: b"<html>redesigned</html>"},
            "zip_down": {BASE + "APCA202609.zip": None}, "bad_zip": {BASE + "APCA202609.zip": b"not a zip"},
            "no_summary": {BASE + "APCA202609.zip": _zip("APCA", "202608")}}[problem]
    written = r.archive(tmp_path, Get(_files(**over)), NOW)
    assert not (tmp_path / "APCA/2026-09.csv.gz").exists()
    assert not r.checked_recently(tmp_path, NOW)              # incomplete: the next run tries again
    if problem in ("index_down", "no_links"):
        assert written == []
    else:
        assert (tmp_path / "APCA/2026-10.csv.gz").exists()    # one month's problem never blocks another


def test_downloads_per_run_are_capped(tmp_path):
    g = Get(_files())
    assert len(r.archive(tmp_path, g, NOW, max_new=1)) == 1 and not r.checked_recently(tmp_path, NOW)
    assert len(r.archive(tmp_path, g, NOW, max_new=5)) == 2 and r.checked_recently(tmp_path, NOW)


def test_reader_gives_bp_per_side_for_the_shadow_test(tmp_path):
    r.archive(tmp_path, Get(_files()), NOW)
    assert r.monthly_cost_bps(tmp_path) == {"2026-09": pytest.approx(1.0), "2026-10": pytest.approx(1.4)}
    rows = r.read_summaries(tmp_path)["2026-10"]
    assert r.effective_half_spread_bps(rows, sp500="N", sizes=("1000",)) == pytest.approx(10.0)
    assert r.effective_half_spread_bps(rows, order_type="ML") == pytest.approx(0.5)
    assert r.effective_half_spread_bps([], sp500="Y") is None
    assert r.monthly_cost_bps(tmp_path / "nothing") == {}


def test_cli_never_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "archive", lambda *a, **k: 1 / 0)
    assert r.main(["archive", "--out", str(tmp_path)]) == 0
