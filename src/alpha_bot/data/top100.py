"""Fixed top-100 US large-cap universe snapshot for the AI-analyst forward test (FWD-AI-1).

    python -m alpha_bot.data.top100 --asof 2026-10-30            # top-100 AND the paired next-400, one run
    python -m alpha_bot.data.top100 --check                       # exit 1 if top100/next400 files are unpaired
    python -m alpha_bot.data.top100 --asof 2026-10-30 --top-only [--candidates 220] [--out ...csv]
    python -m alpha_bot.data.top100 --asof 2026-10-30 --n 400 --candidates 1300 \
        --exclude research/universe/top100_us_2026-10-30.csv       # FWD-AI-2 next-400 (ranks 101-500)

The 100 largest US-listed common stocks by market capitalization at the ``asof`` close, among companies that file
10-K/10-Q with the SEC (domestic filers; 20-F/40-F foreign filers and ADRs are excluded: the AI analyst reads only
10-K/10-Q/8-K). One line per company (one share class). Prereg: `research/prereg/forward_ai_analyst_2026-11.md` §4.1.

Sources (all free):
- candidates: SEC ``company_tickers.json`` (current registrants, listed roughly by market value), the first
  ``candidates`` CIKs;
- shares: XBRL company facts. ``dei:EntityCommonStockSharesOutstanding`` (cover page) when it has an undimensioned
  value dated within 400 days of ``asof``; otherwise (multi-class issuers report it per class, which company facts
  omit) the latest quarterly ``us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding`` (all classes, as
  converted), times a class ratio for the few issuers whose traded class isn't the conversion unit
  (``CLASS_RATIO``: Berkshire reports class-A equivalents, BRK.B = 1/1500 of an A share);
- domestic filer: a 10-K or 10-Q in its facts filed within 400 days of ``asof``;
- price: the raw (unadjusted) close at ``asof`` from the injected price function (Alpaca in the CLI).

Market cap is approximate (cover-page or diluted shares × one class's price), good enough to rank and cap-weight
100 mega-caps. The snapshot is fixed and committed; refresh quarterly as a new dated file (prereg §4.1). It is
**not** point-in-time history: never apply it to dates before its own (survivorship irrelevant forward only).

``--exclude <snapshot.csv>`` (FWD-AI-2, `research/prereg/forward_ai_analyst_2026-11-02_v2.md` §4.1): rank as above,
drop every CIK of that snapshot, keep the next ``n``, ranks numbered after the excluded file's size (101-500), and
write ``next<n>_us_<asof>.csv``: a universe disjoint from the top 100 by construction.

Pairing (v2 prereg §4.1: the next-400 is refreshed with every top-100 refresh, same close): a plain top-100 build
(``--asof`` only) now writes **both** files in one run, the next-400 excluding the top-100 it just wrote
(``--next-candidates``, default 1300 as in the first build; ``--top-only`` skips it). ``--check`` exits 1 when the
committed snapshots are unpaired (``pairing_problems``); ``tests/test_ai_tilt.py`` runs the same check on every
commit, so a refresh that lands only one file fails loudly.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from alpha_bot.data.edgar import FACTS_URL, TICKERS_URL, EdgarClient

UNIVERSE_DIR = Path(__file__).resolve().parents[3] / "research" / "universe"
MAX_SHARES_AGE = 400                    # days; mega-cap share counts drift a few %/yr
CLASS_RATIO = {1067983: 1500.0,         # CIK → traded-class shares per reported share (BRK: A-equivalents → B)
               # ADS issuers report ordinary shares; the US line is the ADS. BeOne Medicines (ONC): 1 ADS = 13
               # ordinary shares (2026-12-28: ranked 101 at $547 bn in next400_us_2026-10-30.csv, true ~$42 bn;
               # that snapshot and its V2 ledgers keep the error: prereg amendments closed 2026-11-30)
               1651308: 1.0 / 13.0}
# Issuers whose company facts carry no usable undimensioned share count (per-class cover pages only): read by hand
# from the cover page of the 10-Q named (traded-class equivalents). Refresh with each quarterly snapshot.
MANUAL_SHARES = {
    1067983: (488_450 * 1500 + 1_408_035_161, "manual: BRK 10-Q 2026-06-30 cover, A x1500 + B", "2026-07-29"),
    1403161: (1_704_112_694, "manual: V 10-Q 2026-06-30 cover, class A only (B/C ~4% as converted omitted)",
              "2026-07-21"),
}
COLUMNS = ["rank", "ticker", "cik", "company", "shares_outstanding", "shares_source", "shares_asof", "close",
           "market_cap"]
PriceFn = Callable[[list[str], date], dict[str, float]]


def alpaca_symbol(sec_ticker: str) -> str:
    """SEC writes share classes with a dash (BRK-B); Alpaca with a dot (BRK.B)."""
    return sec_ticker.strip().upper().replace("-", ".")


def candidates(tickers_json: dict, n: int) -> list[tuple[str, int, str]]:
    """First ``n`` distinct CIKs of company_tickers.json in file order: (Alpaca symbol, cik, title)."""
    out: list[tuple[str, int, str]] = []
    seen: set[int] = set()
    for v in tickers_json.values():
        cik = int(v["cik_str"])
        if cik in seen:
            continue
        seen.add(cik)
        out.append((alpaca_symbol(v["ticker"]), cik, str(v["title"])))
        if len(out) >= n:
            break
    return out


def _entries(facts: dict, tax: str, tag: str) -> list[dict]:
    return facts.get("facts", {}).get(tax, {}).get(tag, {}).get("units", {}).get("shares", []) or []


def is_domestic_filer(facts: dict, asof: date, max_days: int = 400) -> bool:
    lo = pd.Timestamp(asof) - pd.Timedelta(days=max_days)
    for tax in facts.get("facts", {}).values():
        for fact in tax.values():
            for rows in fact.get("units", {}).values():
                for r in rows:
                    if r.get("form") in ("10-K", "10-Q") and lo <= pd.Timestamp(r.get("filed", "1900-01-01")) \
                            <= pd.Timestamp(asof):
                        return True
    return False


def shares_outstanding(facts: dict, cik: int, asof: date) -> tuple[float, str, str] | None:
    """(shares in traded-class units, source, as-of date) known at ``asof`` (filed ≤ asof), or None."""
    A = pd.Timestamp(asof)
    dei = [r for r in _entries(facts, "dei", "EntityCommonStockSharesOutstanding")
           if pd.Timestamp(r["filed"]) <= A and r.get("val")]
    if dei:
        end = max(r["end"] for r in dei)
        if (A - pd.Timestamp(end)).days <= MAX_SHARES_AGE:
            rows = [r for r in dei if r["end"] == end]
            accn = max(r["accn"] for r in rows)
            val = sum(float(r["val"]) for r in rows if r["accn"] == accn)
            return val * CLASS_RATIO.get(cik, 1.0), "dei", end
    dil = [r for r in _entries(facts, "us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding")
           if pd.Timestamp(r["filed"]) <= A and r.get("val") and r.get("form") in ("10-Q", "10-K")
           and "start" in r and 80 <= (pd.Timestamp(r["end"]) - pd.Timestamp(r["start"])).days <= 100]
    if not dil:
        return None
    best = max(dil, key=lambda r: (r["end"], r["filed"]))
    if (A - pd.Timestamp(best["end"])).days > MAX_SHARES_AGE:
        return None
    return float(best["val"]) * CLASS_RATIO.get(cik, 1.0), "diluted_wavg_q", best["end"]


def build(cands: Iterable[tuple[str, int, str]], facts_of: Callable[[int], dict], prices: PriceFn, asof: date,
          n: int = 100, log=print, exclude: Iterable[int] = (), first_rank: int = 1) -> pd.DataFrame:
    """Rank candidates by shares × close; keep the top ``n`` domestic filers whose CIK is not in ``exclude`` (ranks
    numbered from ``first_rank``). Pure apart from the injected I/O."""
    rows, dropped = [], []
    skip = {int(c) for c in exclude}
    cands = [c for c in cands if int(c[1]) not in skip]
    for sym, cik, title in cands:
        facts = facts_of(cik)
        if not is_domestic_filer(facts, asof):
            dropped.append((sym, "no 10-K/10-Q within 400 days (foreign filer?)"))
            continue
        sh = shares_outstanding(facts, cik, asof) or MANUAL_SHARES.get(cik)
        if sh is None:
            dropped.append((sym, "no recent shares outstanding"))
            continue
        rows.append({"ticker": sym, "cik": cik, "company": title, "shares_outstanding": sh[0],
                     "shares_source": sh[1], "shares_asof": sh[2]})
    px = prices([r["ticker"] for r in rows], asof)
    for r in rows:
        r["close"] = px.get(r["ticker"])
        if r["close"] is None:
            dropped.append((r["ticker"], "no close on asof"))
    df = pd.DataFrame([r for r in rows if r["close"] is not None])
    df["market_cap"] = df["shares_outstanding"] * df["close"]
    df = df.sort_values(["market_cap", "ticker"], ascending=[False, True]).head(n).reset_index(drop=True)
    df.insert(0, "rank", range(first_rank, first_rank + len(df)))
    for sym, why in dropped:
        log(f"[top100] dropped {sym}: {why}")
    return df[COLUMNS]


def write_snapshot(df: pd.DataFrame, path: Path, asof: date, n_candidates: int, built: datetime,
                   excluded: str | None = None) -> None:
    excluded = f"research/universe/{Path(excluded).name}" if excluded else None
    what = (f"Next-{len(df)} (ranks {int(df['rank'].min())}-{int(df['rank'].max())}, excluding every CIK of {excluded})"
            if excluded else f"Top-{len(df)}")
    cmd = f" --n {len(df)} --exclude {excluded}" if excluded else ""
    head = [f"# {what} US-listed common stocks by market cap at the {asof} close (domestic SEC filers)",
            f"# Built {built.strftime('%Y-%m-%dT%H:%MZ')} by python -m alpha_bot.data.top100 --asof {asof}{cmd}",
            f"# Sources: SEC company_tickers.json (first {n_candidates} CIKs), SEC XBRL company facts (shares), "
            "Alpaca raw daily close (price)",
            "# Use: decisions dated on/after the asof date only; refresh quarterly as a new file "
            "(research/prereg/forward_ai_analyst_2026-11.md §4.1)"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(head) + "\n" + df.to_csv(index=False, float_format="%.6g"))


def read_snapshot(path: Path | str) -> pd.DataFrame:
    df = pd.read_csv(path, comment="#")
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f"{path}: missing columns {sorted(missing)}")
    return df


def snapshot_date(path: Path | str) -> date:
    """Date in the file name ``top100_us_<YYYY-MM-DD>.csv``."""
    return date.fromisoformat(Path(path).stem.rsplit("_", 1)[-1])


def snapshots(directory: Path | str = UNIVERSE_DIR, prefix: str = "top100_us") -> list[Path]:
    return sorted(Path(directory).glob(f"{prefix}_*.csv"), key=snapshot_date)


def pairing_problems(directory: Path | str = UNIVERSE_DIR, top: str = "top100_us",
                     nxt: str = "next400_us") -> list[str]:
    """Every way the committed top-100 / next-400 snapshots break v2 prereg §4.1's pairing (empty = paired): each
    date has both files; the next-400 header names ``--exclude research/universe/<top100 of the same date>``; the
    two share no CIK; next-400 ranks continue right after the top-100's (101, 102, ...)."""
    d = Path(directory)
    tops = {snapshot_date(p): p for p in snapshots(d, top)}
    nexts = {snapshot_date(p): p for p in snapshots(d, nxt)}
    out = [f"{tops[k].name}: no {nxt}_{k}.csv (refresh both files together)" for k in sorted(set(tops) - set(nexts))]
    out += [f"{nexts[k].name}: no {top}_{k}.csv it could exclude" for k in sorted(set(nexts) - set(tops))]
    for k in sorted(set(tops) & set(nexts)):
        t, n = read_snapshot(tops[k]), read_snapshot(nexts[k])
        want = f"--exclude research/universe/{tops[k].name}"
        if want not in nexts[k].read_text().split("\n", 2)[1]:
            out.append(f"{nexts[k].name}: header does not record {want}")
        both = sorted(set(t["cik"]) & set(n["cik"]))
        if both:
            out.append(f"{nexts[k].name}: {len(both)} CIK(s) also in {tops[k].name}: {both[:5]}")
        if list(n["rank"]) != list(range(len(t) + 1, len(t) + 1 + len(n))):
            out.append(f"{nexts[k].name}: ranks are not {len(t) + 1}..{len(t) + len(n)}")
    return out


def cap_order_warnings(top: pd.DataFrame, nxt: pd.DataFrame) -> list[str]:
    """Next-N names whose market cap beats the top-100's smallest: either a candidate past the top-100 build's
    ``--candidates`` window or a share-count unit error (e.g. ordinary shares × an ADS price). Informational only."""
    floor = float(top["market_cap"].min())
    big = nxt[nxt["market_cap"] > floor]
    return [f"{r.ticker} (rank {r.rank}): ${r.market_cap / 1e9:,.0f}B > top-100 floor ${floor / 1e9:,.0f}B"
            for r in big.itertuples()]


def build_pair(tickers_json: dict, facts_of: Callable[[int], dict], prices: PriceFn, asof: date,
               directory: Path | str = UNIVERSE_DIR, candidates_top: int = 220, candidates_next: int = 1300,
               n_next: int = 400, built: datetime | None = None, log=print) -> tuple[Path, Path]:
    """Write ``top100_us_<asof>.csv`` and the paired ``next<n_next>_us_<asof>.csv`` (excluding every CIK of the
    former, ranks numbered after it) from the same inputs in one run (v2 prereg §4.1)."""
    d = Path(directory)
    built = built or datetime.now(UTC)
    top_path, next_path = d / f"top100_us_{asof}.csv", d / f"next{n_next}_us_{asof}.csv"
    top = build(candidates(tickers_json, candidates_top), facts_of, prices, asof, 100, log=log)
    write_snapshot(top, top_path, asof, candidates_top, built)
    nxt = build(candidates(tickers_json, candidates_next), facts_of, prices, asof, n_next, log=log,
                exclude=top["cik"], first_rank=len(top) + 1)
    write_snapshot(nxt, next_path, asof, candidates_next, built, excluded=str(top_path))
    for w in cap_order_warnings(top, nxt):
        log(f"[top100] WARNING {next_path.name}: {w}")
    return top_path, next_path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--asof", help="close date YYYY-MM-DD (a trading session)")
    p.add_argument("--candidates", type=int, default=220)
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--out", default=None)
    p.add_argument("--cache-dir", default="data/cache/edgar")
    p.add_argument("--exclude", default=None, help="snapshot CSV whose CIKs are left out (next-N universe)")
    p.add_argument("--next-candidates", type=int, default=1300, help="candidate CIKs for the paired next-400")
    p.add_argument("--top-only", action="store_true", help="write the top-100 alone (breaks §4.1 pairing)")
    p.add_argument("--check", action="store_true", help="exit 1 if the committed snapshots are unpaired")
    a = p.parse_args(argv)
    if a.check:
        probs = pairing_problems()
        for m in probs:
            print(f"[top100] UNPAIRED {m}")
        print(f"[top100] {'pairing FAILED' if probs else 'pairing ok'}: {len(snapshots())} top-100 snapshot(s)")
        return 1 if probs else 0
    if not a.asof:
        p.error("--asof is required (or --check)")
    asof = date.fromisoformat(a.asof)
    import os

    import dotenv

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    from alpha_bot.config import load_settings
    from alpha_bot.data.live import AlpacaLiveData

    c = EdgarClient(cache_dir=a.cache_dir, max_rps=5.0)
    tickers = json.loads(c.cached(TICKERS_URL, "company_tickers.json", 1).read_text())

    def facts_of(cik: int) -> dict:
        import requests

        try:
            return json.loads(c.cached(FACTS_URL.format(cik=cik), f"companyfacts/CIK{cik:010d}.json", 3).read_text())
        except requests.HTTPError as e:      # new registrants have no company facts yet (404)
            print(f"[top100] CIK {cik}: no company facts ({e.response.status_code if e.response else e})")
            return {}

    data = AlpacaLiveData(load_settings(), cache_dir="data/cache/live", log=None)

    def prices(symbols: list[str], d: date) -> dict[str, float]:
        bars = data.daily_bars(symbols, d, d, "raw")
        return {s: float(df.loc[pd.Timestamp(d), "close"]) for s, df in bars.items() if pd.Timestamp(d) in df.index}

    if not a.exclude and not a.top_only and a.n == 100 and a.out is None:
        tp, np_ = build_pair(tickers, facts_of, prices, asof, candidates_top=a.candidates,
                             candidates_next=a.next_candidates)
        print(f"[top100] wrote {tp} and {np_} (paired, v2 prereg §4.1)")
        return 0
    excl = read_snapshot(a.exclude) if a.exclude else None
    df = build(candidates(tickers, a.candidates), facts_of, prices, asof, a.n,
               exclude=excl["cik"] if excl is not None else (), first_rank=len(excl) + 1 if excl is not None else 1)
    name = f"next{a.n}_us_{asof}.csv" if excl is not None else f"top100_us_{asof}.csv"
    out = Path(a.out) if a.out else UNIVERSE_DIR / name
    write_snapshot(df, out, asof, a.candidates, datetime.now(UTC), excluded=a.exclude)
    print(f"[top100] wrote {len(df)} names to {out}; smallest cap ${df['market_cap'].min() / 1e9:,.0f}B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
