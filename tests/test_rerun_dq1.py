"""scripts/rerun_dq1.py: the wrapper that re-runs a research script's registry rows on `dq1` data (offline)."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import rerun_dq1 as W  # noqa: E402

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.data import bulk as BULK  # noqa: E402
from alpha_bot.data import universe as U  # noqa: E402


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Every global the wrapper patches is restored afterwards; nothing touches the real caches or registry."""
    monkeypatch.setattr(W, "OUT", tmp_path / "out")
    monkeypatch.setattr(V, "DEFAULT_RETURNS_DIR", tmp_path / "returns")
    monkeypatch.setattr(R, "trials_path", lambda: tmp_path / "trials.csv")
    monkeypatch.setattr(R, "git_sha", lambda: "test")
    monkeypatch.setattr(U, "load_universe", U.load_universe)
    monkeypatch.setattr(BULK.BulkBars, "fetch", BULK.BulkBars.fetch)
    monkeypatch.setattr(R, "log_trial", R.log_trial)
    monkeypatch.delenv("ALPHA_BOT_RETURNS_DIR", raising=False)
    (tmp_path / "out").mkdir()
    return tmp_path


def _row(universe: str, kind: str = "stress", sharpe: float = 0.5) -> dict:
    return {"strategy": "s", "params": {"a": 1}, "kind": kind, "period_start": "2016-03-31",
            "period_end": "2022-12-30", "sharpe": sharpe, "slippage_bps": 10.0, "universe": universe, "notes": "orig"}


def _rets() -> pd.DataFrame:
    idx = pd.bdate_range("2016-03-31", periods=50)
    return pd.DataFrame({"ret": np.linspace(-0.01, 0.01, 50), "bench": 0.001}, index=idx)


def test_is_alpaca():
    assert W.is_alpaca("alpaca_top500v2_mdv60_px5_2026-10-30+haircut30")
    assert W.is_alpaca("SPY+BIL+VIX(FRED VIXCLS)")
    assert not W.is_alpaca("longhist_yahoo_extend+CASH(DTB3)")


def test_after_mode_logs_alpaca_rows_as_reruns_and_skips_others(sandbox):
    rows = W.install("t", before=False)
    R.log_trial(_row("alpaca_top500"), returns=_rets())
    R.log_trial(_row("longhist_yahoo_extend+CASH(DTB3)"), returns=_rets())
    reg = pd.read_csv(sandbox / "out" / "t_registry.csv")
    assert len(reg) == 1                                   # the Yahoo row is not logged
    r = reg.iloc[0]
    assert r["kind"] == "rerun" and r["universe"] == "alpaca_top500+dq1"
    assert "original kind=stress" in r["notes"] and r["notes"].endswith("| orig")
    assert (sandbox / "returns" / f"{r['returns_hash']}.parquet").exists()
    assert [x["logged"] for x in rows] == [True, False] and rows[1]["skipped"]
    assert not (sandbox / "trials.csv").exists()           # the main registry is only written by --merge
    assert "ALPHA_BOT_RETURNS_DIR" not in os.environ        # no leaked setting for later code


def test_before_mode_logs_nothing_and_hashes_the_original_spec(sandbox):
    rows = W.install("t", before=True)
    R.log_trial(_row("alpaca_top500"), returns=_rets())
    assert not (sandbox / "out" / "t_registry.csv").exists()
    expected = V.save_returns(_rets(), {**_row("alpaca_top500"), "params": json.dumps({"a": 1}, sort_keys=True)})
    assert rows[0]["returns_hash"] == expected and rows[0]["logged"] is False


def test_load_universe_default_follows_the_mode(sandbox, monkeypatch):
    seen = []
    monkeypatch.setattr(U, "load_universe", lambda *a, fixes="auto", **k: seen.append(fixes))
    W.install("t", before=True)
    U.load_universe(500)
    U.load_universe(500, fixes="dq1")                      # an explicit choice is respected
    assert seen == [None, "dq1"]


def test_apply_etf_fix_multiplies_only_fixed_cells(monkeypatch):
    idx = pd.bdate_range("2020-03-10", periods=4)
    mult = pd.DataFrame(1.0, index=idx, columns=["open", "high", "low", "close"])
    mult.loc[idx[2], "close"] = 0.97
    monkeypatch.setattr(W, "etf_fix", lambda s: (mult, []))
    bars = pd.DataFrame({"open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0, "volume": 1}, index=idx)
    out = W.apply_etf_fix("SPY", bars)
    assert out["close"].tolist() == pytest.approx([10.0, 10.0, 9.7, 10.0])
    assert out["open"].equals(bars["open"]) and bars["close"].iloc[2] == 10.0      # input untouched


def test_merge_appends_once_and_skips_existing_dq1_reruns(sandbox):
    W.install("t", before=False)
    R.log_trial(_row("alpaca_top500"), returns=_rets())
    R.log_trial(_row("alpaca_top500", sharpe=0.6), returns=_rets())
    reg = pd.read_csv(sandbox / "out" / "t_registry.csv", dtype=str, keep_default_na=False)
    R.append_row(R.trials_path(), R.TRIAL_FIELDS, reg.iloc[0].to_dict())   # already in the registry
    assert W.merge("t") == 1
    assert W.merge("t") == 0                               # a second merge is a no-op
    assert len(R.load_trials()) == 2
