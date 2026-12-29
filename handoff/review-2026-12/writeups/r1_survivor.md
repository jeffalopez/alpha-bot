# Round 1: stock selection, universes, point-in-time fundamentals (reviewer `survivor`)

Code read at 4f377f84. No strategy backtest was run, nothing from 2023+ was tested historically, no orders, no commits.
Scripts: `round1/survivor/` (run with `PYTHONPATH=<worktree>/src`). SEC/Alpaca are unreachable, so live cached
fundamentals could not be inspected; anything that needs them is marked "not verified".
**No P0 found.** Nothing below should stop the Dec 31 / Jan 4 rebalance.

## Findings

### 1. The AI-analyst universe files have more errors than BeOne (P1; no slot trades on them; V1/V2 ledgers and their verdicts)
`src/alpha_bot/data/top100.py` `shares_outstanding()` / `build()` -> `research/universe/*_2026-10-30.csv`.
Method: every row's share count against cap / price from an independent table (stockanalysis.com, copy of about Dec 13;
its big-100 page is an undated copy). It covered all 100 top-100 names and 331 of the next-400; the other 69 I only checked
by eye. `compare_caps.py`.

**(a) A top-7 company is missing: SpaceX (SPCX).** Prereg v1 §4.1 = "the 100 largest US-listed common stocks" that file
10-K/10-Q. It filed 10-Qs on 2026-08-04 and 2026-10-22: 8,246.5M class A + 5,334.5M class B; closed $134.72 on
2026-10-30 -> **$1.83tn, rank 6**, 3.4% of the top-100 (file total $52.1tn). It is in neither file. Likely cause
(not verified): share counts are reported per class, so `shares_outstanding()` returns None and the name is only
*logged* as dropped; that log isn't kept. **The February refresh will drop it again, and probably Anthropic (ANT,
~$2.1tn, listed 2026-11-19), without failing.** Both arms of FWD-AI-1 miss it equally, so tilt-minus-benchmark is hardly
affected; the sentence "100 largest" and the benchmark's level are.

**(b) 10-K/10-Q filers missing from the next-400** (cutoff $17.6bn; mid-Dec caps): BAM $82bn, IMO $54bn (472.0M shares; slot6
itself holds it), ARES $43bn, HSY $36bn, FWONK $28bn, STZ $24bn. BAM's 10-K/10-Qs are confirmed; the others by knowledge.
Possibly also VYLR, TKO, CHTR, TRI, VIK, AU (filer status or Oct 30 cap not checked). ARM is rightly out (files 6-K).

**(c) Wrong share counts in the files:**
| Name | File | True at 2026-10-30 | Cause |
|---|---|---|---|
| MNST | 979.5M sh, $46.4bn, rank 258 | ~1,958M, **$92.7bn** (~rank 134) | count dated 07-31, 2-for-1 split 08-11, post-split price |
| VMRK | 374.9M, $23.2bn, rank 415 | 774.8M (10-Q cover), **$48.0bn** | count dated 07-24, AvalonBay stock merger closed 08-17 |
| MLM | 60.1M, $32.5bn | ~71M, ~$38bn | stock issued for Lhoist, closed 08-21 |
| PCG | 2,680M, $35.3bn | 2,202M, $29.0bn | cover count includes 477.7M shares held by its own utility |
| V | 1,704M, $705bn | 1,898M diluted as-converted, $785bn | manual entry says B/C "~4%" omitted; it is **11%** |
| MDLN, CVNA | 861M, 740M | ~1,310M, ~1,116M incl. class B/LLC units | "diluted = all classes as converted" (docstring) is false for Up-C companies |

Effect of (c) on `next400_capweight`: about 0.1 pp of weight per name, small next to ONC's known 10%.
Fix (builder only, next snapshot): multiply the count by splits between `shares_asof` and `asof`; add manual entries or a
per-class sum; **fail, don't log, when any of the first ~300 SEC tickers that files 10-Qs is dropped**; print names whose
count predates a stock merger; correct the V note. Existing snapshot is frozen: auditor note like ONC's.
Trading behaviour: none. Confidence: high for SPCX, MNST, VMRK, PCG, V; high that (b) are absent, medium on why.

### 2. Net issuance gives a false "huge buyback" after a spin-off (P1, live signal of slot3 and slot6; wrong now for HON and DD)
`src/alpha_bot/data/stock_inputs.py` `split_ratio()` + `fundamental_signal_panels()`. The split is inferred from the
raw/adjusted price ratio over ~12 months. Alpaca's "all" adjustment also contains spin-offs, so:
- **reverse split + spin-off in the window** -> ratio isn't clean -> treated as "no split":
  HON (1-for-2 on 2026-06-29 with the Aerospace spin; ~634M -> ~317M): true about 0.00, code **+0.693**.
  DD (Qnity spin Nov 2025, 1-for-3 on 2026-06-24; 405M -> 135M): true +0.03, code **+1.133**.
- **spin-off worth ~1/3, ~1/2, ~7/8 of the parent** -> read as a clean 1.5, 2 or 8-for-1 split: true 0.00, code **+0.405 /
  +0.693**. CTVA is in this zone: 77.65 -> 12.56 on 2026-10-01 when Vylor left; a factor near 8 would give about +2.1.
  Its real Alpaca factor is not verified.
Proof: `split_spin.py` calls the repo's function with the real share counts and *synthetic* prices / spin values.
Either way the name gets the top rank on one of slot3's three signals (one of slot6's six) for about a year. None of
HON, DD, CTVA is held today and no new share counts arrive before Dec 31, so the coming rebalance is unlikely to pick them.
DEV impact looks nil: of the logged 2016-2022 spin-offs only YUM, PNR, TGNA fall in the window, and Alpaca ignored those.
Fix: take the split from Alpaca's split feed (`split_actions`, already in `data/live.py`), prices only as fallback.
**Changes a running slot's signal** -> a dated bug-fix decision, not a silent patch. Confidence high on the logic.

### 3. TTM mixes two bases after a spin-off (P2, same slots)
`src/alpha_bot/data/edgar.py` `_ttm_at()`: FY + YTD - prior-year YTD. After a spin-off the 10-Q recasts prior-year YTD to
continuing operations; the FY number stays on the old basis, while assets are already the small company's.
`ttm_recast.py`: a parent keeping half its gross profit reads GP/assets **0.35 vs true 0.175**. HON's Q3 release shows it
live: recast 9-month sales less costs $5.78bn (2025) and $5.99bn (2026), assets $73.7bn -> $53.1bn, so its "TTM" gross
profit is still about the old full-company FY2025 figure. Cures itself at the next 10-K. Fix: require FY and prior YTD
from the same basis (e.g. blank when the later filing changed the prior YTD by > 10%). Touches the signal. Confidence high.

### 4. Slot6 holds, and freshly bought, companies already being taken over for cash (P2, design gap; one near-term event)
4 of its 100 names: **VRNS** ($49.75 cash, signed 10-15), **BRZE** ($47.50 cash, signed 10-20), CART ($65 or stock), GSAT
(capped at $90). VRNS and BRZE were bought on 2026-12-02, weeks *after* signing, with limits of $50.65 and $47.54, i.e.
**above the deal price**. At the $49.66 decision price VRNS had 0.2% of upside left and the full break risk. 12-month
momentum is what likes them; neither the live path nor the backtest excludes targets, so live = backtest here, but those
4% measure deal spreads, not the six signals. **Watch: VRNS holders approved on 12-22 and the company expects to close by
the end of 2026**, i.e. around this rebalance; the slot then needs Alpaca's cash-merger record to accept the vanished
position (it did so for PCRX on 11-20). No action needed now. Excluding targets would be a rule change (new prereg).
I checked holdings against two deal lists, one of them partial, so a small deal could be missed. None found in slot3.

### 5. Slot6's universe isn't "US common stocks", and "3 of 6 signals" really means one (P2)
- `data/universe.py` `_NOT_COMMON` filters by name, but Alpaca lists many ADRs as "Common Stock". Held now: HSBC, TTE, E, TS,
  SBLK, CGAU, AUGO, RSKD (foreign filers), **DXYZ (a closed-end fund)**, OBDC (a BDC); FMX in November. The prereg
  says "US common stocks". `share_counts.foreign_filer` exists but only TMB-I uses it.
- `insider_opp` and `activist_13d` are 0, not missing, for every mapped name, so they always count towards
  `min_signals = 3`. A company with no usable fundamentals therefore qualifies on momentum alone, and most foreign
  insiders' silence is scored as "no buying". This is written in the prereg, so it is a weakness, not a bug.
- The same filter wrongly **drops** real companies: "Invesco Ltd", "WisdomTree, Inc." and any name containing "ether"
  (`Ether` has no word boundary). Checked by calling `_is_common`. Affects DEV panels and both live slots, a few names.
Fixes change the universe -> only with a new registration. Confidence high.

### 6. The live buffer isn't the book actually held (P2)
`execution/live.py:538` sets `panels.universe = close.notna()` for *today's* 500 (or 1,500) names and
`buffered_selection` replays 15-20 months from an empty book on them. The backtest uses each month's own universe.
So the "held" names that earn the exit-rank buffer are a re-simulation, not the slot's positions. `path_and_ties.py` (synthetic,
40 seeds, 2.2%/month universe churn): 48.1 of 50 names agree; turnover rises from 6.3 to 7.3 names a month (+17%).
Small, but it adds cost and tracking noise to the "live vs backtest" comparison. Fix: seed the last step with real
holdings; changes trading, so register it. Slot6 also starts with 13D rows missing before the last 3 months.

### 7. Minor (P2)
- quality_core averages whatever signals exist (>= 2 of 3). An average of two is more extreme than of three: chance of a top-50
  place 13.4% vs 7.8% (independent signals, 40% lacking one). Tilts slot3 toward names without gross profit data.
- `ml/features.py:105` market cap = last share count x raw price with no split adjustment: wrong between a split and the
  next 10-Q, same mechanism as MNST. E1 already failed; no verdict depends on it.

## Checked and sound
- Lookahead: filings, Form 4 lag 1 day; 13D by acceptance before 16:00; staleness cut at 15 months measured from the
  decision date; restatements only once filed; memo/cache invalidation and the "dirty" re-fetch logic.
- Ranking and winsorising are across names per date (right axis); ties and NaN handled; financials blanked for GP/accruals.
- Live and backtest call the same functions for GP, accruals, issuance, insider, 13D, momentum, and rank rule.
- STMOM share counts (`round2.build_stmom_inputs`) handle splits by the volume ratio, not the price ratio, which avoids finding 2.
- Delisting: failures get a haircut, mergers exit at last price; EDGAR evidence is opt-in as documented. The documented gaps
  (Chapter 11 under the same ticker, pre-2018 list) are stated honestly in the repo.
- Ticker reuse (segments, handoffs), duplicate tickers, zero-volume filler bars, SPY dividends: handled.
- Slot3: 50 names, all US operating companies, no pending target found. No double share classes in either slot.
- The 29.9% turnover abort on 12-01 is already fixed (drift now in the history). `pytest test_smallmid test_strategy_library`: 37 pass.

## Not checked
Actual cached facts of the live names; Alpaca's real spin-off factors for HON, DD, CTVA; why each name in 1(a)/(b) was dropped.

## Main web sources (read 2026-12-29)
SpaceX: crowdfundedwealth.com (10-Q counts), heygotrade.com (close) · VMRK 10-Q (sec.gov, CIK 906107) · MNST 8-K July 2026 and
sahmcapital.com · PG&E Q2 10-Q cover · Visa Q3 FY26 release · Honeywell reverse-split page and Q3 release · DuPont release · 247wallst.com
(Corteva) · stocktitan.net deal list · surfbirdmoney.com/deals · kalkine.com (VRNS vote) · salesforce.com 2026-10-20 (BRZE) · stockanalysis.com lists
