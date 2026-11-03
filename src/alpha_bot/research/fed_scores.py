"""AI Fed-reader document scores (FWD-FED-1): strict schema, validator, signal, events, append-only files.

    python -m alpha_bot.research.fed_scores validate <file.jsonl> [...]
    python -m alpha_bot.research.fed_scores append --in rows.jsonl --date YYYY-MM-DD [--dir research/fed_scores]
    python -m alpha_bot.research.fed_scores signal --asof YYYY-MM-DD [--dir ...]       # s at that decision close
    python -m alpha_bot.research.fed_scores prior --kind K --before ISO [--n 2]       # PRIOR rows for the rubric

One JSON object per line in ``research/fed_scores/<YYYY-MM-DD>.jsonl`` (the UTC day the routine scored them), written
only by ``append`` (validated, sorted keys, never rewrites a row, refuses a ``doc_id`` already on file). The rubric is
``ops/routines/fed_reader_rubric.md`` (version ``RUBRIC_VERSION``); spec frozen by
``research/prereg/forward_fed_reader_2026-11.md`` §4.2:

- document composite c = (−policy_path − inflation_concern + growth_outlook − risk_concern) / 4 ∈ [−2, 2]
  (positive = risk-on); ``stance_level`` is a diagnostic and never enters c;
- a row counts for decision close d only if valid, its rubric version matches, and the UTC dates of ``scored_at``
  **and** ``published`` are both < d; the first valid row per ``doc_id`` (earliest ``scored_at``) counts;
- S_d = Σ conf·c / Σ conf over counted documents with 1 ≤ (d − published date) ≤ window_days; s_d = clip(S_d / scale,
  −1, 1); none (or Σ conf = 0) → 0.

Shares the timestamp/sentence helpers of ``ai_scores`` (FWD-AI-1), whose behaviour is unchanged. Loading is tolerant
(bad lines are reported and skipped: a bad file must not stop the virtual runner); ``validate``/``append`` are strict.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from alpha_bot.research.ai_scores import _read_jsonl, _sentences, _utc

SCHEMA = "fed_scores/1"
RUBRIC_VERSION = "1.0"
SCORES_DIR = Path(__file__).resolve().parents[3] / "research" / "fed_scores"
DIMENSIONS = ("policy_path", "inflation_concern", "growth_outlook", "risk_concern")
SIGNS = {"policy_path": -1, "inflation_concern": -1, "growth_outlook": 1, "risk_concern": -1}
KINDS = ("statement", "press_conference", "minutes")
SECTIONS = {"document", "context"}
REQUIRED = {"schema": str, "rubric_version": str, "model_id": str, "scored_at": str, "doc_id": str, "kind": str,
            "meeting": str, "published": str, "text_sha256": str, "sections_used": list, "scores": dict,
            "stance_level": int, "confidence": (int, float), "rationale": str, "citations": list}
OPTIONAL = {"prior_doc_id": (str, type(None)), "notes": (str, type(None)), "injection_flag": bool}
DOC_ID_RE = re.compile(r"^(statement|press_conference|minutes)-(\d{8})$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_RATIONALE = 600


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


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
    m = DOC_ID_RE.match(row["doc_id"])
    if row["kind"] not in KINDS:
        err.append(f"kind must be one of {list(KINDS)}")
    if not m:
        err.append("doc_id must look like statement-20261028")
    else:
        if m.group(1) != row["kind"]:
            err.append("doc_id does not match kind")
        ymd = m.group(2)
        if row["meeting"] != f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}":
            err.append("meeting does not match doc_id")
    if not SHA_RE.match(row["text_sha256"]):
        err.append("text_sha256 must be 64 lowercase hex chars")
    try:
        meeting = date.fromisoformat(row["meeting"])
        scored, published = _utc(row["scored_at"]), _utc(row["published"])
        if scored <= published:
            err.append("scored_at must be after published (look-ahead guard)")
        if published.date() < meeting - timedelta(days=1):
            err.append("published is before the meeting")
    except ValueError as e:
        err.append(f"bad date: {e}")
    sc = row["scores"]
    if set(sc) != set(DIMENSIONS):
        err.append(f"scores must have exactly {list(DIMENSIONS)}")
    else:
        for k in DIMENSIONS:
            if not _is_int(sc[k]) or not -2 <= sc[k] <= 2:
                err.append(f"scores.{k} must be an integer in -2..2")
    if not -2 <= row["stance_level"] <= 2:
        err.append("stance_level must be an integer in -2..2")
    c = row["confidence"]
    if isinstance(c, bool) or not (math.isfinite(float(c)) and 0.0 <= float(c) <= 1.0):
        err.append("confidence must be in [0, 1]")
    used = row["sections_used"]
    if not used or "document" not in used or any(s not in SECTIONS for s in used) or len(set(used)) != len(used):
        err.append(f"sections_used must be distinct names from {sorted(SECTIONS)} and include document")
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
    rows: list[dict]
    errors: list[tuple[str, int, str]]


def load_scores(directory: Path | str = SCORES_DIR) -> Loaded:
    rows: list[dict] = []
    errors: list[tuple[str, int, str]] = []
    d = Path(directory)
    for f in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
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


def first_per_doc(rows: Iterable[dict]) -> list[dict]:
    best: dict[str, dict] = {}
    for r in rows:
        k = r["doc_id"]
        if k not in best or _utc(r["scored_at"]) < _utc(best[k]["scored_at"]):
            best[k] = r
    return sorted(best.values(), key=lambda r: (r["published"], r["doc_id"]))


def counted(rows: Iterable[dict], decision: date, rubric_version: str = RUBRIC_VERSION) -> list[dict]:
    """Rows usable for a decision at the close of ``decision`` (prereg §4.2)."""
    ok = [r for r in rows if r["rubric_version"] == rubric_version
          and _utc(r["scored_at"]).date() < decision and _utc(r["published"]).date() < decision]
    return first_per_doc(ok)


def raw_signal(rows: Iterable[dict], decision: date, window_days: int = 21,
               rubric_version: str = RUBRIC_VERSION) -> float | None:
    """S_d (confidence-weighted mean composite of the documents in the window), None if no weight."""
    xs = [(float(r["confidence"]), composite(r)) for r in counted(rows, decision, rubric_version)
          if 1 <= (decision - _utc(r["published"]).date()).days <= window_days]
    w = sum(c for c, _ in xs)
    return sum(c * v for c, v in xs) / w if w > 0 else None


def signal(rows: Iterable[dict], decision: date, window_days: int = 21, score_scale: float = 1.0,
           rubric_version: str = RUBRIC_VERSION) -> float:
    """s_d ∈ [−1, 1] at the close of ``decision`` (0 = no counted document in the window)."""
    S = raw_signal(rows, decision, window_days, rubric_version)
    return 0.0 if S is None else max(-1.0, min(1.0, S / score_scale))


def events(rows: Iterable[dict], first: date = date(2026, 11, 4), rubric_version: str = RUBRIC_VERSION,
           max_lag_bdays: int = 3) -> list[dict]:
    """P1 events (prereg §6): one per FOMC meeting (statement + press conference) and per minutes release published
    on/after ``first``; E = confidence-weighted mean composite of the event's first rows scored within
    ``max_lag_bdays`` business days of publication; ``first_scored`` = the earliest such ``scored_at`` (prices are
    joined at verdict time: R starts at the open after the first session whose close is after that UTC date)."""
    groups: dict[str, list[dict]] = {}
    for r in first_per_doc(x for x in rows if x["rubric_version"] == rubric_version):
        pub = _utc(r["published"])
        if pub.date() < first:
            continue
        lag = sum(1 for i in range(1, (_utc(r["scored_at"]).date() - pub.date()).days + 1)
                  if (pub.date() + timedelta(days=i)).weekday() < 5)
        if lag > max_lag_bdays:
            continue
        key = f"minutes-{r['meeting']}" if r["kind"] == "minutes" else f"meeting-{r['meeting']}"
        groups.setdefault(key, []).append(r)
    out = []
    for key, rs in sorted(groups.items(), key=lambda kv: min(r["published"] for r in kv[1])):
        w = sum(float(r["confidence"]) for r in rs)
        if w <= 0:
            continue
        out.append({"event": key, "docs": [r["doc_id"] for r in rs],
                    "E": sum(float(r["confidence"]) * composite(r) for r in rs) / w,
                    "published": min(r["published"] for r in rs),
                    "first_scored": min(r["scored_at"] for r in rs)})
    return out


def prior_rows(rows: Iterable[dict], kind: str, before: str, n: int = 2) -> list[dict]:
    """The last ``n`` counted rows of the same kind published before ``before`` (PRIOR context; own files only)."""
    b = _utc(before)
    mine = [r for r in first_per_doc(rows) if r["kind"] == kind and _utc(r["published"]) < b]
    keep = ("doc_id", "kind", "meeting", "published", "scores", "stance_level", "confidence", "rationale")
    return [{k: r[k] for k in keep} for r in mine[-n:]]


def scored_docs(directory: Path | str = SCORES_DIR) -> set[str]:
    """Every doc_id with a row on file (valid or not, so a broken row is never silently re-scored)."""
    out: set[str] = set()
    d = Path(directory)
    for f in sorted(d.glob("*.jsonl")) if d.is_dir() else []:
        for line in f.read_text().splitlines():
            try:
                k = json.loads(line).get("doc_id")
            except (json.JSONDecodeError, AttributeError):
                continue
            if isinstance(k, str):
                out.add(k)
    return out


def append_rows(rows: list[dict], day: date, directory: Path | str = SCORES_DIR) -> Path:
    """Validate every row, then append to ``<dir>/<day>.jsonl``. All-or-nothing; refuses duplicates."""
    problems = []
    seen = scored_docs(directory)
    batch: set[str] = set()
    for i, r in enumerate(rows, 1):
        bad = validate_row(r)
        if bad:
            problems.append(f"row {i}: {'; '.join(bad)}")
            continue
        if r["doc_id"] in seen or r["doc_id"] in batch:
            problems.append(f"row {i}: doc_id {r['doc_id']} already scored (append-only)")
        if _utc(r["scored_at"]).date() != day:
            problems.append(f"row {i}: scored_at {r['scored_at']} is not on {day}")
        batch.add(r["doc_id"])
    if problems:
        raise ValueError("refusing to append:\n" + "\n".join(problems))
    path = Path(directory) / f"{day.isoformat()}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
    return path


# ---------------------------------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("files", nargs="+")
    a = sub.add_parser("append")
    a.add_argument("--in", dest="inp", required=True)
    a.add_argument("--date", required=True)
    a.add_argument("--dir", default=str(SCORES_DIR))
    g = sub.add_parser("signal")
    g.add_argument("--asof", required=True)
    g.add_argument("--dir", default=str(SCORES_DIR))
    pr = sub.add_parser("prior")
    pr.add_argument("--kind", choices=KINDS, required=True)
    pr.add_argument("--before", required=True, help="the new document's published time (ISO)")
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
        print(f"[fed_scores] {'OK' if not bad else f'{bad} problem(s)'}")
        return 1 if bad else 0
    if ns.cmd == "append":
        try:
            path = append_rows(_read_jsonl(Path(ns.inp)), date.fromisoformat(ns.date), ns.dir)
        except ValueError as e:
            print(e, file=sys.stderr)
            return 1
        print(f"[fed_scores] appended to {path}")
        return 0
    ld = load_scores(ns.dir)
    for f, i, e in ld.errors:
        print(f"[fed_scores] skipped {f}:{i}: {e}", file=sys.stderr)
    if ns.cmd == "signal":
        d = date.fromisoformat(ns.asof)
        print(json.dumps({"asof": ns.asof, "S": raw_signal(ld.rows, d), "s": signal(ld.rows, d),
                          "counted": [r["doc_id"] for r in counted(ld.rows, d)]}, indent=1))
        return 0
    for r in prior_rows(ld.rows, ns.kind, ns.before, ns.n):
        print(json.dumps(r, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
