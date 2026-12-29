# Intraday: auction fills, overnight drift, flow effects (literature)

> **Last reviewed:** 2026-12-27 (12-27 scout: 3FPS expiry spike, 23/5 launched, Alpaca auction TIFs, auction costs, fill months 1–2; 11-30 bar aggregation) · **Re-verify by:** 2027-01-31 (Alpaca order rules; 23/5 launch status); academic findings yearly
> **Grade summary:** B mostly; audit: ~~the overnight drift has about vanished since 2021 (by its authors' account)~~ ✎ 2026-12-29: its 2–3 a.m. ET hour has; the full close→open gap since 2021 isn't reported (item 2)
> **Related slots:** slot4 and slot7 day-trade labs
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Intraday round 2: auction fills, overnight drift, and flow effects".

## Intraday round 2: auction fills, overnight drift, and flow effects

**Researched:** 2026-10-31 (fresh web search, full text of Baltussen-Da-Soebhag 2025) · **Audit 2026-11-01**
(primary papers, NY Fed, exchange/Alpaca docs; ✎ = corrected, [A/B/C] = grade; details in
`research/audit/2026-11_literature_intraday_altdata_audit.md`) · **Re-verify by:** 2027-01-31 for Alpaca
order rules; academic findings yearly. **Audit headline: ~~the overnight drift behind R2I-2 and the labs has
≈ vanished since 2021 by its authors' own account~~ ✎ 2026-12-29: the 2–3 a.m. ET hour of the overnight drift has faded to
≈ 0 (2021–25, its authors); they don't report the close→open return our trades earn (item 2); Lou-Polk-Skouras was
mis-cited (item 3).**

**Question:** round 1 found intraday edges of ≈ 5–8 bp against ≈ 5 bp costs. Are there
intraday-style edges > 10 bp a trade, or with very low turnover, that still work after 2015?
Can we trade more cheaply? Ranked by usefulness to this bot:

1. **Auction orders are the main cost lever.** [A, Alpaca docs]
   - Alpaca `time_in_force="opg"` / `"cls"` route to the primary exchange's auction. OPG is rejected
     09:28–19:00 ET, CLS 15:50–19:00; whole shares only. Exchange cutoffs are later (Arca MOC to 15:59,
     Nasdaq 15:55), so Alpaca's 15:50 binds.
   - No spread is crossed; SEC fee on sells ✎ ≈ 0.21 bp (FY2026 $20.60/M; was 0.28); impact ≈ 0 at $100k.
     ✎ **But the auction price isn't free:** closing prices deviate from the midquote and revert overnight
     (item 11) [A], and ETF close→open returns are inflated by more than 6%/yr by imbalances and wide
     overnight spreads (Lachance, JFM 2021) [A]. Daily-bar overnight returns overstate what auction
     orders capture; our 1 bp/side base is optimistic.
   - **Caveat: Alpaca *paper* fills OPG/CLS like market orders** at the bid/ask, not the auction price
     (✎ forum reports only [B]; the paper docs are silent on auctions).
   - Our check: the SIP daily `open` matches the first minute's open within 0.2 bp, and the
     daily `close` is the official close. Daily bars can therefore price auction fills.
2. **Overnight drift, conditional (Boyarchenko-Larsen-Whelan 2023, RFS)** [A in sample, **C today**].
   - Close → open earns more than half the E-mini S&P return (✎ 1998–2020, 3.6% of 5.9%/yr), mostly
     at 2–3 a.m. ET (European open; also Bondarenko-Muravyev, JFQA 2023 [A]).
   - Concentrated after end-of-day sell-offs, ✎ measured as *signed futures volume* 15:15–16:15 (not a
     price return): ✎ ≈ +17%/yr overnight (not "+20%"); after buy imbalances the reversal is ✎ "much
     more modest" (not negative). It scales with VIX (≈ 0 at VIX 12).
   - Mechanism: dealers who absorbed the selling are paid for holding inventory overnight.
   - ✎ **Decay:** BLW, "The Disappearing Overnight Drift" (NY Fed, 2026-07-01): 2021–2025 the 2–3 a.m.
     return ≈ 0 in ES, NQ and YM; closing-imbalance dispersion fell 6.5% → 2.9% and the link "much
     narrower". The NightShares overnight ETFs (NSPY/NIWM) closed after 14 months.
   - ✎ **2026-12-29, scope of that decay** (post and SR917 re-read): the post covers the 2–3 a.m. window only ("appears to
     have faded") and gives **no 2021–25 close→open return**. In 1998–2020 that hour (3.7%/yr) equalled the whole
     overnight return (16:15–9:30: 3.6%/yr) in the futures, so a smaller gap since is plausible, not shown. Our own
     close→open legs after 1 bp/side ([results-intraday](results-intraday.md), DEV): SPY +11.8% (2021), −17.5% (2022);
     after a sell-off, QQQ +12.2%, +4.7%. Read "≈ vanished" elsewhere in these files as "2–3 a.m. part ≈ 0; full gap unknown".
   - Tradable with one CLS buy and one OPG sell. → **R2I-2** (our SPY/QQQ 15:00 → 15:50 return is a
     price *proxy* for BLW's volume signal; its DEV edge leaned on 2020).
3. **Unconditional overnight ("night trading")** (Cliff-Cooper-Gulen 2008 [B]; Lou-Polk-Skouras
   JFE 2019 [A]; Knuteson, self-published [C]).
   - Cliff-Cooper-Gulen (1993–2006): overnight beat daytime in all 14 ETFs studied.
   - ✎ **Lou-Polk-Skouras don't say the market's intraday return is ≈ 0.** Their result is
     cross-sectional (momentum earns overnight, other anomalies intraday); with an opening VWAP ≈ 40%
     of the equity premium is intraday, and "all overnight" is partly an ETF-open artefact.
   - ✎ No paper documents a Treasury overnight drift (Hendershott-Livdan-Rösch, JFE 2020 [A]: beta is
     priced overnight only).
   - Alpha Architect (SPY 1993–2020): the edge holds gross and net in sample but is
     statistically weak, and smaller after 2000.
   - Pays 2 sides every day. → **R2I-1** (the baseline for R2I-2).
4. **Calendar rebalancing flows (Harvey-Mazzoleni-Melone 2025)** [B].
   - About $20T follows fixed stock/bond targets. When stocks are overweight, equity returns are about
     **−17 bp** (bonds +3 bp), ✎ resolving within ≈ two weeks (EDHEC 2026 slides; "next day" not
     confirmed). Strongest in the last week of the month.
   - Long-only reading: own SPY into month-end only when stocks lagged bonds month-to-date. → **R2I-3.**
5. **Turn of the month.**
   - Long-run evidence (1980–2024 rule: buy the close of T−1, sell the close of day 3)
     persists. Post-ETF work finds it concentrated in the first day of the month. [B]
   - Only 24 sides a year, so it's cost-insensitive. → **R2I-4.**
6. **Cross-sectional end-of-day reversal (Baltussen-Da-Soebhag 2025)** [A].
   - ~~Stocks that fell from the open to 15:30 rebound in the last 30 minutes: **3.78 bp/day**
     VW L-S (t 10.7; 1993–2019); ✎ 3.41 bp is a six-factor alpha in the top size quintile.~~
     ✎ 2026-12-29 ([current version](https://academicweb.nd.edu/~zda/EOD.pdf)): the signal is the return from the **prior close to
     15:00**; positions run 15:30 → close. **3.55 bp/day** VW L-S (t 11.05; 1993–2024), 3.43 six-factor alpha, 3.21 in the
     largest quintile; driven by the losers (they bounce); no decay reported.
   - ✎ The authors: "might not be exploitable by many investors after transaction costs". ❌
7. **Leveraged-ETF and gamma end-of-day flows.**
   - LETF rebalancing explains about ⅓ of late-day volatility (2006–2011, Rodier et al.); Barbon et al.:
     the sign is set by dealer gamma (paid OptionMetrics data). Market-level intraday momentum
     (✎ Gao-Han-Li-Zhou JFE 2018, SPY 1993–2013 [A]; Baltussen-Da-Lammers-Martens JFE 2021, gamma-driven
     [A]) has no peer-reviewed post-2013 test; our round 1 found ≈ 0 net. ❌
8. **Pre-FOMC drift:** it disappeared after 2015 (Kurov-Wolfe-Gilbert 2021, FRL) [B]. ❌
9. **Opening-gap fade / gap fill:** there are only blog base rates. ❌
10. **ORB / Zarattini follow-ups:** no spread, no slippage, 4× leverage; an independent 2015–2026
    replication on five indices nets ≈ 0. ❌
11. **Closing-auction price pressure reverses overnight** (Bogousslavsky-Muravyev, ✎ "Who trades at the
    close?", JFM 66, 2023; stocks 2010–2018) [A]. Deviations from the midquote revert half soon after
    the close and fully overnight. It supports the R2I-2 mechanism and warns that buying in the close
    auction on heavy-buy days pays that pressure.
12. ✎ **Month-end Treasury returns** (Hartley-Schwarz, Wharton WP 2019, 1990–2018) [B]: Treasuries earn
    their excess return in the last few days of the month (≈ 20–25 bp/month at 10y) from index-extension
    rebalancing; post-2018 evidence is blog-level. Needs a multi-night hold with a CLS exit
    (draft `research/prereg/draft_20261101_tlt_month_end.md`).

**What it means for the bot:** auction fills plus ≤ 1 round trip a day (or monthly) is the
only way intraday-style ideas clear costs. **Tested as R2I-1 … R2I-5. Nothing graduated**
([results](results-intraday.md#intraday-round-2-r2i-1--r2i-5--exploration-trials-2026-10-31)). ✎ **Audit: all six slot4/slot7
lab sleeves grade C as edges** (decayed conditional drift; an unconditional drift partly due to the ETF
open; no primary support for `r_spy`, `o_iwm`, `o_tlt`). They stay useful as auction-fill meters and decay
monitors, the labs' stated purpose.

Sources: [Baltussen-Da-Soebhag EOD reversal](https://academicweb.nd.edu/~zda/EOD.pdf) ·
[Barbon et al. LETF/options flows](https://papers.ssrn.com/abstract=3925725) ·
[LETF end-of-day (CXO)](https://www.cxoadvisory.com/?p=22247) ·
[BLW: The Disappearing Overnight Drift (2026)](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) ·
[BLW staff report](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf) ·
[Lou-Polk-Skouras](https://personal.lse.ac.uk/polk/research/TugOfWar.pdf) ·
[Lachance JFM 2021](https://ideas.repec.org/a/eee/finmar/v52y2021ics138641812030032x.html) ·
[Overnight costs (Alpha Architect)](https://alphaarchitect.com/trading-costs-wipe-out-the-overnight-return-anomaly/) ·
[Harvey et al. slides (EDHEC)](https://www.edhec.edu/sites/default/files/2026-03/slides_EDHEC_Michele%20Mazzoleni%20%281%29.pdf) ·
[TOM 1980–2024](https://www.etftrends.com/etf-strategist-channel/turn-month-effect/) ·
[Pre-FOMC drift disappearing](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) ·
[ORB replication](https://www.mql5.com/en/blogs/post/776235) ·
[Bogousslavsky-Muravyev (JFM)](https://ideas.repec.org/a/eee/finmar/v66y2023ics1386418123000502.html) ·
[Hartley-Schwarz](https://rodneywhitecenter.wharton.upenn.edu/wp-content/uploads/2019/12/17-19.Schwarz.pdf) ·
[Alpaca OPG/CLS rules](https://docs.alpaca.markets/docs/orders-at-alpaca) ·
[Alpaca paper OPG/CLS fills](https://forum.alpaca.markets/t/accurate-opg-and-cls-prices-for-paper-trading/3762)

## Turn of the month: long-history and international evidence (queue refill, 2026-11-02)

**Researched:** 2026-11-02 by a research agent (fresh search; only the abstract and the FAJ/Purdue listing pages were
readable, so the grade is **C** by the abstract-only rule) · for queue entry `tom-oos`.

- **McConnell & Xu, "Equity Returns at the Turn of the Month", *FAJ* 64(2): 49–64 (2008)** [C, abstract]: TOM =
  last trading day of the month through the 3rd trading day of the next (4 days). CRSP 1926–2005: the average daily
  value-weighted (equal-weighted) US return over the TOM is 0.15% (0.22%); **all of the US excess market return
  1987–2005 (and 1897–2005) came in the TOM window**, the other days earned ≈ 0. 1987–2005 is out of sample for
  Lakonishok & Smidt (1988, DJIA 1897–1986). Present in **31 of 35 countries**, all size groups; not explained by
  volume or fund flows. [Purdue CIBER WP 43](https://docs.lib.purdue.edu/ciberwp/43),
  [RePEc](https://ideas.repec.org/a/taf/ufajxx/v64y2008i2p49-64.html).
- Seen by us: R2I-4 (SPY, auction fills, DEV 2016–2022, +2.7%/yr, Sharpe 0.38, mostly 2020) → [results-intraday](results-intraday.md).
- **For the bot:** an honest out-of-sample test for us is pre-2016 US (Ken French daily, 1928–1992; PRE_DEV 1993–2015)
  and the 7 country ETFs 2000–2022 (mostly after McConnell-Xu's 2005 end). Costs matter: 24 sides/yr at 10 bps ≈ 2.4%/yr
  against a ≈ 7%/yr gross TOM premium. Risk-adjusted claim only (≈ 25% of days invested) → `research/prereg/draft_20261102_tom-oos.md`.

## Weekly research scout 2026-11-29 (focus: day trading / auctions / fill realism)

**Researched:** 2026-11-29 (catch-up run; fresh search, nothing on these topics in RESEARCH.md before). No trials run.

1. **23/5 US equity trading starts Sun 2026-12-06 (target, pending SIP readiness)** [A for dates/rules: Nasdaq trader
   notice DN2026-8; SEC approval of Nasdaq's night session 2026-04-10; session rules as summarised by Databento, B].
   - Venues at launch: Nasdaq, NYSE Arca, Cboe EDGX, MEMX, 24X; night session 21:00–04:00 ET. If the SIPs miss the
     date, 24X alone may trade overnight from 2027-01-24.
   - **The 09:30 opening and 16:00 closing auctions are unchanged**; the official close is still set at 16:00. No
     auction opens the night session; Nasdaq rejects auction orders at night, Arca rejects MOO/LOC overnight.
   - Overnight trades print with the Form T condition: they count in consolidated volume but **do not update the
     consolidated last sale or daily high/low**; SIP assigns 21:00–24:00 trades to the *next* trade date.
   - Liquidity is thin: ≈ 0.9% of US share volume in Aug 2026 (+359% y/y), 43% of it in ten names.
   - **For the bot:** the labs' CLS→OPG legs and every daily strategy keep the same auction anchors. Two things to
     watch: (a) Alpaca's daily bars after 12-06 (a daily bar's `open` must stay the 09:30 opening print and the
     volume field may now include night trades; our fill_realism `auction_px` reads the official open/close, so it
     is safe if Alpaca keeps the Form T exclusion); (b) the overnight drift (item 2) is now partly tradable
     continuously, which more likely erodes than adds to the remaining close→open premium. No change needed now.
   - **Alpaca bar aggregation (fresh read 2026-11-30, [Alpaca market-data FAQ](https://docs.alpaca.markets/docs/market-data-faq)) [A for Alpaca's
     rules, A for our own baseline]:** bars are built from SIP trades by condition code; the trade's SIP timestamp is
     truncated to the New York day for daily bars. `T` (extended hours, which is how Form T night prints come) adds
     to daily **volume** but sets neither daily open/close nor high/low; *minute* bars do use `T` trades. `U`, `I`
     (odd lot), `Q`/`M` (official open/close markers), `H`, `C`, `N`, `R`, `V`, `W`, `7` never set the open; `Z`,
     `4`, `P`, `G` set daily high/low (open/close only as the day's first trade), which is why a daily high can sit
     above the 09:30–16:00 minute range (NVDA 2026-11-17: 46 bp, a non-minute print). So the 1-min 09:30 open is
     **not** a valid reference: its first trade is often a `T`-flagged print in the first ms of 09:30 (MSFT 11-24:
     minute 490.79 vs daily 490.13, the first `@` round lot; the Nasdaq cross, 490.17, came 1.6 s later). Rebuilt
     from the trade tape with these rules, the daily open matched exactly on 140/140 symbol-days (20 symbols,
     11-17…11-27). **For the bot:** by Alpaca's rules night prints can't move the daily open/high/low/close; the
     monitor's `daily_bar_23x5` check (`monitor/bar_guard.py`) verifies it from 12-07, with a default-off fix flag
     (`ALPHA_BOT_DAILY_OPEN_SOURCE=regular`, `data/session_bars.py`). Side effect to expect: 21:00–24:00 night
     volume lands on that *calendar* day's bar (Alpaca dates by timestamp), not the SIP's next trade date.
2. **0DTE options dampen, not amplify, intraday S&P moves** (Adams et al., "Do S&P500 Options Increase Market
   Volatility? Evidence from 0DTEs", SSRN 5641974, working paper) [C: read via Quantpedia's summary, SSRN blocked].
   Realized S&P vol ≈ 60 bp annualized lower on 0DTE days (pre-2022 Tue/Thu identification); market makers stay net
   **long** gamma on expiry days; higher net gamma predicts lower 10-minute vol, stronger E-mini order-flow reversal
   and *negative* high-frequency momentum (fades within ≈ 1 h). A Princeton thesis (2026-04) also rejects the
   gamma-feedback channel as the main driver. Related: option-*return* momentum papers (Da-Goyenko-Zhang;
   Bali-Goyal-Mörke-Weigert, CFR WP 26-02) are about option returns, out of scope (long-only stocks/ETFs).
   **For the bot:** consistent with item 7 (gamma-driven market intraday momentum) staying ❌; no reason to reopen it.
3. **Closing auctions keep growing in absolute size** [B, vendor/exchange data]: record NYSE close (3.57 bn shares,
   2026-03) and Nasdaq closing cross (Russell recon 2026-06); close share of total volume ≈ 6.6% (Liquidnet, Mar 2026)
   to 9.6% (Rosenblatt, Jun 2026); NYSE D-orders > 55% of its close. **For the bot:** depth at our size (≤ $100k
   legs) was never binding; supports item 1 (auction orders as the cost lever) for live, nothing new for paper.
4. **Our own paper fill-realism readout, month 1 (2026-11-02 → 11-27)** [A as a measurement of Alpaca *paper*,
   B as evidence about live; `reports/slot{4,7}/fill_realism.csv` on `paper-reports`, 157 filled legs]:
   - Paper OPG sells: **11 of 13 logged were partial fills** (mean fill 55%; e.g. TLT 20/253, 34/335), far above the
     documented "random partial 10% of the time" ([broker-alpaca-live](broker-alpaca-live.md)); the remainder is
     repaired by a late `day` sell ≈ 15 min after the open (71 legs, mean +14.5 bp vs the official open, sd 69 bp:
     ordinary post-open drift, not cost). Paper OPG therefore measures the simulator, as concluded for CLS.
   - Late `day`-limit entries vs the official close (72 legs, all filled): median +4.5 bp, mean +7.4 bp, p90 +37 bp
     (≈ 8 min of drift plus the spread) vs the 1 bp/side model. This is the paper venue's cost, not the live CLS cost.
   - **For the bot:** lab P&L on paper is dominated by venue artefacts; the auction cost question can only be
     answered on a live account (GO_LIVE already assumes this). The fill-realism report should keep separating
     OPG-filled and repaired quantities.

Sources: [Nasdaq trader notice DN2026-8](https://www.nasdaqtrader.com/TraderNews.aspx?id=DN2026-8) ·
[Databento: 23/5 trading in US equities](https://databento.com/blog/us-equities-overnight-trading) ·
[Markets Media: Nasdaq aims for 2026-12-06](https://www.marketsmedia.com/nasdaq-aims-to-debut-23-5-trading-on-6-december-2026/) ·
[Harvard CorpGov: NYSE Arca and Nasdaq extended trading](https://corpgov.law.harvard.edu/2026/10/21/nyse-arca-and-nasdaq-to-launch-extended-trading-what-companies-should-consider/) ·
[Quantpedia on Adams et al. 0DTE](https://quantpedia.com/do-sp500-0dtes-options-increase-market-volatility/) ·
[Princeton thesis 2026 (0DTE)](https://theses-dissertations.princeton.edu/entities/publication/61115cd1-cb09-4a8b-9230-ff488fc2a386) ·
[Bali et al. CFR WP 26-02](https://ideas.repec.org/p/zbw/cfrwps/336775.html) ·
[Rosenblatt Jun 2026 volumes](https://www.rblt.com/market-structure-reports/us-securities-volumes-june-2026) ·
[Liquidnet Q2 2026](https://www.liquidnet.com/expert-insights/iliquidity-landscape-us-edition-q2-2026-market-structure-outlook) ·
[Alpaca paper trading docs](https://docs.alpaca.markets/docs/paper-trading)

## Weekly research scout 2026-12-27 (focus: day trading / auctions / fill realism)

**Researched:** 2026-12-27 (fresh search: none of items 1–2, 5–6 was in RESEARCH.md; items 3–4 update earlier entries).
Primary sources opened for every graded item; the 3FPS paper and the Bogousslavsky-Muravyev ETF footnote were
re-read by the main session from the PDFs. No trials run. Blocked hosts: SSRN, nber.org, onlinelibrary.wiley.com,
academia.edu (403), link.springer.com (503), nasdaq.com/23-5-trading (503), axios.com (403).

1. **3rd-Friday price spike (3FPS): a.m.-settled index expiries** (Baltussen-Terstegge-Whelan, "The Derivative Payoff
   Bias", WP Sept 2024, AEA 2025; not yet in a journal) **[B: one credible study, net of costs in futures, not
   replicated, sample ends 2021]**. S&P 500 1992–2021, E-mini, NDX, DJIA. Since Feb 2003 the index's opening settlement
   value (SOQ) on 3rd Fridays exceeds Thursday's close by **18.2 bp (t 4.5)** vs ≈ 1.3–2.1 bp on other nights, then
   reverts **−16.4 bp** by Friday's close (full reversal by ≈ noon in E-mini); pre-2003 −3.3 bp (t −0.6). **Post-2011
   (Table III, 2011-09 → 2021-12): +11.7 bp (t 2.34, sd 55.8 bp)** Thu close → Fri open, −15.7 bp Fri open → close.
   Quarterly (witching) ≈ +26 / −37 bp, off-quarter ≈ +14 / −6 bp (agent read, appendix). NDX +14 bp, DJIA ≈ +12 bp.
   Long-close/short-open/flat futures strategy: 27 → **24 bp net** of spreads (t 3.9 → 3.5, Table A.4). Mechanism:
   dealers' "charm" hedging into the a.m. settlement; absent around p.m.-settled expiries. Caveats for us: the SOQ is
   built from each constituent's own opening print, not SPY's 09:30 open (basis unmeasured); DEV 2016–2022 is mostly
   inside the authors' sample (only 2022 is unseen), so a DEV test measures *implementability*, not out-of-sample
   validity; press coverage from 2023 invites decay. **For the bot:** (a) the only B-grade, auction-only idea this
   round → `research/prereg/draft_20261227_3fps_spy.md` (lab sleeve: CLS buy on the session before an a.m. expiry, OPG
   sell). Prior: likely **fails Carver's speed limit at 10 bp** (24 auction sides/yr against ≈ 0.7 pre-cost Sharpe:
   passes only at ≤ ≈ 1.5 bp/side), so its value is measurement, not return. (b) Zero-cost corollary: an index-ETF
   **buy** at the open of an a.m.-expiry Friday pays a spike that reverts by the close; a sell there gains it.
   Execution-timing check queued in ISSUES.md (no running strategy changed).
   **(b) done 2026-12-27 (draft §8 zero-trade check, own DEV data, descriptive, no trial row per draft §10;
   `scripts/measure_3fps_expiry.py`, tests `tests/test_measure_3fps.py`) [A as a measurement of our prints, B as
   evidence for the effect].** SIP daily bars 2016-01-04 → 2022-12-30, 84 a.m.-expiry sessions E (3rd Friday; Thu
   2019-04-18 and 2022-04-14 for Good Friday), vs 272 other Fridays and ≈ 1,405 other sessions. Mean bp (sd, iid t):

   | | SPY close→open | SPY open→close | QQQ close→open | QQQ open→close |
   |---|---|---|---|---|
   | E (n 84) | +4.7 (61, t 0.7) | **−15.8** (91, t −1.6) | +8.3 (68, t 1.1) | **−29.7** (114, t −2.4) |
   | other Fridays | +2.1 | +4.9 | −0.8 | +3.4 |
   | other sessions | +3.4 | +2.2 | +4.5 | +4.3 |
   | E − other Fridays (Welch t) | +2.7 (0.3) | −20.7 (−1.8) | +9.1 (1.0) | −33.0 (−2.3) |
   | E quarterly (n 28) / off-quarter (n 56) | +0.6 / +6.8 | −46.2 / −0.5 | +10.1 / +7.4 | −47.2 / −20.9 |

   E open→close by year, SPY: 2016 +3, 2017 +8, 2018 −20, 2019 +6, 2020 **−71**, 2021 −27, 2022 −9 (QQQ: −4, +4, −56,
   −19, −85, −26, −22). Reading: the **intraday reversal is there** (SPY −15.8 bp ≈ the paper's −15.7; QQQ larger),
   but noisy (SPY t −1.6) and lumpy (2020 alone, incl. the 2020-03-20 quad witching, carries much of it; quarterly
   ≫ off-quarter, as in the paper). The **overnight spike, the leg the lab sleeve would buy, is not visible in SPY's
   opening print**: +4.7 bp on E vs +3.4 on other nights (diff +1.6 bp, t 0.2), far below the SOQ's +11.7 and below
   the 10 bp/side round trip; QQQ +8.3 vs +4.5 (t 0.6). Consistent with the SOQ-vs-ETF-open basis flagged above: the
   constituents' own opening prints carry the spike, SPY's 09:30 print mostly doesn't. **Verdict for the draft: does
   not support registering the `x3f-spy` lab sleeve** (an edge of ≈ +1–4 bp over an ordinary night against ≥ 10 bp of
   costs; the speed-limit fail predicted in §7 is now the likely result even before costs); keep it unregistered,
   whatever the lab cadence. **Execution-timing corollary:** SPY ≈ −15 bp meets ISSUES' "≈ −15 bp" trigger: an
   index-ETF OPG *buy* on an a.m.-expiry session pays ≈ 15–30 bp vs that day's close on average (mostly quarterly
   months), so deferring such buys (or using CLS that day) is a reasonable no-signal execution rule; the decision
   and any config change belong to the main session (not made here).
2. **Index-inclusion effect is gone for S&P 500 changes** (Greenwood-Sammon, "The Disappearing Index Effect", JF 80(2)
   2025; DASH copy read) **[A for "gone"; B for any Russell residual]**: S&P 500 addition abnormal return 7.4% (1990s)
   → < 1% (2010–2020, n.s.), effective-day ≈ 0; deletions ≈ 0. Russell direct additions still gross-positive (R2000
   8.3% → 3.1%, n.s. decline), multi-week window, small caps. **For the bot:** nothing auction-tradable; closed.
3. **Overnight (close→open) ETF premium after costs, 2026 studies** [B each]: Salotra et al., *Risks* 14(4):84 (2026;
   SPY + 9 sector SPDRs 1999–2025, CRSP): static overnight beats buy-and-hold gross in 8/10, but at 1 bp/trade B&H wins
   in 7/10 and at 2 bp overnight loses in all 10. Wu-Pinsky, *Commodities* 5(4):26 (2026; 9 commodity ETFs 2007–2025):
   Hansen SPA rejects in 0 of 27 fund-cost families (min p 0.107). Glasserman et al. (arXiv 2507.04481, S&P 500 stocks,
   OOS 2011–2022): overnight − intraday 2.75 bp/day gross, explained by news topics; "not a viable trading strategy".
   BLW: no new staff-report revision; the 2026-07 post attributes the decay to compressed closing-imbalance dispersion
   and expects the drift back if it widens. **For the bot:** conclusion 13 unchanged (thin; ✎ 12-29: "≈ vanished" holds for the 2–3 a.m. hour only); `l2_qqq`,
   `o_iwm`, `o_tlt` stay meters, not edges.
4. **23/5 launched on schedule, Sun 2026-12-06 21:00 ET** [A: UTP Vendor Alert 2026-33, Cboe notice C2026110602,
   Alpaca 23/5 FAQ (upd. 12-02) and blog 12-03; B: BMLL and Massive tape studies]. Regular-session behaviour,
   auctions and official open/close unchanged; UTP SIP FAQ Q10: trades outside 09:30–16:00 "are not Last Sale
   eligible" but count in volume. Night liquidity ≈ $8–9 bn/night (≈ 0.6–1.0% of dollar volume), mostly ATSs; median
   night spreads ≈ 6–24 bp (BMLL first night), 8.6–12.4 bp top-15 names (Massive). Alpaca: "no API, workflow, field,
   or TIF changes"; overnight orders limit-only DAY/GTC 20:00–04:00. **Own check:** `bar_guard.csv` (slots 1–3, 5, 6,
   8, 9): 832/832 daily-open checks `ok` 12-15 → 12-24. **For the bot:** our auction anchors and daily bars are intact;
   night spreads are far wider than any remaining overnight drift, so the night session gives no edge.
5. **Alpaca order rules re-read 2026-12-27** ([orders-at-alpaca](https://docs.alpaca.markets/docs/orders-at-alpaca),
   updatedAt 2026-11-24) [A]: OPG reject 09:28–19:00, CLS reject 15:50–19:00 (unchanged); fractional OPG/CLS "No";
   **whole-share OPG/CLS are "Yes\*" with the footnote "Please contact the sales team for any TIF marked with a \*"**
   (new to our notes). **For the bot:** before go-live, confirm the live (IRA) account accepts OPG/CLS orders; the
   engine's fallback when an auction TIF is rejected must be tested (ISSUES.md backlog). Paper doc (upd. 2026-07-07):
   still no auction simulation.
6. **Auction cost at our size** [A as measurement, B as an ETF analogue]: Bogousslavsky-Muravyev (JFM 2023; June 2021
   WP read, fn 11): **large ETFs (SPY, QQQ, sector SPDRs) average 3.63 bp absolute close-vs-midquote deviation, p99
   16.32 bp** (large stocks 2.66 bp = 1.47 half-spread + 1.19 impact); ≈ 85% reverts by the next open. Goyal-Jegadeesh-Wu
   (JFQA 61(6), online 2026-03-05; stocks 2012–2021): impact ∝ √size; large stocks at 0.5% ADV pay 3.2 bp (NYSE close)
   vs 6.4 bp continuous; **opening auctions "illiquid … relatively large price impacts"**. **For the bot:** a small order
   uncorrelated with the imbalance has ≈ 0 expected signed cost but ≈ 3–4 bp noise per side; OPG should be costed above
   CLS. Planning numbers (inference, B): CLS 1.5 bp SPY/QQQ, 2 IWM, 2.5 TLT; OPG ≈ 2× those; stress CLS at 4 bp. The
   1 bp base used for R2I is optimistic for OPG (already flagged in item 1 above).
7. **Pre-holiday effect** [C as a live edge]: Plastun-Sibande-Gupta-Wohar (NAJEF 49, 2019; DJIA 1900–2018, accepted
   MS read): pre-holiday day +0.31% (1950s, t 3.8) → +0.07% vs +0.04% (2010–18, t 0.30); trading simulation 2010–18 z
   0.82; "since the 1980s the holiday effect disappeared". Dumitriu-Stefanescu (MPRA 100463, 2020): S&P 500 2010–2020
   only PH−3 significant (t ≈ 2.1 among ≈ 96 dummies; overlaps turn of month). Lobão (JEFAS 2019) +0.17%/day S&P
   1999–2017 (p 0.045, gross). Ariel 1990 abstract only. **For the bot:** decayed after publication; no draft.
8. **Weekend gap and dividend-payment days** [B, no action]: BLW SR917 Table A.5 (E-mini 1998–2020): the Sunday reopen
   hour is the only significantly negative overnight hour (−3.65 bp, t −2.39), so Friday nights drag on a close→open
   long. Hartzmark-Solomon "Market-Wide Predictable Price Pressure" (AER 115(9) 2025; 2021 draft read): top-50
   aggregate dividend-payment days +4.8 bp (t 3.34), top-5 days +12.8 bp (t 2.99), gross, CRSP 1926–2018, stronger
   after 1990; needs point-in-time aggregate payment-date data we don't have free, and ≈ 5 bp ≈ an auction round
   trip. Not drafted. Stivers-Sun (JBF 2013) OpEx-week returns: abstract only, no post-2010 primary update (C).
9. **Our paper fill-realism, months 1–2 (2026-11-02 → 12-24; `reports/slot{4,7}/fill_realism.csv`, 298 legs)** [A as
   a measurement of Alpaca paper]: late `day`-limit entries vs the official close: Nov median +5.0 / mean +8.1 bp
   (n 75), **Dec median +3.7 / mean +2.4 bp, sd 28 bp (n 62)**; by symbol mean TLT +2.3 (sd 5.7), IWM +3.4, QQQ +7.0
   (sd 32), SPY +10.4 bp. Paper OPG sells still mostly partial (Dec 14 logged, mean fill 48%); repaired late sells
   Dec median +0.8 bp (sd 46). **For the bot:** the readout is stable: paper entries cost ≈ 2–8 bp vs the close on
   average with ≈ 20–30 bp noise for QQQ/SPY (8 minutes of drift), ≈ 2 bp for TLT; still a venue artefact, not a
   live auction cost. No change to the 11-29 conclusion.

Sources: [Baltussen-Terstegge-Whelan (AEA 2025 PDF)](https://www.aeaweb.org/conference/2025/program/paper/N7rsBN2N) ·
[Greenwood-Sammon (DASH)](https://dash.harvard.edu/server/api/core/bitstreams/647cc3b7-4803-4748-b181-e5ec8b343de7/content) ·
[Salotra et al. 2026](https://www.mdpi.com/2227-9091/14/4/84) · [Wu-Pinsky 2026](https://www.mdpi.com/2813-2432/5/4/26) ·
[Glasserman et al.](https://arxiv.org/html/2507.04481v1) · [BLW on FedInPrint](https://www.fedinprint.org/item/fednls/103479) ·
[UTP Vendor Alert 2026-33](https://www.nasdaqtrader.com/TraderNews.aspx?id=UTP2026-33) ·
[Cboe C2026110602](https://www.cboe.com/notices/content/?id=62438) ·
[UTP SIP extended-hours FAQ](https://www.utpplan.com/DOC/Nasdaq%20UTP%20SIP%20Extended%20Trading%20Hours%20FAQ%20Finalized%20Version%201.pdf) ·
[Alpaca 23/5 FAQ](https://docs.alpaca.markets/us/docs/nms-exchanges-235-overnight-dec-6-2026-faq) ·
[Alpaca 23/5 blog](https://alpaca.markets/blog/alpaca-enables-23-5-trading/) ·
[BMLL first night](https://www.bmlltech.com/news/market-insight/23-5-the-first-night) ·
[Massive first week](https://massive.com/blog/inside-the-first-week-of-23-5-overnight-trading) ·
[Alpaca orders](https://docs.alpaca.markets/docs/orders-at-alpaca) · [Alpaca paper](https://docs.alpaca.markets/docs/paper-trading) ·
[Bogousslavsky-Muravyev WP](https://static1.squarespace.com/static/6310c0b9bb63a25599f4418c/t/634ffc92f81e226b2c30654f/1666186387645/who-trades-at-the-close_June2021.pdf) ·
[Goyal-Jegadeesh-Wu JFQA](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/price-impact-in-closing-auctions-opening-auctions-and-continuous-markets-a-benchmark-for-cost-of-trading-on-anomalies/0F72910A79C5B42CF6E85F55164CE846) ·
[Plastun et al. 2019](https://repository.up.ac.za/server/api/core/bitstreams/1d1c2ddd-f5be-45b3-95f0-462abe301799/content) ·
[Dumitriu-Stefanescu](https://mpra.ub.uni-muenchen.de/100463/1/MPRA_paper_100463.pdf) ·
[Lobão 2019](https://www.emerald.com/insight/content/doi/10.1108/JEFAS-09-2018-0088/full/html) ·
[Ariel 1990 (abstract)](https://econpapers.repec.org/article/blajfinan/v_3a45_3ay_3a1990_3ai_3a5_3ap_3a1611-26.htm) ·
[BLW SR917](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf) ·
[Hartzmark-Solomon draft](https://www.acem.sjtu.edu.cn/sffs/2021w/pdfs/1.pdf)
