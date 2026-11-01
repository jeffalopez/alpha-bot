# Round 5 exploration: levered core portfolio (generated)

Prereg `research/prereg/round5_core_levered.md`. Information only: leverage is not approved.

### predev|5  (start 1993-01-29)
| | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD | Turnover |
|---|---|---|---|---|---|---|
| margin | +10.3% | 0.79 | 0.59 | +13.6% | -28.5% | 3.30 |
| sso | +9.7% | 0.77 | 0.57 | +13.2% | -30.7% | 3.44 |
| core | +7.8% | 0.99 | 0.65 | +7.9% | -12.5% | 3.28 |
| spy | +8.9% | 0.55 | 0.41 | +18.9% | -55.2% | 0.00 |
margin: mean L 1.69, mean gross 1.27 (max 2.01), financing drag 1.34%/yr of equity, calls 0, min equity/LMV 0.50; sso: mean weight 0.33

### primary|5  (start 2007-02-28)
| | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD | Turnover |
|---|---|---|---|---|---|---|
| margin | +10.0% | 0.74 | 0.70 | +14.3% | -19.7% | 3.97 |
| sso | +9.4% | 0.72 | 0.68 | +13.8% | -22.7% | 3.97 |
| core | +6.4% | 0.82 | 0.74 | +8.0% | -10.2% | 3.74 |
| spy | +6.6% | 0.40 | 0.38 | +21.7% | -55.2% | 0.00 |
margin: mean L 1.79, mean gross 1.34 (max 2.01), financing drag 1.12%/yr of equity, calls 0, min equity/LMV 0.50; sso: mean weight 0.38

### dev|5  (start 2016-01-04)
| | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD | Turnover |
|---|---|---|---|---|---|---|
| margin | +10.5% | 0.80 | 0.72 | +13.7% | -21.8% | 4.05 |
| sso | +10.4% | 0.81 | 0.73 | +13.3% | -20.7% | 3.91 |
| core | +6.7% | 0.90 | 0.75 | +7.5% | -11.3% | 3.73 |
| spy | +11.6% | 0.67 | 0.61 | +19.0% | -33.7% | 0.00 |
margin: mean L 1.83, mean gross 1.32 (max 2.04), financing drag 1.26%/yr of equity, calls 0, min equity/LMV 0.49; sso: mean weight 0.40

### predev|10  (start 1993-01-29)
| | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD | Turnover |
|---|---|---|---|---|---|---|
| margin | +10.1% | 0.77 | 0.58 | +13.6% | -28.9% | 3.30 |
| sso | +9.5% | 0.75 | 0.55 | +13.2% | -31.1% | 3.43 |
| core | +7.6% | 0.97 | 0.63 | +7.9% | -12.8% | 3.28 |
| spy | +8.9% | 0.55 | 0.41 | +18.9% | -55.2% | 0.00 |
margin: mean L 1.69, mean gross 1.27 (max 2.01), financing drag 1.34%/yr of equity, calls 0, min equity/LMV 0.50; sso: mean weight 0.33

### stress (full history from 1980-01-30, 5 bps)
- 1987: margin ret -20.8% dd -22.3% worst day -12.1%; sso ret -20.8% dd -22.3% worst day -12.0%; core ret -18.1% dd -20.4% worst day -11.0%; spy ret -32.9% dd -33.1% worst day -20.5%
  margin diag: {"L_at_start": 1.0977, "gross_at_start": 0.8714, "max_gross": 0.8714, "min_ratio": 1.1476, "calls": 0, "min_gap_to_call": 1.0, "gap_to_call_at_start": 1.0}; SSO weight at start 0.084
- 2008: margin ret -17.2% dd -19.7% worst day -2.4%; sso ret -21.7% dd -22.7% worst day -2.4%; core ret -8.3% dd -10.2% worst day -1.5%; spy ret -54.8% dd -55.2% worst day -9.8%
  margin diag: {"L_at_start": 1.5842, "gross_at_start": 1.5546, "max_gross": 1.5708, "min_ratio": 0.6366, "calls": 0, "min_gap_to_call": 0.4809, "gap_to_call_at_start": 0.4904}; SSO weight at start 0.352
- 2020: margin ret -19.1% dd -21.8% worst day -5.2%; sso ret -19.6% dd -20.7% worst day -4.9%; core ret -9.8% dd -11.3% worst day -2.5%; spy ret -33.4% dd -33.7% worst day -10.9%
  margin diag: {"L_at_start": 1.9961, "gross_at_start": 1.7988, "max_gross": 1.8466, "min_ratio": 0.5415, "calls": 0, "min_gap_to_call": 0.3451, "gap_to_call_at_start": 0.3656}; SSO weight at start 0.612
- all margin calls 1980–2022: []; wiped out: None
- full-history: margin CAGR +10.6% Sharpe 0.78 DD -28.5%; sso CAGR +10.2% Sharpe 0.76 DD -30.7%; core CAGR +8.3% Sharpe 0.94 DD -20.4%; spy CAGR +10.4% Sharpe 0.64 DD -55.2%

Beats SPY after financing (pre-committed reading): **False**
