"""Deployment registry: `research/deployments.csv`, one row per sleeve deployment (paper or live).

A row freezes what is running: the sleeve, its strategy and exact params, the git sha of the
code, its risk budget in the allocator, the pre-registration it came from, how many times the
holdout has been looked at, and the kill/demotion rules that were committed *before* it went
live (research/topics/practitioner-lessons.md → professional quant funds: demote only at a quarterly review on
99th-percentile Monte Carlo drawdown or time-underwater breaches, or on implementation drift;
never on short-run underperformance). Thresholds come from `backtest/stress.kill_thresholds`.

The CSV is committed and append-only; a status change is a new row with the same
`deployment_id` (latest row wins). It starts with only a header. Draft B1 row (not active,
for reference; ARCHITECTURE.md and research/topics/results-audit-holdouts.md → stress rehearsals have the numbers):

    # B1-paper-1,spy_voltarget,spy_voltarget,<sha at go-paper>,
    #   {"band":0.1,"cash_symbol":"BIL","sigma_target":0.16,"vol_window":20},1.0,round1_b1,0,
    #   {"review":"quarterly","basis":"reports/stress/spy_voltarget.md (1980-2022, 21d blocks, seed 0)",
    #    "max_dd_63d_p99":-0.19,"max_dd_252d_p99":-0.295,"max_dd_756d_p99":-0.40,
    #    "underwater_756d_p99":749,"underwater_1260d_p99":1211,
    #    "implementation":"paper vs simulator tracking error; HALT-SAFE on reconciliation mismatch"},
    #   draft,paper,,,
    # Underwater bands saturate at horizons ≤ 252 sessions (p99 = the whole window), so they are
    # only used from 3 years on.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.backtest.research import append_row, git_sha, research_dir

DEPLOYMENT_FIELDS = [
    "deployment_id", "sleeve", "strategy", "git_sha", "frozen_params", "risk_budget", "prereg_id",
    "holdout_looks", "kill_rules", "status", "stage", "start_date", "timestamp", "notes",
]
STATUSES = ("draft", "paper", "live", "demoted", "retired")
STAGES = ("paper", "live")
ACTIVE = ("paper", "live")


def deployments_path() -> Path:
    return research_dir() / "deployments.csv"


@dataclass
class Deployment:
    deployment_id: str
    sleeve: str
    strategy: str
    frozen_params: dict[str, Any]
    risk_budget: float
    prereg_id: str
    kill_rules: dict[str, Any]
    holdout_looks: int = 0
    status: str = "draft"
    stage: str = "paper"
    start_date: str = ""
    notes: str = ""
    git_sha: str = field(default_factory=git_sha)

    def validate(self) -> None:
        if not self.deployment_id or not self.sleeve or not self.strategy:
            raise ValueError("deployment_id, sleeve and strategy are required")
        if not 0.0 < float(self.risk_budget) <= 1.0:
            raise ValueError("risk_budget must be in (0, 1]")
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        if self.stage not in STAGES:
            raise ValueError(f"stage must be one of {STAGES}")
        if self.holdout_looks < 0:
            raise ValueError("holdout_looks must be ≥ 0")
        if not self.prereg_id:
            raise ValueError("prereg_id is required (no deployment without a pre-registration)")
        if not self.kill_rules:
            raise ValueError("kill_rules must be committed before deployment")
        if self.status in ACTIVE and self.git_sha.endswith("-dirty"):
            raise ValueError("an active deployment must point at a clean commit")

    def row(self) -> dict[str, Any]:
        d = asdict(self)
        d["frozen_params"] = json.dumps(self.frozen_params, sort_keys=True, default=str)
        d["kill_rules"] = json.dumps(self.kill_rules, sort_keys=True, default=str)
        d["timestamp"] = datetime.now(UTC).isoformat(timespec="seconds")
        return d


def load_deployments(path: Path | None = None, latest: bool = True) -> pd.DataFrame:
    """All rows (or the latest row per `deployment_id`), JSON columns parsed. Lines starting with
    '#' are comments."""
    p = path or deployments_path()
    if not p.exists():
        return pd.DataFrame(columns=DEPLOYMENT_FIELDS)
    df = pd.read_csv(p, comment="#", dtype={"git_sha": str, "prereg_id": str, "start_date": str})
    for c in ("frozen_params", "kill_rules"):
        df[c] = df[c].map(lambda v: json.loads(v) if isinstance(v, str) and v else {})
    if latest and len(df):
        df = df.groupby("deployment_id", sort=False).tail(1).reset_index(drop=True)
    return df


def record_deployment(dep: Deployment, path: Path | None = None) -> dict[str, Any]:
    """Validate and append one row. Refuses if the active risk budgets would sum above 1."""
    dep.validate()
    p = path or deployments_path()
    cur = load_deployments(p)
    if dep.status in ACTIVE:
        others = cur[(cur["status"].isin(ACTIVE)) & (cur["deployment_id"] != dep.deployment_id)]
        total = float(pd.to_numeric(others["risk_budget"], errors="coerce").fillna(0).sum()) + dep.risk_budget
        if total > 1.0 + 1e-9:
            raise ValueError(f"active risk budgets would sum to {total:.3f} > 1")
    row = dep.row()
    append_row(p, DEPLOYMENT_FIELDS, row)
    return row


def active_budgets(path: Path | None = None) -> dict[str, float]:
    """sleeve → risk budget of active (paper/live) deployments, for `AllocatorConfig.risk_budgets`."""
    df = load_deployments(path)
    df = df[df["status"].isin(ACTIVE)]
    return {str(s): float(b) for s, b in zip(df["sleeve"], df["risk_budget"], strict=True)}
