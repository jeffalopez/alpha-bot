# Fed communication, LLM "Fedspeak" reading, and equity returns

> **Last reviewed:** 2026-11-02 · **Re-verify by:** 2027-05-01 (LLM literature moves fast: every 6 months)
> **Grade summary:** Fed words move stocks on the day [B]; post-event drift days–weeks [C]; LLM Fed-text → tradable
> returns [C]; pre-FOMC drift gone [B, reused]
> **Related slots:** virtual `fed_dial_b1` / `fed_b1_control` (FWD-FED-1, `research/prereg/forward_fed_reader_2026-11.md`)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).

## Can an LLM reading of Fed communications drive a tradable SPY risk dial? (2026-11-02)

**Researched:** 2026-11-02 by a research agent for FWD-FED-1 · fresh search (nothing on this in RESEARCH.md or the
topic files except the pre-FOMC drift row, reused). Only abstracts and journal/NBER landing pages were read (the
PDFs could not be text-extracted in this session), so per the grading rule **abstract-only claims are C** even when
the paper is published. Federal Reserve page structure and feeds were checked on www.federalreserve.gov the same day
[A, fact].

**1. Fed communication moves equity prices, mostly at once**
- Policy surprises move the S&P 500 within the announcement window (Bernanke-Kuttner 2005 JF; Gürkaynak-Sack-Swanson
  2005 IJCB: the "path"/communication factor matters as much as the rate) [B: canonical, replicated, but not
  re-opened this session: unverified here]. *For us:* the statement is out at 14:00 ET and the press conference at
  14:30 ET, so the impact is priced by the close. A next-open trade can only earn what comes **after** day 0.
- **Schmeling-Wagner, "Does Central Bank Tone Move Asset Prices?" (JFQA 60(1), 2025)** [C, abstract]: a more
  positive tone surprise (dictionary-based, ECB press conferences) raises stocks and rates and lowers credit spreads
  and volatility risk premia, controlling for policy actions and standard shocks. The channel is risk premia.
- **Gorodnichenko-Pham-Talavera, "The Voice of Monetary Policy" (AER 113(2), 2023)** [C, abstract + secondary]:
  vocal tone of the Chair's answers (FOMC press conferences 2011–2019, ~36 conferences) moves share prices after
  controlling for actions and text sentiment; a secondary summary says the impact-day response is weak, i.e. the
  effect shows up over the following days. Tiny sample, in-sample.

**2. Is there a tradable post-event drift?**
- **Neuhierl-Weber, "Monetary Momentum" (NBER w24748, 2018)** [C, abstract]: stocks drift up ~25 days before
  expansionary FOMC surprises and down before contractionary ones (fed funds futures, Kuttner 2001). The
  expansionary-minus-contractionary gap is ~2.5% at the decision and **> 4.5% 15 days after the meeting**, i.e.
  ~2 pp of drift *after* the announcement. Not explained by standard factors or time-series momentum; present across
  industries and countries. A timing strategy "raises the Sharpe ratio about fourfold" (gross, in-sample). *For us:*
  the post-meeting part is the only piece a daily-close runner can catch, and it is keyed to a market-based
  surprise, not to text. Whether an LLM's tone-change score lines up with that surprise is the open question.
- **Pre-FOMC drift** (Lucca-Moench 2015) is gone after 2015 (Kurov-Wolfe-Gilbert, FRL 2021) [B, reused from
  [strategy-evidence](strategy-evidence.md)]. Don't trade before meetings.
- **FOMC-cycle even weeks** (Cieslak-Morse-Vissing-Jorgensen, JF 2019, 1994–2016) [C]: no post-2016 out-of-sample
  test found. Not used. ✎ 2026-11-02 (fresh search, abstract/summaries only, still C): week 0 = trading days −1…+3
  around a scheduled meeting; the premium is earned in weeks 0, 2, 4, 6; holding stocks only in even weeks earned
  11.8%/yr excess, Sharpe 0.88, gross, 1994–2015; an early draft says it held in 2014–2016 after the first draft; a 2021
  AEA working paper (2007–2018) ties even-week returns to Fed communication. No independent post-2016 test. **For us:**
  DEV 2016–2022 is post-sample and unseen → queue entry `fomc-cycle` (meeting table `data/fomc_dates.py`, from
  federalreserve.gov, 8 scheduled meetings a year 1993–2022). Sources:
  [SSRN 2687614](https://papers.ssrn.com/abstract=2687614),
  [NYU PDF](https://stern.nyu.edu/sites/default/files/assets/documents/cycle_paper_cieslak_morse_vissingjorgensen.pdf),
  [AEA 2021 preliminary](https://aeaweb.org/conference/2021/preliminary/paper/nAzyfDkE).
  ✎ **2026-11-04, tested (FOMC-CYCLE, pre-registered, routine sandbox) ❌ FAIL [B]:** SPY in even weeks, T-bills
  otherwise. Pre-cost Sharpe replicates the paper in 1994–2015 (0.91 vs its 0.88) but turnover ≈ 100×/yr costs ≈ 0.69
  Sharpe at 10 bps (speed limit 0.06): PRE_DEV net 0.06 vs SPY 0.40. DEV 2016–2022 (post-sample): pre-cost only 0.24,
  net −0.53 vs SPY 0.61. Don't trade the FOMC cycle → [results](../results/fomc-cycle.md).

**3. LLMs reading Fedspeak**
- **Hansen-Kazinnik, "Can ChatGPT Decipher Fedspeak?" (Richmond Fed / SSRN 4399406, 2023; republished 2024)** [C,
  abstract]: GPT models classify the policy stance of FOMC statement sentences (2010–2020) better than dictionary and
  BERT-type methods, close to human raters, with human-like explanations. **Classification only, no return test.**
  *For us:* the reading step is credible; the return step is untested.
- **Peskoff et al., "GPT Deciphering Fedspeak: Quantifying Dissent Among Hawks and Doves" (arXiv 2407.19110)** [C]:
  GPT-4 on all 3,728 statement sentences 1994–2016. Measurement, no returns.
- **Shah-Paturi-Chava, "Trillion Dollar Words" (ACL 2023)** [C]: hawkish/dovish dataset (statements, minutes,
  press-conference transcripts, speeches) and a RoBERTa stance measure; a QQQ long/short rule "beats buy-and-hold
  since 2011" (Quantpedia summary, gross, in-sample, sign convention unverified). Treat as anecdote.
- **Sun-Liu-Zhu, "Decoding Federal Reserve Communications with LLM Embeddings…" (ICLR 2025 workshop poster)** [C]:
  claims out-of-sample gains for short/medium-horizon equity returns; no sample, horizon or cost detail in the
  abstract.
- Contamination: any LLM backtest on 2016–2022 Fed documents is contaminated by recall of what the Fed and markets
  did next (Lopez-Lira-Tang-Zhu memorization result, reused from [ai-ml-prediction](ai-ml-prediction.md)) [B].
  Fed documents are among the most-discussed texts on the internet, so recall is near certain. **Forward-only.**

**4. Verdict for the bot (decided 2026-11-02)**
- **Plausible, small, unproven.** The tone → stock link is real on the day (priced before we can trade). The only
  tradable piece is post-event drift over ~1–3 weeks, supported by one in-sample working paper on a market-based
  surprise [C]. No study shows an LLM tone score earns returns after costs out of sample. Honest prior for the event
  correlation between our score and the next 15 sessions' SPY excess return: **0.00–0.15**.
- **Cost check.** ~16 events/yr (8 meetings: statement + press conference as one event; 8 minutes). A ±50% dial on
  B1, banded at 0.10, trades at most ~2 × 0.5 per event: worst case ~16× book/yr, typical ~3–5× → **~15–25 bps/yr at
  5 bps**. Rough gain at correlation ρ: 16 × 0.5 × E|s| (~0.3) × ρ × 3.9% (15-session SPY σ) ≈ 9.4% × ρ per year.
  ρ = 0.05 ≈ 0.5%/yr (barely above costs); ρ = 0.02 loses after costs. So a net edge needs ρ ≳ 0.03–0.05.
- **Design the evidence favours:** (a) **events only** (statements, Chair press conferences, minutes), not a daily
  dial from every governor speech (no return evidence for speeches via text; noisy; more usage). (b) **Change in
  tone** vs the previous comparable document (the literature's object is a *surprise*), with the level recorded
  only as a diagnostic. (c) Hold ~**15 trading days (21 calendar days)** after the event (the drift window above;
  also the gap to the minutes), then back to plain B1. (d) A risk dial on B1, not a stand-alone timing rule: the
  vol target already reacts to Fed-driven volatility, so the test asks whether the words add anything to it.
- **Detectability.** With N ≈ 16 events/yr, t = 2.24 needs ρ ≈ 0.37 after 2 years and ≈ 0.31 after 3. The prior is far
  below that: **the likely verdict is FAIL by power** (a useful null). It runs anyway because it costs no money and
  ~25 short routine runs/month of plan usage; it also gives a clean forward record of LLM Fed reads for any later,
  wider design (e.g. adding Chair speeches as a v2, which would roughly double N).
- B1 is at its 100% cap most of the time in calm markets, so the dial mostly acts as a *risk-down on hawkish
  surprises*; dovish surprises can only lift exposure when B1 is below its cap. Accepted (no leverage, §4).

Sources: [Neuhierl-Weber w24748](https://www.nber.org/papers/w24748) ·
[Schmeling-Wagner (City repository)](https://openaccess.city.ac.uk/id/eprint/32436/) ·
[Voice of Monetary Policy w28592](https://www.nber.org/papers/w28592) ·
[Hansen-Kazinnik (SF Fed page)](https://www.frbsf.org/research-and-insights/publications/system-research-richmond-fed/2024/03/can-chatgpt-decipher-fedspeak/) ·
[Peskoff et al.](https://arxiv.org/abs/2407.19110) ·
[Trillion Dollar Words (ACL 2023)](https://aclanthology.org/2023.acl-long.368) ·
[Sun-Liu-Zhu (ICLR 2025 workshop)](https://iclr.cc/virtual/2025/33860) ·
[Cieslak-Morse-Vissing-Jorgensen (SSRN)](https://papers.ssrn.com/abstract=2687614) ·
[Pre-FOMC drift gone](https://www.skidmore.edu/economics/documents/KurovWolfeGilbert-TheDisappearingPre-FOMC-Announce-Drift-200914.pdf) ·
[Fed RSS feeds](https://www.federalreserve.gov/feeds/feeds.htm) · [FOMC calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)

**Federal Reserve sources used by the fetcher (checked 2026-11-02)** [A, fact]: monetary-policy press feed
`https://www.federalreserve.gov/feeds/press_monetary.xml` (RSS 2.0, ~15 latest items; statements titled "Federal
Reserve issues FOMC statement", 14:00 ET, link `/newsevents/pressreleases/monetary<YYYYMMDD>a.htm`; minutes press
releases titled "Minutes of the Federal Open Market Committee, <dates>" linking `/monetarypolicy/fomcminutes<meeting
end YYYYMMDD>.htm`); press-conference transcript PDF `/mediacenter/files/FOMCpresconf<YYYYMMDD>.pdf` (statement date);
page body between `<div id="article">` and `<div id="lastUpdate"`. 2026 meetings: Jan 27-28, Mar 17-18, Apr 28-29,
Jun 16-17, Jul 28-29, Sep 15-16, Oct 27-28, Dec 8-9; 2027 (tentative): Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9,
Jul 27-28, Sep 14-15, Oct 26-27, Dec 7-8. Minutes follow each meeting by three weeks.
