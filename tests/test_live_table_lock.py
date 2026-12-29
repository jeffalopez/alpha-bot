"""Lock L5 (execution/live_locks.py): the go-live decision table governs which book and amount may trade real money,
with ONE named exception, the owner-approved play-money account. Offline; scratch repositories only."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from alpha_bot.execution.live_locks import PLAY_RE, check_locks, parse_live_file
from alpha_bot.ops import golive_plan as GP

REPO = Path(__file__).resolve().parents[1]
ENV = {"LIVE_ENABLED": "yes", "TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "yes", "LIVE_CAPITAL_CAP": "1000",
       "ALPACA_LIVE_API_KEY": "test-key", "ALPACA_LIVE_SECRET_KEY": "test-secret", "GITHUB_ACTIONS": "true",
       "GITHUB_WORKFLOW": "live-trade", "GITHUB_REF": "refs/heads/main"}
JAN = date(2027, 1, 5)                  # the brother's account start: before the table's earliest verdict
JUNE = date(2027, 6, 1)                 # after it
APPROVED = "2027-01-04"


def approval(amount="1,000", account="taxable", strategy="core_portfolio", d=APPROVED) -> str:
    return (f"- {d}: **LIVE TRADING APPROVED (Jeff)**: amount ${amount}; account {account}; strategy {strategy}; "
            "cash-only: yes; co-owner consent: not applicable; go.")


def play(book="core", amount="1,000", d=APPROVED, consent="account holder consent: yes; ") -> str:
    return f"- {d}: **PLAY MONEY ACCOUNT APPROVED (Jeff)**: book {book}; max amount ${amount}; {consent}go."


def arm(root: Path, *, strategy="core_portfolio", cap=1000, play_money=None, lines=(), evidence=None) -> Path:
    (root / "config").mkdir(parents=True, exist_ok=True)
    doc = {"live_enabled": True, "approved_by": "Jeff", "approval_date": APPROVED, "capital_cap": cap,
           "active_cap": cap, "account_type": "taxable", "account_number": "LIVEX", "strategy": strategy,
           "paper_slot": "slot8", "book": "unlevered"}
    if play_money is not None:
        doc["play_money"] = play_money
    (root / "config" / "live.json").write_text(json.dumps(doc))
    body = "\n".join([approval(amount=f"{cap:,}", strategy=strategy), *lines])
    (root / "ISSUES.md").write_text(f"# Issues\n\n## 📌 Decisions made\n\n{body}\n\n## 📋 Backlog\n")
    if evidence is not None:
        (root / "reports" / "golive").mkdir(parents=True, exist_ok=True)
        (root / GP.EVIDENCE_PATH).write_text(json.dumps(evidence))
    return root


def l5(rep):
    return next(c for c in rep.checks if c.name == "L5 go-live table")


PM = {"book": "core", "max_amount": 1000, "approval_date": APPROVED}


def test_without_the_exception_the_table_refuses_everything_before_the_earliest_verdict(tmp_path):
    rep = check_locks(ENV, arm(tmp_path), JAN, 1000.0)
    assert not rep.ok and not l5(rep).ok and "NOT_YET" in l5(rep).detail
    assert [c.name for c in rep.failed] == ["L5 go-live table"]          # every other lock passed


def test_play_money_exception_with_its_approval_line_passes(tmp_path):
    rep = check_locks(ENV, arm(tmp_path, play_money=PM, lines=[play()]), JAN, 1000.0)
    assert rep.ok, [c.as_dict() for c in rep.failed]
    assert "play-money exception" in l5(rep).detail and "T0 NOT_YET" in l5(rep).detail
    assert rep.authorization.file.play_money.book == "core"


@pytest.mark.parametrize("lines, why", [
    ((), "no PLAY MONEY approval line"),
    ((play(consent=""),), "account holder consent: yes"),               # final audit: the holder's consent
    ((play(consent="account holder consent: no; "),), "no PLAY MONEY approval line"),
    ((play(amount="750"),), "do not say"),
    ((play(book="b1"),), "do not say"),
    ((play(), play(book="spy")), "do not say"),                          # conflicting lines the same day
    ((play(), f"- {APPROVED}: **LIVE TRADING REVOKED (Jeff)**"), "revoked"),
])
def test_play_money_needs_exactly_its_own_line(tmp_path, lines, why):
    rep = check_locks(ENV, arm(tmp_path, play_money=PM, lines=lines), JAN, 1000.0)
    assert not rep.ok and why in l5(rep).detail


def test_a_play_line_outside_decisions_does_not_count(tmp_path):
    arm(tmp_path, play_money=PM)
    (tmp_path / "README.md").write_text(play() + "\n")
    assert not check_locks(ENV, tmp_path, JAN, 1000.0).ok


@pytest.mark.parametrize("pm, strategy, cap, why", [
    ({**PM, "max_amount": 750}, "core_portfolio", 1000, "capital_cap"),
    ({**PM, "max_amount": 6000}, "core_portfolio", 1000, "table governs"),
    ({**PM, "book": "growth"}, "core_portfolio", 1000, "play_money.book"),
    ({**PM, "book": "b1"}, "core_portfolio", 1000, "trades 'spy_voltarget'"),
    ({**PM, "approval_date": "2027-02-01"}, "core_portfolio", 1000, "future"),
    ({**PM, "approval_date": "soon"}, "core_portfolio", 1000, "YYYY-MM-DD"),
    ("core", "core_portfolio", 1000, "object"),
])
def test_play_money_block_is_validated(pm, strategy, cap, why):
    doc = {"live_enabled": True, "approved_by": "Jeff", "approval_date": APPROVED, "capital_cap": cap,
           "account_type": "taxable", "account_number": "X", "strategy": strategy, "paper_slot": "slot8",
           "book": "unlevered", "play_money": pm}
    with pytest.raises(ValueError, match=why):
        parse_live_file(doc, JAN)


def _won(c):
    return {"verdict": "PASS", "excess": 0.10, "max_dd": -0.05, "control_max_dd": -0.08, "te": 0.05, "sessions": 126}


def test_after_the_verdict_the_table_allows_exactly_its_book_and_amount(tmp_path):
    ev = {"evidence": {"b1": {"verdict": "FAIL"}, "core": _won("core")}, "g5_at_start": {"core": True}}
    assert check_locks(ENV, arm(tmp_path / "a", evidence=ev), JUNE, 1000.0).ok              # T3: core $1,000
    env2 = {**ENV, "LIVE_CAPITAL_CAP": "2000"}
    rep = check_locks(env2, arm(tmp_path / "b", cap=2000, evidence=ev), JUNE, 2000.0)
    assert not rep.ok and "first amount is $1,000" in l5(rep).detail
    rep = check_locks(ENV, arm(tmp_path / "c", strategy="buy_and_hold", evidence=ev), JUNE, 1000.0)
    assert not rep.ok and "book is 'core'" in l5(rep).detail
    # T4g: core fails the small-account check at $1,000 -> plain SPY only
    ev4 = {**ev, "g5_at_start": {"core": False}}
    assert not check_locks(ENV, arm(tmp_path / "d", evidence=ev4), JUNE, 1000.0).ok
    assert check_locks(ENV, arm(tmp_path / "e", strategy="buy_and_hold", evidence=ev4), JUNE, 1000.0).ok


def test_no_evidence_after_the_date_means_wait_spy_only_and_bad_evidence_refuses(tmp_path):
    assert not check_locks(ENV, arm(tmp_path / "a"), JUNE, 1000.0).ok                       # WAIT: no book
    assert check_locks(ENV, arm(tmp_path / "b", strategy="buy_and_hold"), JUNE, 1000.0).ok   # plain SPY allowed
    rep = check_locks(ENV, arm(tmp_path / "c", strategy="buy_and_hold", evidence={"evidence": {"core": 5}}),
                      JUNE, 1000.0)
    assert not rep.ok and "unreadable" in l5(rep).detail
    rep = check_locks(ENV, arm(tmp_path / "d", strategy="test_vehicle_mix"), JUNE, 1000.0)
    assert not rep.ok and "no book of the go-live table" in l5(rep).detail


def test_evidence_record_roundtrip():
    ev = {"core": GP.Evidence("core", GP.PASS, 0.01, -0.1, -0.2, te=0.04, sessions=126)}
    rec = GP.evidence_record(ev, {"core": True, "b1": None}, "2027-05-06")
    back, g5 = GP.evidence_from_record(json.loads(json.dumps(rec)))
    assert back == ev and g5 == {"core": True, "b1": None}
    assert GP.book_of("core_portfolio") == "core" and GP.book_of("buy_and_hold") == "spy"
    assert GP.book_of("nope") is None


def test_repository_holds_no_play_money_line():
    assert not any(PLAY_RE.match(x) for p in REPO.glob("**/*.md") if ".claude" not in p.parts
                   for x in p.read_text(errors="ignore").splitlines())
