"""Build the EDGAR event table (DEV only, 2016–2022; filer history from 2014).

  PYTHONPATH=src .venv/bin/python scripts/build_events.py [--phase 13d,flags] [--limit N]

Phase "13d": quarterly master index 2014Q1–2022Q4 → every initial SC 13D filed 2016–2022
(full submission text, first 600 KB) → header + Item 4 classification → event rows.
Phase "flags": universe issuers (CIK map from `stock_inputs_dev.pkl`, plus predecessors) →
submissions JSON → 8-K 4.01 / 5.02 primary documents, NT 10-K/10-Q, going-concern full-text
search + verification, IPO lockups. Output: `~/alpha-bot/data/cache/edgar/events/events_dev.pkl`
({"events", "parsed_13d", "meta"}). Spec: research/prereg/explore_events.md.
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import pandas as pd

from alpha_bot.data import edgar
from alpha_bot.data import events as E

OUT = E.EVENTS_CACHE / "events_dev.pkl"
INPUTS = Path(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))


def phase_13d(client, limit: int | None) -> dict:
    t0 = time.monotonic()
    index = E.load_index(client=client)
    if limit:
        keep = index[index["form"] == "SC 13D"].drop_duplicates("accession").sample(limit, random_state=0)["accession"]
        sub = index[index["accession"].isin(keep) | (index["form"] != "SC 13D")]
    else:
        sub = index
    parsed = E.fetch_13d_filings(sub, client)
    issuers = set(edgar.ticker_map(client)["cik"].astype(int))
    ev_all = E.activist_13d_events(parsed, index, issuers, require_activist=False)
    print(f"[13d] parsed {len(parsed)} filings, {int(ev_all['event_type'].eq('activist_13d').sum())} activist, "
          f"{time.monotonic() - t0:.0f}s")
    return {"parsed_13d": parsed, "events_13d": ev_all}


def phase_flags(client, limit: int | None) -> dict:
    t0 = time.monotonic()
    inputs = pd.read_pickle(INPUTS)
    cmap = inputs["meta"]["cik_map"].dropna(subset=["cik"])
    ciks = sorted({x for k in cmap["cik"].astype(int) for x in edgar.cik_history(int(k))})
    if limit:
        ciks = ciks[:limit]
    from alpha_bot.data.universe import load_universe
    ud = load_universe(500)
    raw = ud.raw_close.loc[: E.INDEX_END]
    first_bar = raw.apply(lambda s: s.first_valid_index())
    inst_of = {}
    for inst, k in cmap["cik"].astype(int).items():
        inst_of.setdefault(k, []).append(inst)
    subs = {}
    for i, k in enumerate(ciks):
        subs[k] = E.load_submissions(k, client)
        if i % 200 == 0:
            print(f"[flags] submissions {i}/{len(ciks)} {time.monotonic() - t0:.0f}s")
    gc = pd.concat([E.fts_going_concern(ciks, y, client) for y in range(2016, 2023)], ignore_index=True)
    print(f"[flags] going-concern FTS hits: {len(gc)} ({time.monotonic() - t0:.0f}s)")
    rows = []
    for i, k in enumerate(ciks):
        rows += E.red_flag_events_for_cik(k, subs[k], client, gc)
        fb = [first_bar.get(inst) for inst in inst_of.get(k, []) if first_bar.get(inst) is not None]
        fb = min(fb) if fb else None
        if fb is not None and fb > pd.Timestamp("2016-01-04"):
            rows += E.lockup_events(subs[k], fb, k)
        if i % 100 == 0:
            print(f"[flags] {i}/{len(ciks)} issuers, {len(rows)} flags, {time.monotonic() - t0:.0f}s")
    ev = pd.DataFrame(rows, columns=E.EVENT_COLUMNS) if rows else E.empty_events()
    nsub = sum(len(s) for s in subs.values())
    return {"events_flags": E.clip_events(ev), "flags_meta": {"issuers": len(ciks), "filings": nsub,
                                                                "gc_hits": len(gc)}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", default="13d,flags")
    ap.add_argument("--limit", type=int, default=None, help="small sample for a smoke run")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    client = E.events_client()
    out = Path(a.out)
    res = pd.read_pickle(out) if out.exists() else {}
    for ph in a.phase.split(","):
        res.update(phase_13d(client, a.limit) if ph == "13d" else phase_flags(client, a.limit))
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.to_pickle(res, out)
    parts = [res[k] for k in ("events_13d", "events_flags") if k in res]
    if parts:
        ev = E.clip_events(pd.concat(parts, ignore_index=True))
        res["events"] = ev
        pd.to_pickle(res, out)
        print(ev["event_type"].value_counts().to_string())
        print(pd.crosstab(ev["accepted_ts"].dt.year, ev["event_type"]).to_string())


if __name__ == "__main__":
    main()
