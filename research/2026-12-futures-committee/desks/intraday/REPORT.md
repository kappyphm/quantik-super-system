# Desk A (intraday momentum & breakout): REPORT

All statistics below are on the DEVELOPMENT window only (sessions 2018-10-22 to 2024-06-28). Holdout was never printed or inspected. Costs are `rt_cost(1.0)` (1 tick/side + commission) per round trip, with 2-tick sensitivity. Daily Sharpe includes zero days. "win%" = share of positive days among days with a trade. Correlations are of daily P&L with baseline ORB15 over DEV. Reference: ORB15 on DEV has Sharpe 1.78, NW t 4.37, 2-tick 1.48.

Code: `grid.py` (grid declared before any run, including the amendments), `engine.py` (numpy simulator, DEV-only stats), `research.py` (all variants, registers each), `diag.py` (DEV per-year/correlation diagnostics on registered series), `dev_results.csv`.
**Registered variants: 29** (family prefixes `intraday_noisearea`, `intraday_orbfilter`, `intraday_mim`, `intraday_orbidx`, `intraday_pmorb`, `intraday_torb`; agent `desk-intraday`). 2-tick numbers are the same rules at a different cost, not separate selections, so they are not registered.

## Conventions (all rules)
5-min continuous bars, 54 labels (09:00..11:25, 13:00..14:25). Bars are labelled by open time. Signal at bar k close, fill at bar k+1 open (11:25 close fills at 13:00 open), flat at the 14:25 bar close, no new entries after the 14:15 bar close, no ATC trading. Sessions with < 40 bars are skipped. O = 09:00 open, PC = previous session's close (ATC). On roll days PC belongs to the old contract, so: H1 replaces PC with O, and H2c/H3 skip the day.

## H1 Noise-area intraday momentum (Zarattini, Aziz & Barbon 2024, SSRN 4824172)
Mechanism: a move outside the usual range for that time of day reflects order-flow imbalance and trend-day hedging, not noise.
Math: for label t, sigma_t(d) = mean over the prior 14 valid sessions of |C_t/O - 1|. UB_t = max(O, PC)(1+sigma_t), LB_t = min(O, PC)(1-sigma_t). VWAP_t = sum(TP*V)/sum(V) over bars <= t, with TP = (H+L+C)/3. Decisions are made only at check bars (bar close on a 15- or 30-min multiple). Flat: long if C > UB, short if C < LB. Long: exit when C < max(UB, VWAP), or C < UB without the VWAP stop; reverse if C < LB. Short is symmetric. Grid: check {15, 30} x VWAP stop {on, off}.

## H2 ORB15 filters (baseline orb() rules, day filter known by 09:15)
Here W = 09:00-09:15 range, ATR14 = mean of the prior 14 sessions' 5-min-bar H-L, and RV = 15-min volume / its 14-day mean.
(a) W / median(W, prior 20) <= 0.75, <= 1.0, >= 1.33. (b) RV >= 1.0, 1.5, 2.0 (Zarattini & Aziz "stocks in play"). (c) |O-PC|/ATR14 <= 0.10, >= 0.10, >= 0.25. (d) prior day NR4, NR7, WR4 (Crabel 1990).
## H3 Market intraday momentum (Baltussen, Da, Lammers & Martens 2021; Gao, Han, Li & Zhou 2018)
(a) r = C_13:55/PC - 1 (i.e. to 14:00). Hold sign(r) from the 14:00 open to the 14:25 close. Variants: all days; |r| > trailing-60 median |r|; |r| > trailing-60 67th percentile. (b) Hold the sign of a morning return from the 13:00 open to the 14:25 close, with the signal O->10:00, PC->10:00 or O->11:30.
## H4 ORB15 with VN30 index confirmation
The idx_5 data has no 09:00-09:10 bars (the ATO runs to 09:15), so idx OR = H/L of the idx 09:15 bar and idx open = its open. This was amended before running. Only days with index data are used (from 2020-05). (i) Enter at the first bar where the futures close is outside the futures OR AND the index close is outside the index OR on the same side. (ii) Same, but the index close only needs to be on the same side of the index open. (iii) The first futures breakout must be confirmed as in (i), otherwise skip the day. Like-for-like reference (unregistered): ORB15 on index-available days, Sharpe 1.30.
## H5 Afternoon ORB (orchestrator addition; literature.md H5; lunch break as a second open)
Range = H/L of the 13:00, 13:05 and 13:10 bars. ORB15 logic on bar closes 13:15..14:15 with the opposite-side close stop. (1) Standalone. (2) Add-on leg: only on days when the morning ORB15 did not trade or its exit fill came no later than the PM entry fill. (3) ORB15 + add-on leg.
## H6 Timely ORB (orchestrator addition; Tsai et al. 2019, IEEE Access)
The paper's thresholds could not be verified (literature.md marks them [unverified]). I used the survey's fixed fallback with no tuning: trade ORB15 only if RV15 >= 1 AND the first-15-min realised variance per minute >= its 14-day median.

## DEV results (1-tick unless stated)
| name | n trades | exp pts | win% act.days | Sharpe | NW t | maxDD | SR 21/07-24/06 | SR 2023+ | SR 2-tick | corr ORB15 |
|---|---|---|---|---|---|---|---|---|---|---|
| NA_chk15_vwap1 | 1705 | 0.80 | 0.40 | 1.79 | 5.02 | -95.32 | 2.15 | 0.80 | 1.34 | 0.58 |
| NA_chk15_vwap0 | 1605 | 0.85 | 0.40 | 1.77 | 5.02 | -96.99 | 2.09 | 0.82 | 1.35 | 0.59 |
| NA_chk30_vwap1 | 1129 | 1.31 | 0.43 | 1.99 | 5.19 | -87.68 | 2.24 | 1.06 | 1.69 | 0.59 |
| NA_chk30_vwap0 | 1101 | 1.31 | 0.42 | 1.93 | 5.05 | -94.68 | 2.11 | 0.86 | 1.64 | 0.60 |
| ORB15_wrel_le0.75 | 362 | 2.20 | 0.43 | 1.85 | 4.66 | -54.67 | 1.90 | 1.11 | 1.68 | 0.46 |
| ORB15_wrel_le1.0 | 726 | 1.54 | 0.41 | 1.94 | 5.02 | -51.33 | 1.89 | 1.77 | 1.69 | 0.62 |
| ORB15_wrel_ge1.33 | 382 | 0.02 | 0.41 | 0.01 | 0.03 | -204.19 | -0.02 | -1.04 | -0.12 | 0.61 |
| ORB15_rvol_ge1.0 | 579 | 0.65 | 0.42 | 0.56 | 1.33 | -121.92 | 0.71 | 0.34 | 0.39 | 0.71 |
| ORB15_rvol_ge1.5 | 133 | 0.16 | 0.43 | 0.05 | 0.13 | -182.77 | -0.59 | -0.78 | -0.02 | 0.41 |
| ORB15_rvol_ge2.0 | 35 | -1.99 | 0.43 | -0.42 | -1.07 | -120.48 | -1.33 | -1.03 | -0.46 | 0.18 |
| ORB15_gap_le0.10 | 416 | 1.01 | 0.38 | 0.81 | 1.90 | -142.35 | 0.73 | -0.58 | 0.65 | 0.56 |
| ORB15_gap_ge0.10 | 909 | 1.17 | 0.43 | 1.47 | 3.54 | -139.19 | 1.44 | 1.71 | 1.22 | 0.78 |
| ORB15_gap_ge0.25 | 453 | 1.77 | 0.47 | 1.54 | 3.44 | -53.67 | 1.48 | 1.58 | 1.37 | 0.55 |
| ORB15_NR4 | 405 | 2.31 | 0.47 | 1.97 | 4.91 | -40.63 | 1.87 | 1.91 | 1.81 | 0.50 |
| ORB15_NR7 | 233 | 2.75 | 0.49 | 1.87 | 4.52 | -33.34 | 1.72 | 1.92 | 1.74 | 0.36 |
| ORB15_WR4 | 347 | 0.27 | 0.38 | 0.21 | 0.49 | -185.77 | 0.46 | -0.32 | 0.05 | 0.48 |
| MIM_pc1400_all | 1332 | 0.52 | 0.51 | 1.19 | 2.96 | -169.17 | 0.74 | 1.16 | 0.74 | 0.25 |
| MIM_pc1400_gtmed | 642 | 0.93 | 0.55 | 1.30 | 3.16 | -115.24 | 0.82 | 1.61 | 1.02 | 0.26 |
| MIM_pc1400_gtq67 | 429 | 0.96 | 0.55 | 1.04 | 2.45 | -107.49 | 0.47 | 0.63 | 0.82 | 0.20 |
| MIM_O1000_pm | 1396 | 0.38 | 0.51 | 0.60 | 1.42 | -395.02 | 0.29 | -0.63 | 0.29 | 0.47 |
| MIM_PC1000_pm | 1319 | 0.12 | 0.50 | 0.19 | 0.48 | -351.68 | 0.14 | -0.41 | -0.12 | 0.26 |
| MIM_Oam_pm | 1400 | 0.49 | 0.50 | 0.77 | 1.99 | -213.88 | 0.28 | -0.31 | 0.46 | 0.50 |
| ORB15_idx_concurrentOR | 951 | 1.00 | 0.42 | 1.13 | 3.03 | -135.56 | 1.40 | 0.83 | 0.90 | 0.79 |
| ORB15_idx_concurrentOpen | 965 | 0.99 | 0.40 | 1.15 | 2.93 | -100.02 | 1.55 | 1.19 | 0.92 | 0.87 |
| ORB15_idx_firstOR | 351 | 0.79 | 0.38 | 0.56 | 1.26 | -140.86 | 1.08 | 0.48 | 0.42 | 0.53 |
| PMORB_standalone | 1388 | 0.57 | 0.46 | 1.20 | 2.87 | -109.90 | 1.17 | 0.55 | 0.77 | 0.12 |
| PMORB_addon_leg | 501 | 0.62 | 0.47 | 0.78 | 1.90 | -129.12 | 0.45 | 0.44 | 0.53 | -0.06 |
| ORB15_plus_PMaddon | 1909 | 1.03 | 0.49 | 1.99 | 4.88 | -135.73 | 1.76 | 1.36 | 1.60 | 0.92 |
| TORB_fallback | 411 | 0.33 | 0.44 | 0.23 | 0.58 | -125.20 | 0.36 | 0.18 | 0.09 | 0.63 |
| ref_ORB15_idxdays | 979 | 1.11 | 0.40 | 1.30 | 3.16 | -147.29 | 1.74 | 1.41 | 1.07 | 0.90 |
| ref_ORB15 | 1408 | 1.17 | 0.41 | 1.78 | 4.37 | -147.29 | 1.70 | 1.29 | 1.48 | 1.00 |

DEV per-year Sharpe and correlations of the nominees (`diag.py`; 2018 = Oct-Dec only, 2024 = H1):

| | ORB15 | NA_chk30_vwap1 | ORB15_NR4 | MIM_pc1400_gtmed |
|---|---|---|---|---|
| 2018 | 4.78 | 0.63 | -2.07 | -3.74 |
| 2019 | 2.47 | 1.02 | 2.74 | 1.63 |
| 2020 | 1.29 | 2.15 | 1.33 | 2.52 |
| 2021 | 2.46 | 2.44 | 2.90 | 1.40 |
| 2022 | 1.70 | 3.35 | 1.87 | 0.57 |
| 2023 | 1.52 | 0.95 | 1.64 | 1.77 |
| 2024H1 | 0.74 | 1.26 | 2.57 | 1.31 |

Pairwise DEV correlations: NA30-NR4 0.32, NA30-MIM 0.42, NR4-MIM 0.16. Active-day share: ORB15 0.99, NA30 0.60, NR4 0.29, MIM 0.45.

## Nominated candidates
1. **NA_chk30_vwap1** (noise area, 30-min checks, VWAP trailing stop). DEV Sharpe 2.00, NW t 5.19, 2-tick 1.69, maxDD -88 pts, corr 0.59. It beats ORB15 on DEV (1.78) and is the best of the 4 H1 variants. All 4 H1 variants score 1.77-2.00, so the result does not depend on the parameters. The 30-min checks hold up better under costs than the 15-min ones (2-tick 1.69 vs 1.34), because there are fewer trades and the expectancy is higher (1.31 vs 0.80 pts). Weakness: 2023 Sharpe 0.95, below ORB15. It is a generalised ORB (corr 0.59), so it should replace or blend with ORB15, not be treated as independent.
2. **ORB15_NR4** (ORB15 only after a prior-day NR4). DEV Sharpe 1.98, NW t 4.91, 2-tick 1.81, maxDD -41 pts, corr 0.50, 405 trades, expectancy 2.31 pts (ORB15: 1.17). It is the most cost-robust rule here and has the strongest 2023-24H1. Caveats: it is the best of 12 filters (DSR must account for this), and it trades only 29% of days. Its sibling NR7 (Sharpe 1.87, corr 0.36) agrees with it, and the inverse WR4 fails (Sharpe 0.21), which is the monotone pattern Crabel predicts.
3. **MIM_pc1400_gtmed** (sign of PC->14:00 return held 14:00-14:25 on days with |r| > trailing-60 median). DEV Sharpe 1.30, NW t 3.16, 2-tick 1.02, corr 0.26. It is the complement candidate: low correlation, in a different time window, and positive in every full DEV year. Caveat: the effect is not monotone in the threshold (all 1.20, median 1.30, q67 1.04), so I would weight it as "unconditional MIM ex-ATC works, conditioning adds little".

## Honest negatives
- Relative-volume ("in play") filters destroy ORB15: RV >= 1 gives 0.56, >= 1.5 gives 0.06, >= 2 gives -0.42. On VN30F, high opening volume marks reversal and noise days, not trend days. TORB fallback (RV + variance) fails as well (0.24).
- Wide-range days are where ORB fails: W/median >= 1.33 gives 0.02 and WR4 gives 0.21. Narrow-range filters (W/med <= 1.0: 1.94; <= 0.75: 1.85) help, consistent with NR4/NR7.
- Gap filters do not beat the baseline (best 1.54). Small-gap days are weak (0.81).
- Index confirmation (H4) does not reduce false breakouts. On index days, concurrent confirmation gives 1.13/1.15 against 1.30 for unfiltered ORB15 on the same days, and the first-breakout filter gives 0.56. The futures lead the cash index, so waiting for the index only delays entries.
- Morning-to-afternoon momentum (H3b) fails: Sharpe 0.19-0.77 with large drawdowns (-200 to -395 pts), negative in 2023-24.
- Afternoon ORB (H5) standalone has Sharpe 1.20 with corr 0.12, but 2-tick 0.78, 2023+ 0.55 and 2024H1 negative. As an add-on to ORB15 the leg alone gives 0.79 (corr -0.06). The combination ORB15+add-on reaches 1.99 against 1.78, but at 2 ticks it gives 1.60 against 1.48 and 2023+ is 1.36 against 1.29. This is a marginal improvement, not nominated, but the committee could consider it as a diversifier in blending.
- The 2018 stub (about 50 sessions) is negative for NR4 and MIM. It is too short to matter, but noted.
