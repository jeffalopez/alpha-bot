"""FWD-EVENTS forward event log (research/event_log.py; prereg research/prereg/fwd_events_2026-11.md). Offline:
a recorded EDGAR daily-index sample, a recorded 424B4 excerpt and synthetic bars served by a fake web."""
from __future__ import annotations

import csv
import json
import urllib.parse
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import yaml

from alpha_bot.research import event_log as el

REPO = Path(__file__).resolve().parents[1]
FIX = REPO / "tests" / "fixtures" / "event_log"
IDX = (FIX / "form.20261119_sample.idx").read_bytes()
MEDLINE = (FIX / "medline_424b4_excerpt.html").read_bytes()
MEDLINE_URL = "https://www.sec.gov/Archives/edgar/data/2046386/0001193125-26-468586.txt"
KEYS = {"ALPACA_DATA_API_KEY": "k", "ALPACA_DATA_SECRET_KEY": "s"}


def bdays(start: str, n: int) -> list[str]:
    d, out = date.fromisoformat(start), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


class FakeWeb:
    """EDGAR files by URL; Alpaca /v2/stocks/bars answered from `px` {symbol: {date: (open, close)}}, never past the
    request's `end` (so a run can only see what existed at its time)."""

    def __init__(self, px: dict, files: dict | None = None) -> None:
        self.px, self.files, self.calls = px, files or {}, []

    def __call__(self, url: str, headers: dict | None = None) -> bytes | None:
        self.calls.append(url)
        if url.startswith(el.BARS_URL):
            assert headers and headers.get("APCA-API-KEY-ID") == "k"
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
            end = q["end"][:10]
            bars = {s: [{"t": f"{d}T05:00:00Z", "o": o, "h": max(o, c), "l": min(o, c), "c": c, "v": 1000}
                        for d, (o, c) in sorted(self.px.get(s, {}).items()) if q["start"] <= d <= end]
                    for s in q["symbols"].split(",")}
            return json.dumps({"bars": {s: b for s, b in bars.items() if b}, "next_page_token": None}).encode()
        return self.files.get(url)


def _universe(tmp: Path, asof: str, rows: list[tuple[str, str]]) -> Path:
    d = tmp / "universe"
    d.mkdir(exist_ok=True)
    with (d / f"top100_us_{asof}.csv").open("w") as f:
        f.write(f"# test universe asof {asof}\nrank,ticker,cik,company\n")
        for i, (t, c) in enumerate(rows, 1):
            f.write(f"{i},{t},{c},{t} Inc\n")
    return d


def _now(d: str) -> datetime:
    return datetime.fromisoformat(d).replace(hour=21, minute=40, tzinfo=UTC)


def _csv(p: Path) -> list[dict]:
    with p.open() as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ EDGAR daily index (recorded sample)

def test_form_index_keeps_424b4_and_universe_8ks_only():
    rows = el.parse_form_index(IDX.decode("latin-1"), {"1067983", "104169", "51143"})
    forms = [(r[0], r[2]) for r in rows]
    assert [c for f, c in forms if f == "424B4"] == ["2130357", "2013320", "2046386"]
    assert sorted(c for f, c in forms if f == "8-K") == ["104169", "1067983", "51143"]      # 8-K/A and others out
    assert all(r[3] == "2026-11-19" for r in rows)
    assert el.parse_form_index("<html>not an index</html>", set()) is None


# ------------------------------------------------------------------ 424B4 parsing (recorded excerpt + synthetic)

def test_parse_recorded_medline_prospectus():
    p = el.parse_prospectus(el.html_text(MEDLINE), "Medline Inc.")
    assert p == {"ticker": "MDLN", "exchange": "NASDAQ", "shares_after": "895226510", "lockup_days": 75,
                 "lockup_src": "prospectus", "prospectus_date": "2026-11-17", "reason": ""}


@pytest.mark.parametrize("text,company,reason", [
    ("a follow-on offering under the symbol “ABC” on Nasdaq", "Abc Inc", "not_ipo"),
    ("our initial public offering; we are a blank check company", "X Corp", "spac"),
    ("our initial public offering", "Big Acquisition Corp", "spac"),
    ("our initial public offering of American Depositary Shares", "Y Ltd", "ads"),
    ("our initial public offering of units, each consisting of one share", "Z Inc", "units"),
    ("our initial public offering. No symbol here.", "W Inc", "no_symbol"),
])
def test_ipo_text_filter(text, company, reason):
    assert el.parse_prospectus(text, company)["reason"] == reason


def test_multi_class_sum_default_lockup_and_no_double_count():
    t = ("This is our initial public offering. We have applied to list our Class A common stock on the New York Stock "
         "Exchange under the symbol “NEWC”. Class A common stock to be outstanding after this offering 120,000,000 "
         "shares (or 123,000,000 shares if ...). Class B common stock to be outstanding after this offering "
         "30,000,000 shares. The number of shares of common stock to be outstanding after this offering is based on "
         "150,000,000 shares. Class A common stock outstanding after this offering 999,999,999 shares.")
    p = el.parse_prospectus(t, "NewCo Inc")
    assert (p["ticker"], p["exchange"], p["shares_after"]) == ("NEWC", "NYSE", "150000000")   # first per class, A+B
    assert (p["lockup_days"], p["lockup_src"], p["prospectus_date"]) == (180, "default", "")


def test_lockup_mode_ties_to_largest():
    t = ("initial public offering under the symbol “LK” on Nasdaq. " + "90 days after the date of this prospectus. " * 2
         + "180 days after the date of this prospectus. " * 2 + "30 days after the date of this prospectus.")
    p = el.parse_prospectus(t, "Lk Inc")
    assert (p["lockup_days"], p["lockup_src"]) == (180, "prospectus")


# ------------------------------------------------------------------ dips: detection, point in time, causality

SES = bdays("2026-11-16", 90)                # Mon 2026-11-16 ...


def _px_flat(syms, sessions, price=100.0):
    return {s: {d: (price, price) for d in sessions} for s in syms}


def test_dip_detected_from_that_session_only_and_filled_next_open(tmp_path, monkeypatch):
    udir = _universe(tmp_path, "2026-10-30", [("AAA", "111"), ("BBB", "222")])
    px = _px_flat(["SPY", "AAA", "BBB", "ZZZ"], SES)
    d = "2026-12-02"                         # AAA -9%, BBB -7.9%, ZZZ (not in the universe) -20%
    px["AAA"][d], px["BBB"][d], px["ZZZ"][d] = (100.0, 91.0), (100.0, 92.1), (100.0, 80.0)
    i = SES.index(d)
    px["AAA"][SES[i + 1]] = (90.0, 95.0)    # next session's open = the simulated fill
    out = tmp_path / "events"
    web = FakeWeb(px)
    el.run(out, udir, get=web, now=_now(d), env=KEYS)
    ev = _csv(out / "dip_events.csv")
    assert [(e["ticker"], e["decision_date"], e["overlap"], e["late"]) for e in ev] == [("AAA", d, "0", "0")]
    assert float(ev[0]["ret"]) == pytest.approx(-0.09) and ev[0]["universe_asof"] == "2026-10-30"
    assert not (out / "fills.csv").exists()                     # the next open hasn't happened yet
    # bars requests never ask for anything after the run time
    for u in web.calls:
        if u.startswith(el.BARS_URL):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query))
            assert q["end"] <= _now(d).strftime("%Y-%m-%dT%H:%M:%SZ")
    el.run(out, udir, get=web, now=_now(SES[i + 1]), env=KEYS)
    assert len(_csv(out / "dip_events.csv")) == 1               # no duplicate on the next run
    fills = _csv(out / "fills.csv")
    assert [(f["event_id"], f["side"], f["session"], f["basis"], float(f["price"])) for f in fills] == [
        (f"D-{d}-AAA", "buy", SES[i + 1], "open", 90.0)]


def test_dip_decision_ignores_later_prices(monkeypatch):
    """Same close(D) and prior close -> same event, whatever happens after D (only the `late` flag can differ)."""
    uni = [(date(2026, 10, 30), None)]
    rows = [["AAA", "2026-12-02", "100", "91", "100", "1"]]

    def detect(later_close):
        st = el.BarStore()
        for k, s in enumerate(SES[:20]):
            st.add("SPY", s, 100, 100, 100 if k else None)
        st.add("AAA", "2026-12-02", 100, 91, 100)
        st.add("AAA", "2026-12-03", 91, later_close, 91)
        ev = el.detect_dips(st, rows, uni, [], _now("2026-12-03"))
        return [{k: v for k, v in e.items() if k not in ("late", "detected_utc")} for e in ev]

    monkeypatch.setattr(el, "universe_for", lambda files, d: (date(2026, 10, 30), [{"ticker": "AAA", "cik": "1"}]))
    assert detect(50.0) == detect(200.0) and len(detect(50.0)) == 1


def test_universe_is_point_in_time_and_window_start(tmp_path):
    udir = _universe(tmp_path, "2026-12-15", [("AAA", "111")])      # published after the dip
    files = el.universe_files(udir)
    assert el.universe_for(files, date(2026, 12, 2)) is None
    st = el.BarStore()
    rows = [["AAA", "2026-12-02", "100", "90", "100", "1"], ["AAA", "2026-12-16", "100", "90", "100", "1"],
            ["AAA", "2026-11-30", "100", "90", "100", "1"]]
    ev = el.detect_dips(st, rows, files, [], _now("2026-12-16"))
    assert [e["decision_date"] for e in ev] == ["2026-12-16"]       # 12-02: no universe yet; 11-30: before window


def test_overlapping_dip_is_flagged_not_counted(monkeypatch):
    st = el.BarStore()
    for k, s in enumerate(SES):
        st.add("SPY", s, 100, 100, 100 if k else None)
    files = [(date(2026, 10, 30), None)]
    known = [{"ticker": "AAA", "decision_date": "2026-12-02", "overlap": "0"}]
    monkeypatch.setattr(el, "universe_for", lambda f, d: (date(2026, 10, 30), [{"ticker": "AAA", "cik": "1"}]))
    within = SES[SES.index("2026-12-02") + 30]
    after = SES[SES.index("2026-12-02") + 60]
    ev = el.detect_dips(st, [["AAA", within, "1", "0.9", "1", "1"], ["AAA", after, "1", "0.9", "1", "1"]],
                        files, known, _now(after))
    assert [(e["decision_date"], e["overlap"]) for e in ev] == [(within, "1"), (after, "0")]


# ------------------------------------------------------------------ IPOs from the recorded index

def test_ipo_detected_from_recorded_index_and_sized(tmp_path, monkeypatch):
    monkeypatch.setattr(el, "COUNT_START", date(2026, 11, 1))
    monkeypatch.setattr(el, "IPO_FILED_START", date(2026, 11, 1))
    udir = _universe(tmp_path, "2026-10-30", [("WMT", "104169")])
    ses = bdays("2026-11-02", 20)
    px = _px_flat(["SPY", "WMT"], ses)
    px["MDLN"] = {d: (29.0, 30.0) for d in ses if d >= "2026-11-17"}        # first trade 11-17 (424B4 filed 11-19)
    idx_url = el.SEC_URL.format(y=2026, q=4, ymd="20261119")
    web = FakeWeb(px, {idx_url: IDX, MEDLINE_URL: MEDLINE})
    out = tmp_path / "events"
    el.run(out, udir, get=web, now=_now("2026-11-20"), env=KEYS)
    ipos = {r["ticker"] or r["company"]: r for r in _csv(out / "ipo_events.csv")}
    m = ipos["MDLN"]
    assert (m["qualified"], m["first_trade"], m["exchange"], m["lockup_days"]) == ("1", "2026-11-17", "NASDAQ", "75")
    assert float(m["mcap"]) == pytest.approx(895226510 * 30.0) and m["detected_utc"].startswith("2026-11-20T")
    assert "Anthropic, PBC" not in ipos                     # its document wasn't served: retried next run, not lost
    idx_rows = el.load_index(out)
    assert {r["cik"] for r in idx_rows if r["form"] == "8-K"} == {"104169"}
    assert json.loads((out / "ipo_pending.json").read_text()) == {}


def test_ipo_bars_rules():
    info = {"date_filed": "2026-12-10", "shares_after": "50000000"}
    today = date(2026, 12, 12)
    assert el.ipo_from_bars(info, [], today) is None                                         # wait for bars
    assert el.ipo_from_bars(info, [], date(2026, 12, 25))["reason"] == "no_bars"
    old = [{"date": "2026-06-01", "close": 10.0}]
    assert el.ipo_from_bars(info, old, today)["reason"] == "not_new_listing"
    small = el.ipo_from_bars(info, [{"date": "2026-12-11", "close": 10.0}], today)
    assert (small["qualified"], small["reason"]) == ("0", "below_size")                       # $0.5 bn
    big = el.ipo_from_bars(info, [{"date": "2026-12-11", "close": 25.0}], today)
    assert (big["qualified"], big["reason"], big["first_trade"]) == ("1", "", "2026-12-11")   # $1.25 bn
    assert el.ipo_from_bars({**info, "shares_after": ""}, [{"date": "2026-12-11", "close": 9e9}],
                            today)["reason"] == "shares_unparsed"


def test_quiet_and_lockup_windows():
    ses = bdays("2026-12-01", 260)
    q = el.quiet_leg(ses, "2026-12-01")                       # T25 = 12-26 (Sat) -> S = Mon 12-28
    assert ses[q[0] + 2] == "2026-12-28" and q[1] - q[0] == 5
    ipo = {"first_trade": "2026-12-01", "prospectus_date": "2026-11-30", "lockup_days": "180"}
    assert el.lockup_day0(ipo) == "2027-05-29"
    assert el.lockup_day0({**ipo, "prospectus_date": ""}) == "2027-05-29"                     # first trade - 1 day


# ------------------------------------------------------------------ readout

def _synthetic_store(n_events: int, drift: float):
    ses = bdays("2026-11-02", 560)
    st = el.BarStore()
    for k, s in enumerate(ses):
        st.add("SPY", s, 100, 100, 100 if k else None)
    dips = []
    for j in range(n_events):
        d = ses[25 + j * 9]
        sym = f"S{j}"
        for s in ses:
            st.add(sym, s, 100, 100 * (1 + drift) if s > d else 100, 100)
        dips.append({"event_id": f"D-{d}-{sym}", "decision_date": d, "ticker": sym, "cik": "", "overlap": "0"})
    return st, dips


def test_readout_refuses_returns_before_first_look(tmp_path):
    txt = el.readout(tmp_path, date(2027, 11, 30))
    assert "counts only" in txt and "Verdict" not in txt and "| D |" not in txt


def test_verdict_rules():
    st, dips = _synthetic_store(45, 0.001)                    # +0.1%/day -> CAR60 ~ +6%, net > 0
    st.add("S0", dips[0]["decision_date"], 100, 100, 100)
    res = el.leg_results(st, dips, [], [], el.CUTOFF["final"])
    res1 = el.leg_results(st, dips, [], [], el.CUTOFF["look1"])
    assert len(res["D"]) == 45 and res["D"][0]["net"] == pytest.approx(60 * 0.001 - el.ROUND_TRIP)
    # constant CARs: zero variance -> t is nan -> no PASS; add noise to get a finite t
    for k, r in enumerate(res["D"]):
        r["net"] += (-1) ** k * 0.01
    v = el.verdicts(res, res1)
    assert v["D"].startswith("PASS") and v["Q"].startswith("INCONCLUSIVE") and v["L"].startswith("INCONCLUSIVE")
    few = {k: rows[:10] for k, rows in res.items()}
    assert el.verdicts(few, few)["D"].startswith("INCONCLUSIVE")
    neg = {k: [{**r, "net": -abs(r["net"])} for r in rows] for k, rows in res.items()}
    assert el.verdicts(res, neg)["D"] == "KILLED at look 1"


def test_windows_past_cutoff_are_left_out():
    st, dips = _synthetic_store(45, 0.001)
    res1 = el.leg_results(st, dips, [], [], el.CUTOFF["look1"])
    assert all(el.dip_leg(st.sessions(), d["decision_date"]) for d in dips)
    assert 0 < len(res1["D"]) < 45


# ------------------------------------------------------------------ fail-soft and the monitor step

def test_run_is_fail_soft(tmp_path):
    def boom(url, headers=None):
        raise RuntimeError("network down")
    s = el.run(tmp_path / "ev", tmp_path / "none", get=boom, now=_now("2026-12-02"), env=KEYS)
    assert s["dips"] == 0 and s["ipos"] == 0
    assert el.run(tmp_path / "ev2", tmp_path / "none", get=FakeWeb({}), now=_now("2026-12-02"), env={})["bars"] == 0


def test_monitor_step_is_fail_soft_scoped_and_committed():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())
    steps = wf["jobs"]["combined"]["steps"]
    runs = [s.get("run", "") for s in steps]
    i_ev = next(i for i, r in enumerate(runs) if "alpha_bot.research.event_log run" in r)
    i_commit = next(i for i, r in enumerate(runs) if "push_paper_reports.sh" in r)
    assert i_ev < i_commit
    step, run = steps[i_ev], runs[i_ev]
    assert step.get("continue-on-error") is True and "always()" in step["if"] and step["timeout-minutes"] <= 2
    assert step["env"] == {"ALPACA_DATA_API_KEY": "${{ secrets.ALPACA_PAPER4_API_KEY }}",
                           "ALPACA_DATA_SECRET_KEY": "${{ secrets.ALPACA_PAPER4_SECRET_KEY }}"}
    assert "[ ! -f src/alpha_bot/research/event_log.py ]" in run and run.index("exit 0") < run.index("python -m")
    assert "timeout 55 " in run and run.rstrip().endswith("|| true") and run.count("python -m") == 1
    assert '--out "$OUT/data/forward/events"' in run and "echo $ALPACA" not in run and "set -x" not in run
    assert " data/forward/events" in runs[i_commit]
    assert el.DEADLINE_S < 55


def test_todays_bar_is_dropped_before_the_close_is_final():
    bars = {"AAA": [{"date": "2026-12-01", "open": 1, "close": 1, "volume": 1},
                    {"date": "2026-12-02", "open": 1, "close": 2, "volume": 1}]}
    midday = datetime(2026, 12, 2, 17, 0, tzinfo=UTC)                       # 12:00 ET
    assert [b["date"] for b in el.settled(bars, midday)["AAA"]] == ["2026-12-01"]
    assert len(el.settled(bars, _now("2026-12-02"))["AAA"]) == 2           # 16:40 ET
