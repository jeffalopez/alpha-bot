"""Pre-trade resilience for the ~100-order OPG rebalance (slot6 smallmid_composite, slot2 77 orders).

The real `AlpacaBroker` (pacing, jittered 429 backoff, idempotent submit) runs end to end against `FakeBroker`'s
request-level API model (`ApiModel`: seeded latency in virtual time, HTTP 429 above N calls per rolling minute)
through `FakeTradingClient`, under the real `LiveEngine`. Checks: (1) the run never exceeds the per-account
limit, GETs included; (2) 429s back off and retry without duplicating any order, ambiguous POST failures resolve
by client id; (3) the engine re-reads the clock between batches and stops sending new OPG orders at the cutoff,
reporting a partial submission; (4) 100 orders take well under the morning window; (5) the 13:50 UTC retry run,
a racing Mac fallback, and a second runner sharing the state never double-submit.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from alpha_bot.config import load_settings
from alpha_bot.execution.alpaca_broker import AlpacaBroker, RequestPacer, _rate_limit_wait
from alpha_bot.execution.base import AssetInfo, BrokerError
from alpha_bot.execution.fake import ApiModel, FakeBroker, FakeData, FakeTradingClient, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.state import load_state, state_path
from alpha_bot.strategies.signal import SignalStrategy, register_signal

NY = ZoneInfo("America/New_York")
SYMS = [f"S{i:03d}" for i in range(100)]
FILL = date(2026, 11, 2)                    # Monday; EST (UTC-5): 12:50 UTC = 07:50 ET, 13:10 = 08:10, 13:50 = 08:50
SESSIONS = weekday_sessions(date(2025, 6, 2), date(2026, 10, 30))


@register_signal
class _TestEqualWeightBook(SignalStrategy):
    """Test-only: ~1% in every non-SPY symbol (a 100-name book like SM-1's)."""
    name = "test_equal_weight_book"
    rebalance = "daily"
    default_params = {"w": 0.0095}

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        for s in data.symbols:
            if s != "SPY":
                w[s] = self.params["w"]
        return w


@pytest.fixture(scope="module")
def bars():
    idx = pd.DatetimeIndex(SESSIONS)
    out = {}
    for i, s in enumerate(["SPY", *SYMS]):
        rng = np.random.default_rng(i)
        r = 1 + 0.0003 + 0.01 * rng.standard_normal(len(idx))
        c = pd.Series((500.0 if s == "SPY" else 20.0 + i) * np.cumprod(r), index=idx)
        o = c.shift(1).fillna(c.iloc[0])
        out[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                               "volume": 5e6})
    return out


DEFAULT_API = ApiModel()                     # 200/min, 150-400 ms per call


def _world(bars, at: time, api: ApiModel | None = DEFAULT_API, pace: int | None = 170, seed: int = 1):
    closes = {s: float(df["close"].iloc[-1]) for s, df in bars.items()}
    assets = {s: AssetInfo(s, True, False, f"{s} Inc") for s in bars}       # opg_whole: one whole-share leg each
    fb = FakeBroker(cash=1_000_000.0, prices=closes, now=datetime.combine(FILL, at, NY), assets=assets, api=api)
    fb.set_close(closes)
    import random
    ab = AlpacaBroker(load_settings({}), client=FakeTradingClient(fb), sleep=fb.sleep, clock=fb.monotonic,
                      pace_per_min=pace, rng=random.Random(seed))
    return fb, ab


def _cfg(tmp, state="state", **kw):
    return LiveConfig(strategy="test_equal_weight_book", execute=True, symbols=list(SYMS), lookback_sessions=60,
                      state_dir=tmp / state, report_dir=tmp / "reports", retry_wait_s=0.0,
                      order_policy=OrderPolicy("collar", 0.02), slot="slotX", **kw)


def _run(cfg, ab, bars):
    return LiveEngine(cfg, ab, FakeData(bars), log=None).run()


def _assert_no_duplicates(fb: FakeBroker) -> None:
    cids = [o["client_order_id"] for o in fb.orders.values()]
    assert len(cids) == len(set(cids))
    assert len({(o.symbol, o.side) for o in fb.submitted}) == len(fb.submitted)


# ---------------------------------------------------------------------- units
def test_pacer_never_exceeds_window_and_works_with_virtual_time():
    t = [0.0]
    slept = []

    def sleep(s):
        slept.append(s)
        t[0] += s
    p = RequestPacer(5, 60.0, clock=lambda: t[0], sleep=sleep)
    stamps = []
    for _ in range(12):
        p.acquire()
        stamps.append(t[0])
        t[0] += 0.1
    assert all(sum(1 for x in stamps if s <= x < s + 60) <= 5 for s in stamps)
    assert len(slept) == 2 and p.calls == 12
    q = RequestPacer(3, 60.0, clock=lambda: 0.0, sleep=lambda s: None)      # no-op sleep: never spins
    for _ in range(10):
        q.acquire()
    assert q.calls == 10 and q.waited_s > 0


def test_rate_limit_wait_reads_headers():
    class R:
        def __init__(self, h):
            self.headers = h

    class E(Exception):
        def __init__(self, h):
            self.response = R(h)
    assert _rate_limit_wait(E({"Retry-After": "7"})) == 7.0
    assert _rate_limit_wait(E({"X-RateLimit-Reset": "105"}), now=lambda: 100.0) == 5.0
    assert _rate_limit_wait(E({"Retry-After": "999"})) == 60.0
    assert _rate_limit_wait(E({})) is None and _rate_limit_wait(ValueError("x")) is None


def test_fake_api_model_is_off_by_default_and_answers_429_over_the_limit():
    fb = FakeBroker()
    for _ in range(300):
        fb.get_clock()
    assert fb.api_log == [] and fb.elapsed_s == 0.0
    fb = FakeBroker(api=ApiModel(limit_per_min=3, latency_s=(0.1, 0.1)))
    for _ in range(3):
        fb.get_account()
    with pytest.raises(BrokerError) as e:
        fb.get_account()
    assert e.value.status_code == 429 and fb.elapsed_s == pytest.approx(0.4)
    fb.sleep(60)
    fb.get_account()


def test_alpaca_broker_429_backs_off_with_jitter_and_retries_idempotently():
    """The fake limit is far below what the pacer allows: every 429 is retried (jittered, no fixed 3 s), the
    POST that was 429ed was never executed, so no order exists twice."""
    import random

    from alpha_bot.core.types import OrderRequest, Side
    fb = FakeBroker(cash=1e6, prices={"AAA": 10.0}, api=ApiModel(limit_per_min=4, latency_s=(0.2, 0.2)))
    sleeps = []
    ab = AlpacaBroker(load_settings({}), client=FakeTradingClient(fb), clock=fb.monotonic, pace_per_min=None,
                      sleep=lambda s: (sleeps.append(s), fb.sleep(s)), rng=random.Random(3), backoff_s=8.0, retries=4)
    ids = [ab.submit_order(OrderRequest("AAA", 1, Side.BUY, "opg", f"cid{i}", "limit", 10.1)) for i in range(8)]
    assert len(set(ids)) == 8 and len(fb.orders) == 8
    assert any(c == 429 for _, _, c in fb.api_log)
    assert len(set(round(s, 6) for s in sleeps)) == len(sleeps)              # jittered, not a fixed wait
    assert fb.max_calls_per_window() <= 4


def test_ambiguous_post_failure_resolves_by_client_id():
    from alpha_bot.core.types import OrderRequest, Side
    fb = FakeBroker(cash=1e6, prices={"AAA": 10.0}, api=ApiModel())
    fb.lose_response["submit_order"] = [BrokerError("read timeout", 504), BrokerError("bad gateway", 502)]
    ab = AlpacaBroker(load_settings({}), client=FakeTradingClient(fb), sleep=fb.sleep, clock=fb.monotonic)
    oid = ab.submit_order(OrderRequest("AAA", 1, Side.BUY, "opg", "cidA", "limit", 10.1))
    assert oid == next(iter(fb.orders)) and len(fb.orders) == 1


def test_alpaca_broker_disables_alpaca_py_internal_retry(monkeypatch):
    import alpaca.trading.client as tc
    s = load_settings({"ALPACA_API_KEY": "k", "ALPACA_SECRET_KEY": "s"})
    ab = AlpacaBroker(s)
    assert isinstance(ab.client, tc.TradingClient) and ab.client._retry == 0 and ab.pacer is not None


# ---------------------------------------------------------------------- end to end
def test_100_orders_paced_under_the_limit_and_timed(bars, tmp_path):
    """(1) + (4): job starts as late as 13:10 UTC (08:10 ET); 150-400 ms per call. Never above 170 calls in any
    rolling minute (GETs included), zero 429s, every order once, done minutes before 09:25 ET."""
    fb, ab = _world(bars, time(8, 10))
    rep = _run(_cfg(tmp_path), ab, bars)
    assert rep["status"] == "ok", rep.get("error")
    assert len(fb.orders) == 100 and all(r["status"] == "submitted" for r in rep["orders"])
    _assert_no_duplicates(fb)
    assert all(c == 200 for _, _, c in fb.api_log)
    assert fb.max_calls_per_window() <= 170
    # verification is one list call, not one lookup per order
    assert sum(1 for _, n, _ in fb.api_log if n == "get_order_by_client_id") == 0
    assert fb.now.astimezone(NY).time() < time(8, 13)                       # < 3 min of broker time
    assert "partial_submission" not in rep


def test_429_storm_without_pacing_still_submits_each_order_exactly_once(bars, tmp_path):
    """(2): a much lower server limit than expected (another process on the account, or a tighter limit):
    the engine's run completes, nothing doubles."""
    fb, ab = _world(bars, time(8, 10), api=ApiModel(limit_per_min=60, latency_s=(0.15, 0.4)), pace=None)
    rep = _run(_cfg(tmp_path), ab, bars)
    assert any(c == 429 for _, _, c in fb.api_log)
    assert rep["status"] == "ok", rep.get("error")
    assert len(fb.orders) == 100
    _assert_no_duplicates(fb)


def test_cutoff_mid_submission_stops_new_orders_and_reports_partial(bars, tmp_path):
    """(3): the run reaches the submission loop at ~09:24:50 ET. It re-reads the clock between batches, sends
    nothing at/after 09:25, reports the partial submission and leaves the rest in `pending` for the repair."""
    fb, ab = _world(bars, time(9, 24, 30))
    cfg = _cfg(tmp_path)
    rep = _run(cfg, ab, bars)
    part = rep["partial_submission"]
    assert rep["status"] == "error" and "OPG cutoff" in rep["error"]
    assert 0 < part["submitted"] < 100 and part["submitted"] + part["not_submitted"] == 100
    assert part["submitted"] == len(fb.orders)
    # the clock is read right before each POST near the cutoff: the last order lands within one call's latency of
    # 09:25 (and 3 minutes before Alpaca's 09:28 OPG rejection); the next is not sent
    cutoff = datetime.combine(FILL, time(9, 25), NY)
    last = max(o["submitted_at"] for o in fb.orders.values())
    assert last < cutoff + timedelta(seconds=1)
    assert fb.now >= cutoff
    left = [r for r in rep["orders"] if r["status"].startswith("not submitted (OPG cutoff")]
    assert len(left) == part["not_submitted"]
    st = load_state(state_path(cfg.state_dir, cfg.strategy), cfg.strategy, cfg.params)
    assert len(st["pending"]["orders"]) == 100 and st.get("last_completed") != str(FILL)
    assert any("OPG cutoff" in a for a in rep["alerts"])
    # a later run that morning (e.g. 09:26 retry or fallback) is outside the window: a no-op, nothing new sent
    n = len(fb.orders)
    rep2 = _run(cfg, ab, bars)
    assert rep2["status"] == "noop" and len(fb.orders) == n


def test_cutoff_leftovers_go_to_the_next_sessions_morning_run(bars, tmp_path):
    """Review 2026-11-02 (4), what really happens to the legs a mid-submission cutoff left unsent (and what the
    error, the report rows and the alert say): the cutoff is `window_end` (09:25 ET), so no same-morning run is in
    the window any more (the 13:50 UTC retry = 08:50 EST runs BEFORE it; in summer 09:50 EDT, after it: a no-op);
    the post-open pass is blocked because the morning didn't complete; the NEXT session's morning run re-plans
    from the positions and buys them."""
    fb, ab = _world(bars, time(9, 24, 30))
    cfg = _cfg(tmp_path)
    rep = _run(cfg, ab, bars)
    part = rep["partial_submission"]
    assert part["left_for"] == "the next session's morning run"
    assert rep["error"].endswith(f"{part['not_submitted']} left for the next session's morning run (the OPG window "
                                 f"is closed and the post-open pass needs a completed morning)")
    left = [r for r in rep["orders"] if r["status"].startswith("not submitted (OPG cutoff")]
    assert left and all(r["status"] == "not submitted (OPG cutoff passed; left for the next session's morning run)"
                        for r in left)
    assert any(a.endswith("left for the next session's morning run (the OPG window is closed and the post-open "
                          "pass needs a completed morning)") for a in rep["alerts"])
    unsent = {r["symbol"] for r in left}
    closes = {s: float(df["close"].iloc[-1]) for s, df in bars.items()}
    fb.fill_at_open(closes)                                               # 09:30: what was sent fills
    fb.now = datetime.combine(FILL, time(9, 45), NY)                      # the 14:45 UTC post-open cron
    po_rep = _run(_cfg(tmp_path, phase="postopen"), ab, bars)
    assert po_rep["status"] == "noop" and "has not completed" in po_rep["reason"]
    n = len(fb.orders)
    fb.now = datetime.combine(FILL, time(8, 50), NY) + timedelta(days=1)  # Nov 3, 13:50 UTC
    fb.set_close(closes)
    nxt = {s: pd.concat([df, df.iloc[[-1]].set_axis([pd.Timestamp(FILL)])]) for s, df in bars.items()}
    rep2 = _run(cfg, ab, nxt)
    assert rep2["status"] == "ok" and rep2["fill_date"] == "2026-11-03", (rep2.get("error"), rep2["checks"])
    bought = {o["symbol"] for o in list(fb.orders.values())[n:] if o["side"] == "buy"}
    assert unsent <= bought
    cids = [o["client_order_id"] for o in fb.orders.values()]
    assert len(cids) == len(set(cids))


def test_retry_run_and_fallback_never_double_submit(bars, tmp_path):
    """(5): the 12:50 run stops after an error mid-loop; the 13:50 retry (same state) sends only the rest; a
    Mac fallback on a stale state submits nothing new; a run after completion is a no-op."""
    fb, ab = _world(bars, time(8, 10))
    cfg = _cfg(tmp_path)
    real = fb.submit_order
    calls = {"n": 0}

    def flaky(order):
        calls["n"] += 1
        if calls["n"] == 41:
            raise BrokerError("insufficient permissions", 403)        # a non-retryable error stops the loop
        return real(order)
    fb.submit_order = flaky
    rep = _run(cfg, ab, bars)
    assert rep["status"] == "error" and len(fb.orders) == 40
    fb.submit_order = real
    # Mac fallback on a stale checkout (no state): sees foreign orders, defers every new leg
    fb.advance(datetime.combine(FILL, time(9, 12), NY))
    rep_fb = _run(_cfg(tmp_path, state="stale"), ab, bars)
    assert len(fb.orders) == 40 and rep_fb.get("deferred")
    # the 13:50 UTC retry (08:50 ET; here later, after the fallback) on the pushed state: only the missing 60
    rep2 = _run(cfg, ab, bars)
    assert rep2["status"] == "ok", rep2.get("error")
    assert len(fb.orders) == 100
    _assert_no_duplicates(fb)
    assert sum(r["status"].startswith("already submitted") for r in rep2["orders"]) == 40
    rep3 = _run(cfg, ab, bars)
    assert rep3["status"] == "noop" and len(fb.orders) == 100


def test_two_runners_racing_on_the_same_state_never_double_submit(bars, tmp_path):
    """Two processes with the same state submit concurrently (state copied before either sent anything): the
    second one's POSTs hit duplicate client ids at the broker and resolve to the first one's orders."""
    import shutil

    fb, ab = _world(bars, time(8, 10))
    cfg = _cfg(tmp_path)
    eng = LiveEngine(cfg, ab, FakeData(bars), log=None)
    orig = ab.submit_order
    copied = {}

    def snap(order):
        if not copied:
            shutil.copytree(cfg.state_dir, tmp_path / "twin")            # state on disk = intent, nothing sent
            copied["ok"] = True
        return orig(order)
    ab.submit_order = snap
    assert eng.run()["status"] == "ok"
    ab.submit_order = orig
    twin = _cfg(tmp_path, state="twin")
    for o in fb.orders.values():                                         # make the twin's existing-check miss
        o["submitted_at"] = o["submitted_at"].replace(year=2020)
    rep = _run(twin, ab, bars)
    assert len(fb.orders) == 100
    _assert_no_duplicates(fb)
    assert rep["status"] == "ok", rep.get("error")
