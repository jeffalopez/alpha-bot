"""FWD-AI-1 score schema, aggregation and append-only files (research/ai_scores.py). Offline, deterministic."""
from __future__ import annotations

import json
from datetime import date

import pytest

from alpha_bot.research import ai_scores as A


def row(**kw):
    r = {"schema": A.SCHEMA, "rubric_version": "1.0", "model_id": "claude-test", "scored_at": "2026-11-02T23:10:00Z",
         "ticker": "AAPL", "cik": 320193, "accession": "0000320193-26-000101", "form": "8-K",
         "kind": "earnings_release", "filed": "2026-10-30", "accepted": "2026-10-30T20:31:00Z",
         "text_sha256": "a" * 64, "sections_used": ["results", "guidance"],
         "scores": {"guidance_change": 1, "risks_materializing": 0, "promises_kept": 1, "balance_sheet_stress": 0,
                    "surprise_vs_prior_tone": 1},
         "confidence": 0.8, "rationale": "Results section shows revenue up 8% and the guidance section raises Q1.",
         "citations": ["results", "guidance"]}
    r.update(kw)
    return r


def test_valid_row_and_composite():
    assert A.validate_row(row()) == []
    assert A.composite(row()) == pytest.approx(3 / 5)
    bad = row(scores={**row()["scores"], "risks_materializing": 2, "balance_sheet_stress": 2})
    assert A.composite(bad) == pytest.approx((1 - 2 + 1 - 2 + 1) / 5)


@pytest.mark.parametrize("change,msg", [
    ({"scored_at": "2026-10-30T20:00:00Z"}, "look-ahead"),
    ({"confidence": 1.5}, "confidence"),
    ({"scores": {"guidance_change": 3, "risks_materializing": 0, "promises_kept": 0, "balance_sheet_stress": 0,
                 "surprise_vs_prior_tone": 0}}, "-2..2"),
    ({"scores": {"guidance_change": 1}}, "exactly"),
    ({"citations": ["mdna"]}, "citations"),
    ({"rationale": "One. Two. Three."}, "rationale"),
    ({"form": "10-Q"}, "does not match"),
    ({"accession": "abc"}, "accession"),
    ({"extra": 1}, "unknown fields"),
    ({"cik": True}, "wrong type"),
    ({"schema": "x"}, "schema"),
])
def test_invalid_rows(change, msg):
    errs = A.validate_row(row(**change))
    assert errs and any(msg in e for e in errs), errs


def test_counted_is_strictly_before_decision():
    r = row()                                           # scored 2026-11-02, accepted 2026-10-30
    assert A.counted([r], date(2026, 11, 2)) == []      # scored on the decision date: not yet
    assert len(A.counted([r], date(2026, 11, 3))) == 1
    late = row(accession="0000320193-26-000102", accepted="2026-11-02T21:00:00Z",
               scored_at="2026-11-02T23:00:00Z")
    assert A.counted([late], date(2026, 11, 2)) == []
    assert A.counted([row(rubric_version="2.0")], date(2026, 12, 1)) == []


def test_first_row_per_accession_counts():
    a = row(scored_at="2026-11-03T23:00:00Z", scores={**row()["scores"], "guidance_change": -2})
    b = row()                                           # earlier scored_at → wins
    got = A.counted([a, b], date(2026, 12, 1))
    assert len(got) == 1 and got[0]["scores"]["guidance_change"] == 1


def test_company_score_decay_and_weights():
    d = date(2026, 11, 30)
    r1 = row()
    S = A.company_scores([r1], d)
    age = (d - date(2026, 10, 30)).days
    assert S[320193] == pytest.approx(0.6 * 0.5 ** (age / 91))
    r2 = row(accession="0000320193-26-000200", kind="10-Q", form="10-Q", accepted="2026-10-31T12:00:00Z",
             filed="2026-10-31", confidence=0.0)
    assert A.company_scores([r1, r2], d)[320193] == pytest.approx(S[320193] * 0.5 ** (-1 / 91))  # max δ from r2
    old = row(accepted="2025-10-01T12:00:00Z", filed="2025-10-01", scored_at="2025-10-02T00:00:00Z")
    assert A.company_scores([old], d) == {}             # older than 365 days


def test_load_is_tolerant_and_append_is_strict(tmp_path):
    p = A.append_rows([row()], date(2026, 11, 2), tmp_path)
    assert p.name == "2026-11-02.jsonl"
    with pytest.raises(ValueError, match="already scored"):
        A.append_rows([row()], date(2026, 11, 2), tmp_path)
    with pytest.raises(ValueError, match="not on"):
        A.append_rows([row(accession="0000320193-26-000300")], date(2026, 11, 3), tmp_path)
    with pytest.raises(ValueError, match="confidence"):
        A.append_rows([row(accession="0000320193-26-000301", confidence=2)], date(2026, 11, 2), tmp_path)
    (tmp_path / "2026-11-03.jsonl").write_text("not json\n" + json.dumps(row(confidence=9)) + "\n")
    ld = A.load_scores(tmp_path)
    assert len(ld.rows) == 1 and len(ld.errors) == 2
    assert A.scored_accessions(tmp_path) == {"0000320193-26-000101"}
    assert A.load_scores(tmp_path / "missing").rows == []
    line = p.read_text().splitlines()[0]
    assert line == json.dumps(row(), sort_keys=True, ensure_ascii=False)


def test_cli(tmp_path, capsys):
    src = tmp_path / "in.jsonl"
    src.write_text(json.dumps(row()) + "\n")
    d = tmp_path / "scores"
    assert A.main(["validate", str(src)]) == 0
    assert A.main(["append", "--in", str(src), "--date", "2026-11-02", "--dir", str(d)]) == 0
    assert A.main(["append", "--in", str(src), "--date", "2026-11-02", "--dir", str(d)]) == 1
    assert A.main(["scored", "--dir", str(d)]) == 0
    assert "0000320193-26-000101" in capsys.readouterr().out
    assert A.main(["aggregate", "--asof", "2026-11-30", "--dir", str(d)]) == 0
    assert "320193" in capsys.readouterr().out
    assert A.main(["prior", "--cik", "320193", "--before", "2026-12-01T00:00:00Z", "--dir", str(d)]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["accession"] == "0000320193-26-000101" and "ticker" not in got
    assert A.prior_rows(A.load_scores(d).rows, 320193, "2026-10-30T20:31:00Z") == []
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps(row(confidence=-1)) + "\n")
    assert A.main(["validate", str(bad)]) == 1


def test_committed_score_files_are_valid():
    """Every committed row validates (the routine validates before committing; this catches a hand edit)."""
    ld = A.load_scores()
    assert ld.errors == [], ld.errors[:5]
