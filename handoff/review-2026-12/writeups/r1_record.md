# Round 1: performance audit of the forward record (`record`)

Rebuilt from fills, positions, cash and broker equity in paper-reports, without the project's measuring code; then compared.
Window: close 2026-10-30 -> close 2026-12-24, 38 sessions. Scripts: `record_scripts/` (rebuild, divs, perf, decomp, attrib, history, checks).

**Bottom line.** The raw record is sound: every share count and every dollar of cash and equity reconciles, and nothing was
edited after the fact. The *adjusted* record has two real errors, both in how dividends are handled. core_growth and SB-3
losing about 7% to SPY is the strategy doing what it is designed to do, not a defect.

## Findings

### R1 (P1): the ledger misses DBC's annual distribution and an AVUV dividend; adjusted returns are too low
- Where: `monitor/paper_adjust.py:184-194` (Yahoo events are the only source); used by health.json, the weekly page, after_tax, bands.
- Yahoo's event feed never delivered DBC $0.86 (ex 12-21) or AVUV about $0.60 (ex 12-16). `notes` is empty, so nothing warns.
- Proof 1: broker equity at the prior close, minus cash + shares x the next morning's dividend-adjusted prices, equals exactly
  the missing amount: slot5 $2,744.02, slot2 $2,097.66 + $471.87, slot8 $1,455.48.
- Proof 2: a public dividend page lists DBC $0.86, ex 12-21, paid 12-28.
- Proof 3: the project's own `crosscheck.csv` flagged both days (DBC +2.96%, AVUV +0.56%, Alpaca vs Yahoo). The 12-27 weekly
  review filed the DBC one as a transient that "cleared".
- Proof 4: `build_slot` run with those dividends supplied (`checks.py`):

| Slot | Published adjusted | Corrected | Its virtual twin |
|---|---:|---:|---:|
| slot5 core_growth | -9.19% | **-8.92%** | -9.08% |
| slot8 core_portfolio | -2.55% | **-2.40%** | -2.37% |
| slot2 SB-3 (since 11-27) | -0.90% | **-0.64%** | -0.18% (see R4) |

- `research/forward_exam.py:1053` derives dividends from Alpaca's total-return / split factor, so the exam itself would catch
  these. Health and the exam would therefore disagree.
- Fix: use the exam's `dividends_per_share` as a second source, and raise a finding when the two differ.
- Touches trading: no. Confidence: high (DBC), high that AVUV went ex; its $0.60 is inferred from prices.

### R2 (P1, latent): the paper broker DOES pay some dividends, so the ledger and the exam count them twice
- Code and docs state as fact that paper never pays (`paper_adjust.py:9`, `forward_exam.py:121`, broker-alpaca-live.md row 1,
  which was left "probe pending first pay date"; nobody closed it).
- Cash rolled forward from fills shows credits that match dividends to the cent (less that day's fees):

| Slot | Cash arrived by | Amount | Match |
|---|---|---:|---|
| slot3 | 11-20 | $108.56 | FANG 92 x $1.18 (company's stated pay date 11-19) |
| slot3 | 12-04 | $123.62 | EXE 215 x $0.575 |
| slot2 | 12-04 | $51.18 | EXE 89 x $0.575 |
| slot6 | 11-25 | $50.91 | CAKE $25.80 + VRSN $25.11 |
| slot2 | 11-20 | $51.00 | probably DHI 102 x $0.50 (rate not checked) |

- Not every dividend is paid: BIL (ex 12-01), KR, MGY and JBHT never arrived. The rule is unknown.
- Today's error is small: slot3 +2.3 bp, slot6 +0.5 bp. **None of the four exam slots (1, 5, 8, 9) has been hit yet.**
- The exposure is not small: SPY's $2.337 is still to be paid, probably late January. If paper pays it, slot9 is overstated by about 31 bp and
  the others by 8-19 bp. The exam's raw-paper-vs-simulator gap (A2 limit +-0.50%) would take the same jump.
- Fix: every evening, roll cash forward (previous cash + fills - fees); match any credit to an accrued dividend and net it.
  Decide the exam's reading now, before a result is seen; it needs an auditor note, because the prereg says "never receive".
- Touches trading: no. Confidence: high that credits happen; medium on SPY.

### R3 (P2): paper already charges the regulatory fees the ledger subtracts again
- Cash shortfall vs ledger fees: slot8 $11.46 / $11.46, slot1 $1.48 / $1.47, slot5 $26.39 / $26.34, slot2 $24.08 / $24.37.
- Effect at most 0.3 bp so far; the "live fees" line is false. Fix: drop the second subtraction.

### R4 (P2): two window conventions make books look worse against SPY than they were
- **Entry night.** Returns start at the 10-30 close, but every book was in cash until 11-02. SPY gapped +0.49% that night, and
  the accounts bought about 45 minutes after the open, 29 bp higher. The plain-SPY control is therefore -0.73% "vs SPY".
  From the 11-02 close it is +0.02% (daily tracking 95% range +-0.36%). Starting there shrinks the gap to SPY by 0.3-0.5 pp for slots 1, 3 and 8 and 1.9 pp for slot5; slot2,
  which bought a day later, looks 0.5 pp worse. `vs_control` is the honest column; the exam already starts at the first fill day's close.
- **Flagship switch.** slot2's SB-3 record starts at the 11-27 close, when it still held 76 momentum stocks; they were sold
  through 12-01. The old record is not mixed in (separate state file), but the hand-over is: slot2 -0.64% vs its virtual twin
  -0.18%. From the 12-01 close they agree (-0.26% vs -0.32%). Start the flagship's clock at the 12-01 or 12-02 close.

### R5 (P2): the weekly ranking mixes two bases
- `monitor/combined.py:384`: paper rows are raw return minus SPY *price* return; virtual rows are total return minus SPY total
  return; both are sorted in one table. slot8 shows -0.98% vs SPY; on total return it is -0.67%, level with its virtual twin
  (-0.64%). A footnote says so, but the order is still wrong. T-bill-heavy books suffer most. Fix: rank on `adjusted_return`.

### R6 (P2): the "within our 5-cent target" line covers 4% of the money
- `execution/telemetry.py:514`: slot5 reports 2.7 bp and `a4_ok: true` from 28 opening fills worth $140k. The 44 post-open fills
  worth $3.39M (96%) cost 13.1 bp vs the open and are left out of the line. The exam's A4 does use all of them.
  (The 12-28 benchmark change explains the 13 bp; it doesn't make the line complete.)

## The rebuilt record (dividends corrected, double counts removed)

TR = time-weighted total return. SPY total return over the same days **-1.73%** (dividend included), worst fall -10.2%.
Alpha = beta-adjusted, over the whole window, 95% range (HC3). Traded = dollars traded / starting equity.

| Slot | TR | vs SPY | vs control | Beta | Alpha [95%] | Worst fall | Traded | Cost vs open | Avg cash |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| 1 B1 | -2.45% | -0.72% | +0.01% | 0.72 | -1.3% [-4.9, +2.3] | -8.0% | 2.35x | +1.1 bp | 1.0% |
| 2 (both strategies) | -2.62% | -0.89% | -0.16% | 0.69 | -1.5% [-9.7, +6.7] | -10.1% | 3.31x | -1.1 bp | 3.9% |
| 3 quality | -3.20% | -1.47% | -0.74% | 0.77 | -1.9% [-12.2, +8.5] | -10.9% | 1.27x | -35.5 bp | 2.6% |
| 5 core_growth | -8.91% | -7.18% | -6.45% | 1.11 | -7.2% [-20.2, +5.9] | -15.2% | 3.53x | +12.7 bp | 1.3% |
| 6 small/mid | -0.95% | +0.78% | +1.51% | 0.73 | +0.3% [-8.2, +8.8] | -8.6% | 1.33x | -12.5 bp | 3.3% |
| 8 core | -2.40% | -0.67% | +0.06% | 0.45 | -1.8% [-5.0, +1.5] | -5.8% | 2.08x | +8.5 bp | 1.1% |
| 9 control | -2.46% | -0.73% | - | 0.99 | -0.8% [-2.3, +0.8] | -10.0% | 0.98x | +29.1 bp | 1.7% |

slot2 split: old momentum book to 11-27 -1.99% vs SPY -3.63%; SB-3 from the 12-01 close -0.26% vs SPY +0.49%.
Labs (own equity marks, not close-to-close with SPY): slot4 +3.9%, slot7 -0.6% from 11-02.
Virtual books: my returns equal the published ones; all are in `perf.py` output. Every account's alpha range includes zero.
Of the virtual books only fwd0_scv_avuv's does not (upper end just under 0), which is what 40 looks would give by chance.

## Why core_growth and SB-3 trail SPY by about 7%

core_growth (virtual twin; slot5 is the same within 0.2 pp):

| Phase | Equity exposure | Book | SPY | Gap |
|---|---:|---:|---:|---:|
| Entry day (10-30 -> 11-02) | 0 overnight, then 2.1x | -2.0% | -0.5% | -1.5 |
| To 11-05, incl. SPY's -4.4% day | 2.1x | -5.7% | -2.5% | -3.2 |
| 11-05 -> 11-20 low | 1.3x average | -7.8% | -5.9% | -1.9 |
| 11-20 -> 12-01 rebound | 0.85x | +6.7% | +7.1% | -0.4 |
| 12-01 -> 12-24 | 0.5x | 0.0% | +0.5% | -0.5 |

- By holding (slot5, share of starting equity): UPRO -6.45%, DBC -1.57% (-1.30% with its distribution), EFO -0.69%, SPY -0.63%.
- By decision, from the 11-02 close: average exposure x SPY explains -0.7%; *changing* the exposure cost -3.7%. It was 2.1x
  into the fall and 0.5-0.85x in the recovery: a volatility-target whipsaw.
- SB-3: same pattern, less leverage. Its extra loss is 11-05 -> 11-20: book -11.0%, of which stocks explain about -4.3%. The
  rest is mostly its 0.4-0.5x gold position (GLD + UGL). I infer that from the weights and from GDE, a gold + stocks fund, at -9.3%.
- **Defect? No sign of one.** slot5's weights equal the virtual twin's at every decision; trades follow each decision by one session; SB-3's
  account and twin agree to 0.06 pp after the switch; B1's first cut is the size a ~63-day window gives after that -4.4% day.
  I could not recompute the volatility estimate itself (no price history here). The project's own 21-day bands put slot5's excess at p24: ordinary.
- What it does show: slot5 already breaks "falls no deeper than SPY's" (-15.2% vs -10.2%). 38 days prove nothing on return.

## Checked and found sound
- **Positions, cash, equity:** all 638 stock-slot fills agree in three separate records. Shares from fills = broker shares on every report
  day. Cash rolls to the cent apart from R2, R3 and one merger (PCRX, 269 x $36.50, 11-20). The gaps between
  cash + shares x price and broker equity match dividends to within about $20, except slot6 on 11-24 (Yahoo $222 higher than
  Alpaca: TS, E; 2 bp). slot2's small November gaps ($21-205) look the same but its old ledger is gone, so I could not match them.
- **Edits:** I read every version of every record file. No stock-slot equity row was ever changed or removed. Only 12-10 (seven slots)
  and 11-30 (slots 3 and 6) were added late, on 12-21. I checked 12-10 on slot9: within $5 of shares x price + cash.
- **Virtual ledgers** are recomputed daily; restatements stay under 3 bp. SPY was rescaled once, on 12-18, for its dividend: correct.
- **Missing sessions:** 12-11 had no in-window run on any stock slot; on 12-01 slot6 had none and slot3 aborted. 12-16 traded; 12-17 and 12-18 were held with nothing due.
- **Alignment:** correlation with SPY is 0.86-1.00 same-day and -0.22 to +0.17 one day either side: no shift.
- **SPY total return:** -1.73% is right (755.72 -> 740.23, plus $2.337 ex 12-18). A report's price for the day before an ex-date is
  already dividend-adjusted; that is not an error.
- **Code read, no error found:** equity_log.py, verdict.py, reports/metrics.py. after_tax.py: slot5's tax recomputed by hand to within
  $30 of $36,113 (it inherits R1).

## Not done
- slot6's 11-30 row was not re-priced (its 12-01 run left no positions). The labs' fills were not re-audited.
- Whether paper pays DBC (pay date 12-28) will show in the 12-29 morning cash: a free test of R2.
