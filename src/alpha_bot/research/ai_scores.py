"""AI-analyst filing scores (FWD-AI-1): strict schema, validator, per-company aggregation, append-only files.

    python -m alpha_bot.research.ai_scores validate <file.jsonl> [...]
    python -m alpha_bot.research.ai_scores append --in rows.jsonl --date YYYY-MM-DD [--dir research/ai_scores]
    python -m alpha_bot.research.ai_scores aggregate --asof YYYY-MM-DD [--dir research/ai_scores]
    python -m alpha_bot.research.ai_scores scored [--dir ...]          # one scored accession per line
    python -m alpha_bot.research.ai_scores prior --cik N --before ISO [--n 2]   # PRIOR rows for the rubric

One JSON object per line in ``research/ai_scores/<YYYY-MM-DD>.jsonl`` (the UTC day the routine scored them), written
only by ``append`` (validated, sorted keys, never rewrites an existing row, refuses an accession already on file).
The rubric is ``ops/routines/ai_analyst_rubric.md`` (version ``RUBRIC_VERSION``); the spec and the aggregation are
frozen by ``research/prereg/forward_ai_analyst_2026-11.md`` §4.2:

- filing composite c = (guidance_change − risks_materializing + promises_kept − balance_sheet_stress +
  surprise_vs_prior_tone) / 5 ∈ [−2, 2];
- a row counts for decision date d only if valid, its rubric version matches, and the UTC dates of ``scored_at``
  **and** ``accepted`` are both < d; the first valid row per accession (earliest ``scored_at``) is the one that counts;
- company score S = [Σ w_k c_k / Σ w_k] × max_k δ_k, δ_k = 0.5^(age_k / half_life), w_k = δ_k × confidence_k, over
  the company's counted filings with age ≤ max_age days (age from the accepted date to d). No filing → no entry.

Loading is tolerant (bad lines are reported and skipped, never fatal: a bad file must not stop the virtual runner);
``validate`` and ``append`` are strict.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

SCHEMA = "ai_scores/1"
RUBRIC_VERSION = "1.0"
SCORES_DIR = Path(__file__).resolve().parents[3] / "research" / "ai_scores"
DIMENSIONS = ("guidance_change", "risks_materializing", "promises_kept", "balance_sheet_stress",
              "surprise_vs_prior_tone")
SIGNS = {"guidance_change": 1, "risks_materializing": -1, "promises_kept": 1, "balance_sheet_stress": -1,
         "surprise_vs_prior_tone": 1}
KINDS = {"earnings_release": "8-K", "10-Q": "10-Q", "10-K": "10-K"}
SECTIONS = {"results", "guidance", "mdna", "risk_factors", "market_risk"}
REQUIRED = {"schema": str, "rubric_version": str, "model_id": str, "scored_at": str, "ticker": str, "cik": int,
            "accession": str, "form": str, "kind": str, "filed": str, "accepted": str, "text_sha256": str,
            "sections_used": list, "scores": dict, "confidence": (int, float), "rationale": str, "citations": list}
OPTIONAL = {"prior_accession": (str, type(None)), "notes": (str, type(None)), "injection_flag": bool}
ACCESSION_RE = re.compile(r"^\d{10}-\d{2}-\d{6}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_RATIONALE = 600


def _utc(s: str) -> datetime:
    """ISO datetime in UTC (a trailing Z or an offset is honoured; naive = UTC)."""
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d.astimezone(UTC)


def _sentences(text: str) -> int:
    return len([p for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p])


def validate_row(row: Any) -> list[str]:
    """Every schema problem of one row (empty list = valid)."""
    if not isinstance(row, dict):
        return ["row is not a JSON object"]
    err: list[str] = []
    for k, t in REQUIRED.items():
        if k not in row:
            err.append(f"missing {k}")
        elif not isinstance(row[k], t) or (t is int and isinstance(row[k], bool)):
            err.append(f"{k}: wrong type {type(row[k]).__name__}")
    for k, t in OPTIONAL.items():
        if k in row and not isinstance(row[k], t):
            err.append(f"{k}: wrong type {type(row[k]).__name__}")
    extra = set(row) - set(REQUIRED) - set(OPTIONAL)
    if extra:
        err.append(f"unknown fields {sorted(extra)}")
    if err:
        return err
    if row["schema"] != SCHEMA:
        err.append(f"schema must be {SCHEMA}")
    if not re.fullmatch(r"\d+\.\d+", row["rubric_version"]):
        err.append("rubric_version must look like 1.0")
    if not row["model_id"].strip() or len(row["model_id"]) > 80:
        err.append("model_id must be a non-empty id")
    if not ACCESSION_RE.match(row["accession"]):
        err.append("accession must look like 0000320193-26-000010")
    if row["kind"] not in KINDS:
        err.append(f"kind must be one of {sorted(KINDS)}")
    elif row["form"] != KINDS[row["kind"]]:
        err.append(f"form {row['form']!r} does not match kind {row['kind']!r}")
    if not SHA_RE.match(row["text_sha256"]):
        err.append("text_sha256 must be 64 lowercase hex chars")
    if row["cik"] <= 0:
        err.append("cik must be positive")
    try:
        date.fromisoformat(row["filed"])
        scored, accepted = _utc(row["scored_at"]), _utc(row["accepted"])
        if scored <= accepted:
            err.append("scored_at must be after accepted (look-ahead guard)")
        if accepted.date() < date.fromisoformat(row["filed"]) - timedelta(days=1):
            err.append("accepted is before filed")
    except ValueError as e:
        err.append(f"bad date: {e}")
    sc = row["scores"]
    if set(sc) != set(DIMENSIONS):
        err.append(f"scores must have exactly {list(DIMENSIONS)}")
    else:
        for k in DIMENSIONS:
            v = sc[k]
            if not isinstance(v, int) or isinstance(v, bool) or not -2 <= v <= 2:
                err.append(f"scores.{k} must be an integer in -2..2")
    c = row["confidence"]
    if isinstance(c, bool) or not (math.isfinite(float(c)) and 0.0 <= float(c) <= 1.0):
        err.append("confidence must be in [0, 1]")
    used = row["sections_used"]
    if not used or any(s not in SECTIONS for s in used) or len(set(used)) != len(used):
        err.append(f"sections_used must be distinct names from {sorted(SECTIONS)}")
    cites = row["citations"]
    if not cites or any(not isinstance(s, str) or s not in used for s in cites):
        err.append("citations must be a non-empty subset of sections_used")
    r = row["rationale"].strip()
    if not r or len(r) > MAX_RATIONALE or _sentences(r) > 2:
        err.append(f"rationale must be 1-2 sentences, ≤ {MAX_RATIONALE} chars")
    return err


def composite(row: Mapping[str, Any]) -> float:
    return sum(SIGNS[k] * int(row["scores"][k]) for k in DIMENSIONS) / len(DIMENSIONS)


# ---------------------------------------------------------------------------------------------------- files
@dataclass
class Loaded:
    rows: list[dict]                         # valid rows, file order (files sorted by name)
    errors: list[tuple[str, int, str]]       # (file, line number, message)


def load_scores(directory: Path | str = SCORES_DIR) -> Loaded:
    rows: list[dict] = []
    errors: list[tuple[str, int, str]] = []
    d = Path(directory)
    if not d.is_dir():
        return Loaded(rows, errors)
    for f in sorted(d.glob("*.jsonl")):
        for i, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                errors.append((f.name, i, f"not JSON: {e}"))
                continue
            bad = validate_row(row)
            if bad:
                errors.append((f.name, i, "; ".join(bad)))
            else:
                rows.append(row)
    return Loaded(rows, errors)


def first_per_accession(rows: Iterable[dict]) -> list[dict]:
    best: dict[str, dict] = {}
    for r in rows:
        a = r["accession"]
        if a not in best or _utc(r["scored_at"]) < _utc(best[a]["scored_at"]):
            best[a] = r
    return sorted(best.values(), key=lambda r: (r["accepted"], r["accession"]))


def counted(rows: Iterable[dict], decision: date, rubric_version: str = RUBRIC_VERSION) -> list[dict]:
    """Rows usable for a decision at the close of ``decision`` (prereg §4.2)."""
    ok = [r for r in rows if r["rubric_version"] == rubric_version
          and _utc(r["scored_at"]).date() < decision and _utc(r["accepted"]).date() < decision]
    return first_per_accession(ok)


def company_scores(rows: Iterable[dict], decision: date, half_life_days: float = 91.0, max_age_days: int = 365,
                   rubric_version: str = RUBRIC_VERSION) -> dict[int, float]:
    """CIK → company score S at the close of ``decision`` (only companies with a counted filing)."""
    by: dict[int, list[tuple[float, float, float]]] = {}
    for r in counted(rows, decision, rubric_version):
        age = (decision - _utc(r["accepted"]).date()).days
        if age > max_age_days:
            continue
        delta = 0.5 ** (age / half_life_days)
        by.setdefault(int(r["cik"]), []).append((delta, delta * float(r["confidence"]), composite(r)))
    out: dict[int, float] = {}
    for cik, xs in by.items():
        wsum = sum(w for _, w, _ in xs)
        mean = sum(w * c for _, w, c in xs) / wsum if wsum > 0 else 0.0
        out[cik] = mean * max(d for d, _, _ in xs)
    return out


def prior_rows(rows: Iterable[dict], cik: int, before: str, n: int = 2) -> list[dict]:
    """The company's last ``n`` counted rows for filings accepted before ``before`` (PRIOR context; own files only).
    Only the fields the rubric needs: no other company, no prices."""
    b = _utc(before)
    mine = [r for r in first_per_accession(rows) if int(r["cik"]) == cik and _utc(r["accepted"]) < b]
    keep = ("accession", "kind", "filed", "scores", "confidence", "rationale")
    return [{k: r[k] for k in keep} for r in mine[-n:]]


def scored_accessions(directory: Path | str = SCORES_DIR) -> set[str]:
    """Every accession with a row on file (valid or not, so a broken row is never silently re-scored)."""
    out: set[str] = set()
    d = Path(directory)
    for f in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        for line in f.read_text().splitlines():
            try:
                a = json.loads(line).get("accession")
            except (json.JSONDecodeError, AttributeError):
                continue
            if isinstance(a, str):
                out.add(a)
    return out


def append_rows(rows: list[dict], day: date, directory: Path | str = SCORES_DIR) -> Path:
    """Validate every row, then append to ``<dir>/<day>.jsonl``. All-or-nothing; refuses duplicates."""
    problems = []
    seen = scored_accessions(directory)
    batch: set[str] = set()
    for i, r in enumerate(rows, 1):
        bad = validate_row(r)
        if bad:
            problems.append(f"row {i}: {'; '.join(bad)}")
            continue
        if r["accession"] in seen or r["accession"] in batch:
            problems.append(f"row {i}: accession {r['accession']} already scored (append-only)")
        if _utc(r["scored_at"]).date() != day:
            problems.append(f"row {i}: scored_at {r['scored_at']} is not on {day}")
        batch.add(r["accession"])
    if problems:
        raise ValueError("refusing to append:\n" + "\n".join(problems))
    path = Path(directory) / f"{day.isoformat()}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
    return path


# ---------------------------------------------------------------------------------------------------- CLI
def _read_jsonl(path: Path) -> list[Any]:
    out = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise SystemExit(f"{path}:{i}: not JSON: {e}") from None
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("files", nargs="+")
    a = sub.add_parser("append")
    a.add_argument("--in", dest="inp", required=True)
    a.add_argument("--date", required=True)
    a.add_argument("--dir", default=str(SCORES_DIR))
    g = sub.add_parser("aggregate")
    g.add_argument("--asof", required=True)
    g.add_argument("--dir", default=str(SCORES_DIR))
    s = sub.add_parser("scored")
    s.add_argument("--dir", default=str(SCORES_DIR))
    pr = sub.add_parser("prior")
    pr.add_argument("--cik", type=int, required=True)
    pr.add_argument("--before", required=True, help="the new filing's accepted time (ISO)")
    pr.add_argument("--n", type=int, default=2)
    pr.add_argument("--dir", default=str(SCORES_DIR))
    ns = p.parse_args(argv)
    if ns.cmd == "validate":
        bad = 0
        for f in ns.files:
            for i, row in enumerate(_read_jsonl(Path(f)), 1):
                for e in validate_row(row):
                    bad += 1
                    print(f"{f}:{i}: {e}")
        print(f"[ai_scores] {'OK' if not bad else f'{bad} problem(s)'}")
        return 1 if bad else 0
    if ns.cmd == "append":
        try:
            path = append_rows(_read_jsonl(Path(ns.inp)), date.fromisoformat(ns.date), ns.dir)
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
        print(f"[ai_scores] appended to {path}")
        return 0
    if ns.cmd == "aggregate":
        ld = load_scores(ns.dir)
        for f, i, e in ld.errors:
            print(f"[ai_scores] skipped {f}:{i}: {e}", file=sys.stderr)
        sc = company_scores(ld.rows, date.fromisoformat(ns.asof))
        print(json.dumps({str(k): round(v, 4) for k, v in sorted(sc.items())}, indent=1))
        return 0
    if ns.cmd == "prior":
        for r in prior_rows(load_scores(ns.dir).rows, ns.cik, ns.before, ns.n):
            print(json.dumps(r, sort_keys=True, ensure_ascii=False))
        return 0
    for acc in sorted(scored_accessions(ns.dir)):
        print(acc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
