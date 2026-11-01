# R8-BEAR results: does "B1 / core / growth cut crash losses" hold out of sample? (2026-11-01)

Prereg: `research/prereg/round8_bear_markets_oos.md` (commit 3e0ef99, before any result). Runner:
`scripts/bear_markets_oos.py` (commit 8ddef14), run **once** with `--log`; full per-episode output in
`reports/robustness/bear_markets_oos.json`. Registry rows 453–484 (32 rows: 30 `robustness`, 2 `rerun`). The two
`rerun` rows (core and growth, US daily 1993–2015, 10 bps) reproduce the earlier rows 431 and 423 exactly
(Sharpe 0.9654 / 0.6264, max DD −12.79% / −45.97%). Nothing at or after 2016-01-01 was loaded (every panel is
clipped at 2015-12-31). Registry N after the run: 327.

## Plain English (for Jeff)

1. **The core book really does cut crash losses, everywhere we could test.** In all 99 bear markets
   (US 1961–2015 and 9 countries 2000–2015) it lost much less than the market: typically about a fifth as much,
   and never more than about half. That stays true when 2000–02 and 2008 are taken out.
2. **B1 (the SPY volatility-target book) loses less than the market, but only a bit less.** In US bears it
   typically lost about 85% of what the market lost, not the 70% or less the test required. So its "grade A" is
   cut to **C** under this bar. It was worse than the market in only 2 of 113 bears.
3. **Growth (the leveraged core) does not cut crash losses in the US.** In 6 of 7 US bears from 1961–1992
   (monthly approximation) it lost more than the market. It held up better abroad and in 1998–2011. Its real
   promise was "SPY-like risk," and that is roughly what the data show. It is not a crash shield.

## Verdicts (pre-set bars: DD ratio = book drawdown ÷ market drawdown over the bear; pass = ratio ≤ 0.70 in ≥ 75%)

| Book | P1 US, all | P2 US ex 2000–02/2007–09 | P3 intl, all | P4 intl ex | G (growth: ratio ≤ 1.0) | **Verdict** |
|---|---|---|---|---|---|---|
| B1 `spy_voltarget` | 7/28 = 25% ✗ | 5/23 = 22% ✗ | 61/85 = 72% ✗ | 17/29 = 59% ✗ | n/a | **C** (crash claim at this bar fails) |
| R4-1 `core_portfolio` | 14/14 = 100% ✓ | 9/9 ✓ | 85/85 ✓ | 29/29 ✓ | n/a | **A (stands out of sample)** |
| R7-1 `core_growth` | 3/14 = 21% ✗ | 0/9 ✗ | 65/85 = 76% ✓ | 19/29 = 66% ✗ | US 8/14 = 57% ✗; intl 81/85 = 95% ✓ | **C** |

## Report-only numbers (all bears, US + international)

| | B1 | Core | Growth |
|---|---|---|---|
| Bears measured | 113 (all daily) | 99 (92 daily, 7 monthly) | 99 (92 daily, 7 monthly) |
| DD ratio median / p75 / **p90** | 0.65 / 0.81 / **0.91** | 0.22 / 0.32 / **0.46** | 0.62 / 0.80 / **1.00** |
| DD ratio median: US / US ex / intl / intl ex | 0.85 / 0.86 / 0.58 / 0.66 | 0.34 / 0.43 / 0.21 / 0.33 | 0.94 / 1.17 / 0.56 / 0.62 |
| Episodes worse than market (ratio > 1) | 2 | 0 | 10 |
| De-risked (exposure ≤ ½ its peak level) before the trough | 47 / 113 | 55 / 92 | 57 / 92 |
| Lag to de-risk, median / **p90** (sessions) | 70 / **208** | 67 / **153** | 52 / **161** |
| Share of the market's fall already suffered at de-risk (median) | 61% | 53% | 50% |
| Equity exposure at the peak (median) | 0.73 | 0.40 | 0.92 |
| Ratio below the exposure held at the peak ("timing helped") | 83 / 113 | 81 / 92 | 73 / 92 |
| Recovery participation, 12 months after trough (median) | 0.47 | 0.25 | 0.60 |
| Corrections (10–20%) measured / false alarms | 136 / 3 | 120 / 9 | 120 / 12 |
| Return vs market, peak → trough + 12m: all corrections / false alarms (median) | −1.5 pp / −2.0 pp | −3.0 pp / +2.2 pp | −0.5 pp / −6.3 pp (worst −14.7 pp) |

US bears, per episode (θ = 20% dating on the French market total return; B1 on the French daily market; core /
growth = monthly proxy before 1993, daily after):

| Peak → trough | Market DD | B1 ratio | Core ratio | Growth ratio |
|---|---|---|---|---|
| 1929-09 → 1929-11 | −44% | 0.51 | – | – |
| 1930-04 → 1930-12 | −44% | 0.91 | – | – |
| 1931-02 → 1931-06 | −32% | 0.87 | – | – |
| 1931-06 → 1931-10 | −42% | 0.66 | – | – |
| 1931-11 → 1932-07 | −57% | 0.55 | – | – |
| 1932-09 → 1933-02 | −36% | 0.53 | – | – |
| 1933-07 → 1933-10 | −29% | 0.66 | – | – |
| 1934-02 → 1934-07 | −25% | 0.87 | – | – |
| 1937-03 → 1938-03 | −51% | 0.79 | – | – |
| 1938-11 → 1939-04 | −22% | 0.86 | – | – |
| 1940-04 → 1940-06 | −26% | 0.78 | – | – |
| 1940-11 → 1942-04 | −26% | 1.02 | – | – |
| 1946-05 → 1947-05 | −28% | 0.94 | – | – |
| 1957-07 → 1957-10 | −21% | 1.00 | – | – |
| 1961-12 → 1962-06 | −28% (monthly −23%) | 0.84 | 0.51 | 1.24 |
| 1966-02 → 1966-10 | −20% (monthly −15%) | 0.99 | 0.43 | 1.33 |
| 1968-11 → 1970-05 | −37% (monthly −30%) | 0.96 | 0.37 | 1.29 |
| 1973-01 → 1974-10 | −48% (monthly −47%) | 0.88 | 0.19 | 0.82 |
| 1981-08 → 1982-08 | −20% (monthly −15%) | 0.86 | 0.31 | 1.62 |
| 1987-08 → 1987-12 | −33% (monthly −30%) | 0.89 | 0.55 | 1.10 |
| 1990-07 → 1990-10 | −21% (monthly −17%) | 0.92 | 0.51 | 1.17 |
| 1998-07 → 1998-10 | −22% | 0.80 | 0.40 | 0.82 |
| 2000-03 → 2001-04 | −32% | 0.81 | 0.21 | 0.91 |
| 2001-05 → 2001-09 | −27% | 0.92 | 0.22 | 0.84 |
| 2002-03 → 2002-10 | −32% | 0.78 | 0.22 | 0.66 |
| 2007-10 → 2008-11 | −51% | 0.55 | 0.20 | 0.68 |
| 2009-01 → 2009-03 | −27% | 0.47 | 0.18 | 0.67 |
| 2011-04 → 2011-10 | −20% | 0.83 | 0.48 | 0.97 |

International ex-2000–02/2008, share with ratio ≤ 0.70 by country: core 29/29 (every country all); B1: EWA 2/3,
EWC 0/2, EWD 3/4, EWG 2/4, EWJ 0/2, EWL 2/2, EWN 3/3, EWQ 5/6, EWU 0/3; growth: EWA 2/3, EWC 1/2, EWD 3/4, EWG 3/4,
EWJ 0/2, EWL 1/2, EWN 3/3, EWQ 5/6, EWU 1/3.

## What it means

- **Core:** the crash-loss claim is the bot's one robust result, and it is now tested well outside 2000–02 and
  2008: 1960s–1990 (monthly proxy), 1998, 2011, and 29 non-2000/2008 country bears. Mechanism check: it enters
  bears at about 40% equity exposure and cuts further (ratio below its starting exposure in 81/92 daily bears).
  The price is recovery participation: it typically gets only about 25% of the market's first-year rebound.
  That is the "lags in bull markets" cost the audit found.
- **B1:** the vol-target de-risks late. The median de-risk comes about 70 sessions after the peak, once about
  60% of the fall has already happened. In 66 of 113 bears it never cuts exposure to half of its level at the peak. Some of these are
  slow, low-vol declines (1966, 1968–70, 1973–74, 1990); in others it was already under-invested at the peak. Its international numbers look better only because country ETFs are more
  volatile than 16%, so B1 sits under-invested all the time. B1's real, robust property is "slightly smaller
  drawdowns, almost never larger." It is not "cuts crashes by a third."
- **Growth:** in US bears it is roughly the market's risk (median ratio 0.94, 1.17 outside 2000/2008). Abroad
  it does better (median 0.56) because the country leg is only part of the book. False alarms cost it the most
  (median −6.3 pp vs the market).

## Forward-exam "behaves as designed" evidence (pre-set rule: p90 of DD ratio, p90 of de-risk lag)

| Book | In a ≥ 20% market decline, its drawdown should be ≤ | De-risk lag tolerance (when it de-risks) |
|---|---|---|
| B1 | **0.91 ×** the market's drawdown | ≤ 208 sessions |
| Core | **0.46 ×** the market's drawdown | ≤ 153 sessions |
| Growth | **1.00 ×** the market's drawdown | ≤ 161 sessions |

Of these, only the core's tolerance describes real crash protection. The B1 and growth tolerances only say
"not worse than the market."

## Limitations

- **Episode dating splits big bears into legs.** Under the registered rule, any 20% rally ends a bear. So 1929–32
  is 5 legs and 2008–09 is 2, and fast-crisis legs as short as 2 weeks count (e.g. the 2008-11 country legs).
  International episodes cluster in 2000–02 and 2008 (56 of 85), and countries are highly correlated, so the 85
  are far from independent. P4 (29 episodes) is the fairer international count.
- **Core / growth before 1993 are monthly proxies** (R3-1 / B1 daily on the French market, trend sleeve monthly,
  allocator monthly). Monthly data hides moves inside a month on both sides. 1973–74 leans on gold, which US
  investors could not legally own before 1975. Growth's monthly proxy is a monthly lever on the core proxy, not
  the daily fund rule. There is no core or growth number before 1961, because there is no bond data.
- B1 on the French market fills a day late (OHLC = close). Cash before 1954 is the French RF chained onto DTB3.
- The market for each book is its own benchmark (French market, VFINX/SPY longhist, or the country ETF), so the
  ratios compare like with like within each book. Across books, the US daily market differs slightly (French
  index vs VFINX).
- Recovery participation is unstable when the market's 12-month rebound is near zero (2000–01: −3.3, −16.7).
  Medians are reported for that reason.
- Already seen before this test: 2000–02 and 2008 US, and the 1970–1992 core-proxy period returns. Fresh: B1
  1926–1960, all per-episode numbers, and all international episodes.
- 2015–16 and every DEV-period bear (2018, 2020, 2022) are excluded by design.
