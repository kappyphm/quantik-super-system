# Desk C: structural, overnight and cross-instrument effects (VN30F1M)

All numbers are DEVELOPMENT only (sessions < 2024-07-01); the holdout was not evaluated.
The grid was written to `GRID_PREDECLARED.md` before any run. 39 variants are registered under agent
`desk-structural`: 35 pre-declared and 4 post-hoc (marked `_POSTHOC`).

## Conventions
- Signals use the 14:20 bar close; entry fills at the 14:25 bar open (no ATC entries); overnight exit fills at the next 09:00 bar open.
- Cost: rt_cost(1)=0.314 pts per round trip, plus HOLD=0.0255 pts per calendar night.
- Rolls: daily positions move to F2M at the expiry-day 14:25 open, paying one extra round trip. Overnight-only rules skip expiry nights.
- P&L of an overnight or daily hold is dated at the exit session.
- Correlation is the daily P&L correlation (zero days included) with baseline orb(nb=3) on DEV. Sharpe is daily x sqrt(252) including zero days; NW t uses 5 lags.

## H1: Overnight drift capture
Citation: Lou, Polk & Skouras (2019, JFE), tug-of-war between overnight and intraday returns.

Math: P&L = s*(O_0900,t+1 - O_1425,t) - 0.314 - 0.0255*nights.
- intr = C_1420/O_0900 - 1.
- trend = sum of the previous 19 roll-adjusted ATC close-to-close returns + (C_1420/PC - 1).

Diagnostic: the overnight return averages 5.5 bp (t 2.7). It is +11.4 bp (t 4.2) after intr>0 and -0.6 bp after intr<0. Overnight **continues** the intraday sign; there is no reversal. The continuation holds in each sub-period (+10.5, +11.6, +12.5 bp).

| variant | n | exp | win | SR | NWt | maxDD | SR21-07+ | corr |
|---|---|---|---|---|---|---|---|---|
| O1 long all | 1341 | 0.255 | .565 | 0.54 | 1.22 | -253 | 0.65 | -0.10 |
| O2 long if intr<0 | 667 | -0.357 | .516 | -0.49 | -1.17 | -346 | -0.37 | -0.07 |
| O3 short if intr>0 | 658 | -1.556 | .334 | -2.50 | -5.60 | -1040 | -2.47 | 0.08 |
| **O4 long if trend up** | 777 | 0.572 | .569 | **1.13** | **2.67** | -154 | 0.57 | **0.01** |
| O5 short if trend dn | 526 | -0.507 | .394 | -0.55 | -1.18 | -367 | -1.17 | 0.14 |
| O6 long skip holidays | 1319 | 0.270 | .566 | 0.56 | 1.27 | -251 | 0.57 | -0.09 |
| O7 long weeknights | 1046 | 0.353 | .564 | 0.69 | 1.62 | -139 | 0.94 | -0.08 |
| O8 long intr<0 & trend up | 347 | -0.205 | .504 | -0.25 | -0.60 | -199 | -0.66 | 0.03 |
| O9 long if intr>0 (POSTHOC) | 658 | 0.850 | .616 | 1.38 | 3.10 | -132 | 1.41 | -0.07 |
| O10 intr-sign L/S (POSTHOC) | 1325 | 0.249 | .514 | 0.52 | 1.23 | -197 | 0.42 | 0.00 |

- O4 by sub-period (2018-20 / 2021-22 / 2023-24H1): SR 1.19 / 0.82 / 1.65. At 2 ticks: SR 0.73.
- O9 by sub-period: SR 0.80 / 1.65 / 1.89. At 2 ticks: SR 1.06. O9 is data-snooped: it mirrors the failed O3.

## H2: Futures-index lead-lag (5-min, 2020-05 onward)
Math: dB_k = sum over the last k bars of (rF - rI). z = dB_k / sd of dB_k over the prior 20 sessions. The fade rule goes short if z > z* and long if z < -z*, fills at the next bar open, and exits at the open of bar t+1+h.

Diagnostic (DEV, n = 42.6k bars):
- next rI ~ dB: beta 0.27, t 25.5. The index catches up.
- next rF ~ dB: beta 0.074, t 6.7. Futures continue; they do not revert.

| fade variant | n | exp | gross | SR | NWt | corr |
|---|---|---|---|---|---|---|
| k1 z2 h1 | 1977 | -0.60 | -0.28 | -3.60 | -7.00 | -0.02 |
| k1 z2 h3 | 1654 | -0.60 | -0.28 | -2.50 | -6.07 | -0.05 |
| k1 z3 h1 | 533 | -0.86 | -0.54 | -1.98 | -4.11 | -0.04 |
| k1 z3 h3 | 474 | -0.81 | -0.50 | -1.34 | -3.38 | -0.08 |
| k3 z2 h1 | 1734 | -0.55 | -0.23 | -3.51 | -6.85 | -0.02 |
| k3 z2 h3 | 1404 | -0.41 | -0.10 | -1.59 | -3.57 | -0.12 |
| k3 z3 h1 | 441 | -0.70 | -0.38 | -1.94 | -4.03 | 0.02 |
| k3 z3 h3 | 370 | -0.76 | -0.44 | -1.18 | -2.45 | -0.04 |
| follow k1 z3 h1 (POSTHOC) | 533 | 0.23 | | 0.57 | 1.29 | 0.02 |
| follow k3 z3 h1 (POSTHOC) | 441 | 0.07 | | 0.21 | 0.48 | -0.04 |

The edge sits in the non-tradable index leg. Result: negative.

## H3: Carry (Koijen, Moskowitz, Pedersen & Vrugt 2018)
Math:
- c1 = (I - F1)/F1 * 365/tau1 (2020-05 onward).
- c2 = (F1 - F2)/F2 * 365/(tau2 - tau1).
- pos = sign(c) * 1{|c| > theta}, held from the 14:25 open to the next 14:25 open; rebalanced daily or weekly.

Diagnostic: next-5-day return ~ c1 gives HAC t 4.2; next-day gives t 2.2. c2 is not significant. c1 is mostly positive (futures trade at a discount), so the rules are long-biased.

| variant | n | SR | NWt | maxDD | SR21-07+ | corr |
|---|---|---|---|---|---|---|
| c1 th0 d | 336 | 0.43 | 0.95 | -479 | 0.17 | 0.08 |
| c1 th0 w | 117 | -0.06 | -0.14 | -514 | -0.24 | -0.02 |
| c1 th5 d | 403 | 0.71 | 1.52 | -442 | 0.57 | 0.13 |
| c1 th5 w | 137 | -0.01 | -0.03 | -520 | -0.12 | -0.02 |
| c2 th0 d | 252 | 0.56 | 1.30 | -458 | 0.03 | -0.01 |
| c2 th0 w | 128 | 0.42 | 1.00 | -382 | 0.37 | 0.03 |
| c2 th5 d | 175 | 0.29 | 0.70 | -252 | -0.29 | 0.02 |
| c2 th5 w | 64 | 0.45 | 1.11 | -224 | -0.17 | 0.00 |

Result: negative. No rule reaches NW t 2.

## H4: Calendar effects, sub-period stability
Close-to-close mean bp (t):

| period | Mon | Tue | Wed | Tue+Wed | Expiry week |
|---|---|---|---|---|---|
| 2018-20 | -4.5 (-0.2) | 8.5 | 21.3 (1.8) | 14.9 (1.8) | 17.2 (1.2) |
| 2021-22 | -59.9 (-3.1) | 11.9 | 33.9 (2.4) | 22.9 (2.0) | 6.0 (0.3) |
| 2023-24H1 | 0.7 (0.0) | 21.0 | 28.2 (2.1) | 24.6 (2.8) | 3.7 (0.3) |

| rule | n | SR | NWt | maxDD | SR21-07+ | sub-period SR | corr |
|---|---|---|---|---|---|---|---|
| C1 short Mon | 553 | 0.84 | 1.96 | -225 | 1.59 | -0.02 / 1.83 / 0.03 | 0.11 |
| **C2 long Tue+Wed** | 575 | **1.31** | **3.23** | -161 | 1.69 | 1.00 / 1.16 / 2.16 | **-0.05** |
| C3 long expiry week | 136 | 0.24 | 0.58 | -223 | -0.13 | 0.64 / 0.01 / 0.29 | -0.12 |

The Monday effect comes from 2021-22 alone, so it is not traded. Expiry week is not significant. Tue+Wed (mainly Wednesday) is stable across all three sub-periods.

## H5: Post-extreme days
Event: |C_1420/PC - 1| >= X. Enter at the 14:25 open. W1 exits at the next open; W2 exits at the next 14:25 close.

DEV events: 66 at >=3%, 16 at >=5%, 4 near limit.

| variant | n | exp | SR | NWt | corr |
|---|---|---|---|---|---|
| 3% W1 rev / cont | 65 | -4.42 / +3.72 | -1.03 / 0.88 | -2.28 / 1.98 | -0.13 / 0.13 |
| 3% W2 rev / cont | 66 | +2.10 / -2.80 | 0.27 / -0.36 | 0.78 / -1.04 | 0.00 |
| 5% W1 rev / cont | 15 | -4.63 / +3.93 | -0.49 / 0.42 | -1.20 / 1.05 | -0.14 / 0.14 |
| 5% W2 rev / cont | 16 | +9.59 / -10.28 | 0.59 / -0.62 | 1.45 / -1.53 | 0.09 / -0.09 |

Result: samples are tiny and dominated by COVID 2020. Inconclusive.

## Nominations
1. **C2: long Tue+Wed** (structural_H4__C2_long_tuewed).
   - DEV: SR 1.31, NW t 3.23, corr -0.05. SR 1.23 at 2 ticks.
   - ORB15 alone has DEV SR 1.78; ORB15 plus vol-matched C2 has DEV SR 2.24.
   - Caveat: prior research flagged this effect using data through 2026, so **the holdout is contaminated for this hypothesis**. It is a calendar anomaly with no strong mechanism.
2. **O4: overnight long if the 20-day trend is up** (structural_H1__O4_long_trendup, pre-declared).
   - DEV: SR 1.13, NW t 2.67, corr 0.01. SR 0.73 at 2 ticks.
   - Corr(O4, C2) = 0.12. ORB15 + O4 + C2, vol-matched: DEV SR 2.37.
   - Post-hoc alternative: O9, overnight long after an up day (SR 1.38, NW t 3.10, corr -0.07). Not nominated because it was selected after seeing the data.

## Honest negatives and disclosure
- The LPS-style overnight reversal is rejected for VN30F (the sign is continuation).
- Fading the lead-lag loses money even before costs.
- Carry rules do not survive.
- The Monday and expiry-week effects are unstable.
- Extreme-day samples are too small.
- Disclosure: one early data-check printed full-sample roll-gap statistics (open-gap mean on roll and non-roll days, and raw roll-day prices into 2026). No holdout strategy P&L was printed or inspected.
- Code: common.py, h1_overnight.py, h1_decomp.py, h1_posthoc.py, h2_leadlag.py, h2_posthoc.py, h3_carry.py, h4_calendar.py, h5_extreme.py, nominees.py.
