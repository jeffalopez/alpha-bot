"""`python -m alpha_bot.monitor` (what monitor.yml runs per slot) was 0% covered before the 2026-11 coverage audit.
Offline: `--no-broker`, and `.env` loading is stubbed so no real key enters the test process."""
from __future__ import annotations

import json

import pytest

from alpha_bot.monitor import __main__ as cli


@pytest.fixture(autouse=True)
def _no_dotenv(monkeypatch):
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)


def test_slot_dry_run_writes_nothing(tmp_path, capsys):
    assert cli.main(["--root", str(tmp_path), "--slot", "slot2", "--today", "2026-11-03", "--no-broker",
                     "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "[monitor] 2026-11-03 slot2" in out and "health=" in out
    assert not any(tmp_path.iterdir()), "a dry run wrote files"


def test_slot_run_writes_health_and_flags_a_missed_run(tmp_path, capsys):
    assert cli.main(["--root", str(tmp_path), "--slot", "slot2", "--today", "2026-11-03", "--no-broker",
                     "--weekly", "off"]) == 0
    h = json.loads((tmp_path / "health" / "slot2.json").read_text())
    assert h["day"] == "2026-11-03"
    # slot2 is expected from its `since` date and no run report exists: a missed run. LOG since 2026-12-20 (was
    # HALT_SAFE): visible, never a hold; the RESYNC flag makes the next run catch up
    assert "missed_run" in h["open_alerts"] and h["tier"] != "HALT_SAFE"
    sd = tmp_path / "state" / "slot2"
    assert not (sd / "HALT_SAFE").exists() and (sd / "RESYNC").exists()


def test_lab_slot_and_missing_strategy_are_refused(tmp_path):
    with pytest.raises(SystemExit, match="day-trade lab"):
        cli.main(["--root", str(tmp_path), "--slot", "slot4", "--no-broker", "--dry-run"])
    with pytest.raises(SystemExit, match="--strategy is required"):
        cli.main(["--root", str(tmp_path), "--no-broker", "--dry-run"])


def test_broker_failure_degrades_to_file_checks(tmp_path, capsys, monkeypatch):
    for k in ("ALPACA_PAPER2_API_KEY", "ALPACA_PAPER2_SECRET_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert cli.main(["--root", str(tmp_path), "--slot", "slot2", "--today", "2026-11-03", "--dry-run"]) == 0
    assert "broker unavailable (SlotKeyMissing" in capsys.readouterr().out
