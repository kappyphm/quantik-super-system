# Risk & Validation Committee: VERDICT (VN30F1M, research round 1)

Scope: 12 candidates from desks A (intraday), B (risk), C (structural) plus 2 portfolios. DEV = sessions 2018-10-22 .. 2024-06-28 (n=1,417). HOLDOUT = sessions 2024-07-01 .. 2026-12-07 (n=608). The committee evaluated the holdout once, after the DEV gates, portfolio weights and Monte Carlo design were fixed. Nothing was re-tuned after the holdout run. All P&L is in index points per contract (1 pt = 100,000 VND), net of `rt_cost(1)` unless stated. Sharpe is daily × √252 including zero days. NW t uses 5 lags.

Code (all in `desks/committee/`): `recompute.py` rebuilds every candidate from the desks' own code and checks it against the registry (max |diff| = 0.0000 for all 12, plus the PM add-on leg); `gates.py` computes G1-G5, DSR and PBO; `portfolio_mc.py` builds the portfolios and the Monte Carlo; `diag_extra.py` computes paired tests against ORB15; `tables.py` renders the tables below. Outputs: `gates.json`, `pmc.json`, `diag_extra.json`, `tables.md`.

## Gate definitions as applied
- **G1 DEV:** NW t ≥ 3 and Sharpe above a threshold relevant to the baseline. ORB-type variants (ORB30, noise area, NR4, PM add-on, c10, a_orw, c10_orw) replace ORB15, so they must beat ORB15's DEV Sharpe of 1.78. Non-ORB sleeves (MIM, C2, O4, O9) must reach max(1.0, ρ·SR_ORB15), which is the condition for adding them to raise portfolio Sharpe; every ρ is ≤ 0.26, so the threshold is 1.0. ORB15 itself is the incumbent and needs ≥ 1.0.
- **G2 DSR ≥ 0.95** (Bailey & López de Prado 2014), computed on DEV daily P&L with skew and kurtosis. The variance is the cross-trial variance of annualised DEV Sharpe over the counted trials: V = 1.654 (sd 1.29). Counted trials: N = 88. Exclusions (23 series, all pure sensitivity re-runs of an already counted rule): the 18 `risk_exec__*` series (cost 0/2/3 and latency 1/5/10 of rules a, c10, c10_orw, a_orw, c10_vt_ewma), the 3 `risk_decay__*` pause overlays, and `risk_exit__c10_R1_1min` / `risk_exit__c10_R2_1min` (1-min execution realism checks of c10). Also reported: N = 111 (everything registered) and N_cl = 32. N_cl comes from average-linkage hierarchical clustering of the 88 DEV return series with distance 1-ρ, cut at 0.5; clustering all 111 gives 33. One cluster holds 27 ORB15 variants.
- **G3 PBO < 0.2** by CSCV (S = 16, 12,870 splits) on DEV, required both within the candidate's family and over all 88 trials. Where the unfiltered, unscaled or baseline-exit ORB15 was the null choice (orbfilter, risk_exit, risk_size, pmorb), ORB15 is added to the family.
- **G4 manual execution:** DEV Sharpe ≥ 1.0 with every entry and exit filled 5 minutes late (the 1-min open at T+5, which is the next 5-min bar open; this matches the desk-risk 1-min method within 0.02 Sharpe) and 2 ticks of slippage per side. Scheduled 14:25 exits are unchanged. Overnight and calendar rules enter at the ATC price instead of the 14:25 open, and overnight rules exit at the 09:05 open instead of 09:00.
- **G5 HOLDOUT:** Sharpe > 0, NW t ≥ 1.5, and holdout Sharpe ≥ 0.4 × DEV Sharpe.

## 1. Tables: gates, DSR, PBO, holdout, paired tests, portfolios, Monte Carlo
Gate string = G1..G5, where 1 = pass.

| candidate | G1 DEV SR / NW t (thr) | G2 DSR N=88 | G3 PBO fam / all | G4 SR lat5+2t (DEV) | G5 HO SR / NW t / ratio | verdict gates |
|---|---|---|---|---|---|---|
| ORB15 (ref) | 1.78 / 4.37 (>1.00) PASS | 0.000 FAIL | 0.475 / 0.033 FAIL | 1.40 PASS | 1.58 / 2.52 / 0.89 PASS | 10011 |
| ORB30 | 1.97 / 4.64 (>1.78) PASS | 0.001 FAIL | 0.475 / 0.033 FAIL | 1.38 PASS | 0.76 / 1.31 / 0.38 FAIL | 10010 |
| NA_chk30_vwap1 | 1.99 / 5.19 (>1.78) PASS | 0.001 FAIL | 0.286 / 0.033 FAIL | 1.45 PASS | 0.16 / 0.29 / 0.08 FAIL | 10010 |
| ORB15_NR4 | 1.97 / 4.91 (>1.78) PASS | 0.000 FAIL | 0.258 / 0.033 FAIL | 1.81 PASS | 0.69 / 1.08 / 0.35 FAIL | 10010 |
| MIM_pc1400_gtmed | 1.30 / 3.16 (>1.00) PASS | 0.000 FAIL | 0.227 / 0.033 FAIL | 0.97 FAIL | 0.41 / 0.70 / 0.31 FAIL | 10000 |
| ORB15+PMaddon | 1.99 / 4.88 (>1.78) PASS | 0.001 FAIL | 0.005 / 0.033 PASS | 1.60 PASS | 1.70 / 2.74 / 0.86 PASS | 10111 |
| c10_orw | 2.34 / 6.02 (>1.78) PASS | 0.007 FAIL | 0.105 / 0.033 PASS | 1.95 PASS | 1.64 / 2.54 / 0.70 PASS | 10111 |
| a_orw | 2.25 / 5.90 (>1.78) PASS | 0.003 FAIL | 0.105 / 0.033 PASS | 1.90 PASS | 1.32 / 2.15 / 0.59 PASS | 10111 |
| c10 | 2.03 / 5.16 (>1.78) PASS | 0.001 FAIL | 0.282 / 0.033 FAIL | 1.50 PASS | 1.96 / 2.97 / 0.97 PASS | 10011 |
| C2 Tue+Wed [contam.] | 1.31 / 3.23 (>1.00) PASS | 0.000 FAIL | 0.382 / 0.033 FAIL | 1.30 PASS | 2.38 / 3.44 / 1.82 PASS | 10011 |
| O4 trend-up overnight | 1.13 / 2.67 (>1.00) FAIL | 0.000 FAIL | 0.056 / 0.033 PASS | 0.90 FAIL | 0.78 / 1.35 / 0.69 FAIL | 00100 |
| O9 [post-hoc] | 1.38 / 3.10 (>1.00) PASS | 0.000 FAIL | 0.056 / 0.033 PASS | 0.68 FAIL | 0.82 / 1.42 / 0.59 FAIL | 10100 |

### DSR detail (DEV; SR0* is the annualised hurdle)

| candidate | DSR N=88 (SR0* 3.20) | DSR N=111 | DSR N_cl=32 (SR0* 2.70) | sens: DSR V0, N=88 (SR0* 1.05) | sens: DSR V0, N=32 |
|---|---|---|---|---|---|
| ORB15 (ref) | 0.000 | 0.000 | 0.008 | 0.973 | 0.991 |
| ORB30 | 0.001 | 0.000 | 0.028 | 0.992 | 0.998 |
| NA_chk30_vwap1 | 0.001 | 0.000 | 0.027 | 0.995 | 0.999 |
| ORB15_NR4 | 0.000 | 0.000 | 0.012 | 0.998 | 1.000 |
| MIM_pc1400_gtmed | 0.000 | 0.000 | 0.000 | 0.728 | 0.841 |
| ORB15+PMaddon | 0.001 | 0.001 | 0.034 | 0.992 | 0.998 |
| c10_orw | 0.007 | 0.004 | 0.151 | 1.000 | 1.000 |
| a_orw | 0.003 | 0.001 | 0.094 | 1.000 | 1.000 |
| c10 | 0.001 | 0.000 | 0.038 | 0.996 | 0.999 |
| C2 Tue+Wed [contam.] | 0.000 | 0.000 | 0.001 | 0.728 | 0.838 |
| O4 trend-up overnight | 0.000 | 0.000 | 0.000 | 0.572 | 0.711 |
| O9 [post-hoc] | 0.000 | 0.000 | 0.001 | 0.773 | 0.868 |

### PBO (CSCV, S=16, 12,870 splits, DEV)

| set | n strategies | PBO | median OOS SR of IS-best | P(OOS SR<0) | slope OOS~IS |
|---|---|---|---|---|---|
| ALL_primary | 88 | 0.033 | 1.94 | 0.003 | -0.34 |
| ALL_111 | 111 | 0.020 | 2.51 | 0.000 | -0.57 |
| baseline | 2 | 0.475 | 1.89 | 0.000 | -0.78 |
| intraday_mim | 6 | 0.227 | 1.07 | 0.011 | -0.74 |
| intraday_noisearea | 4 | 0.286 | 1.95 | 0.000 | -1.07 |
| intraday_orbfilter | 13 | 0.258 | 1.63 | 0.000 | -0.81 |
| intraday_orbidx | 3 | 0.961 | 1.08 | 0.018 | -0.93 |
| intraday_pmorb | 4 | 0.005 | 1.95 | 0.000 | -0.80 |
| risk_exit | 9 | 0.282 | 1.88 | 0.000 | -0.80 |
| risk_size | 11 | 0.105 | 2.21 | 0.000 | -0.78 |
| structural_H1 | 10 | 0.056 | 1.10 | 0.015 | -0.91 |
| structural_H2 | 10 | 0.000 | 0.23 | 0.292 | -0.73 |
| structural_H3 | 8 | 0.724 | 0.14 | 0.374 | -0.69 |
| structural_H4 | 3 | 0.382 | 1.14 | 0.047 | -0.78 |
| structural_H5 | 8 | 0.084 | 0.60 | 0.111 | -0.52 |

### Holdout detail (sessions 2024-07-01 .. 2026-12-07, n=608)

| candidate | HO SR | NW t | SR 2-tick | SR lat5+2t (NW t) | ann pts | maxDD pts | SR 2024H2 / 2025 / 2026 | DEV ann pts / maxDD |
|---|---|---|---|---|---|---|---|---|
| ORB15 (ref) | 1.58 | 2.52 | 1.35 | 1.12 (1.80) | 338 | -109 | 0.3 / 2.32 / 1.22 | 294 / -147 |
| ORB30 | 0.76 | 1.31 | 0.53 | 0.48 (0.86) | 162 | -176 | 0.51 / 1.05 / 0.53 | 328 / -117 |
| NA_chk30_vwap1 | 0.16 | 0.29 | -0.08 | -0.44 (-0.81) | 28 | -260 | 0.22 / 0.49 / -0.28 | 263 / -88 |
| ORB15_NR4 | 0.69 | 1.08 | 0.56 | 0.01 (0.02) | 67 | -113 | 0.39 / 1.16 / 0.32 | 166 / -41 |
| MIM_pc1400_gtmed | 0.41 | 0.70 | 0.21 | 0.02 (0.04) | 50 | -119 | -1.69 / 0.9 / 0.26 | 107 / -115 |
| ORB15+PMaddon | 1.70 | 2.74 | 1.42 | 1.25 (2.00) | 400 | -134 | 1.77 / 2.18 / 1.27 | 349 / -136 |
| c10_orw | 1.64 | 2.54 | 1.39 | 1.15 (1.77) | 335 | -161 | 1.22 / 1.8 / 1.71 | 404 / -76 |
| a_orw | 1.32 | 2.15 | 1.06 | 0.75 (1.23) | 259 | -111 | 0.48 / 1.74 / 1.26 | 386 / -71 |
| c10 | 1.96 | 2.97 | 1.71 | 1.46 (2.16) | 387 | -142 | 1.2 / 2.54 / 1.71 | 302 / -129 |
| C2 Tue+Wed [contam.] | 2.38 | 3.44 | 2.33 | 2.60 (3.72) | 471 | -141 | 1.74 / 2.38 / 2.72 | 178 / -161 |
| O4 trend-up overnight | 0.78 | 1.35 | 0.55 | 1.13 (1.63) | 95 | -88 | -0.46 / 0.6 / 1.41 | 79 / -154 |
| O9 [post-hoc] | 0.82 | 1.42 | 0.64 | 0.93 (1.67) | 107 | -139 | -2.14 / 0.97 / 1.49 | 99 / -132 |

### Paired difference versus ORB15 (daily P&L difference, NW t)

| candidate | DEV pts/yr (t) | HOLDOUT pts/yr (t) |
|---|---|---|
| c10_orw | +110 (1.86) | -3 (-0.03) |
| a_orw | +93 (2.36) | -79 (-1.20) |
| c10 | +8 (0.18) | +50 (0.60) |
| ORB15+PMaddon | +55 (1.90) | +63 (1.02) |
| NA_chk30_vwap1 | -31 (-0.55) | -310 (-2.86) |
| ORB15_NR4 | -127 (-2.28) | -271 (-2.23) |
| ORB30 | +35 (0.83) | -176 (-2.49) |

### Portfolios

| portfolio | weights (contracts) | DEV SR / NW t | DSR N=90 / N_cl=34 / V0 | DEV lat5+2t | HO SR / NW t / ratio | HO 2-tick | HO lat5+2t | HO maxDD | HO SR 2024H2/2025/2026 |
|---|---|---|---|---|---|---|---|---|---|
| P1_c10orw_plus_C2 | c10_orw 1.00, C2 Tue+Wed [contam.] 1.26 | 2.61 / 6.54 | 0.060 / 0.376 / 1.000 | 2.34 | 2.85 / 4.13 / 1.09 | 2.65 | 2.70 | -222 | 1.91 / 2.84 / 3.28 |
| P2_c10orw_plus_PMaddonleg | c10_orw 1.00, PMORB_addon_leg 2.44 | 2.20 / 5.79 | 0.005 / 0.085 / 0.999 | 1.91 | 1.47 / 2.38 / 0.67 | 1.20 | 1.10 | -286 | 3.19 / 1.14 / 1.45 |

### Monte Carlo (stationary block bootstrap of DEV daily P&L, mean block 10, 5,000 one-year paths of 252 sessions)

| strategy | 1y SR p5 / p50 / p95 | P(losing year) | 95% worst maxDD pts | = VND / contract | +1 tick/side: SR p50, P(loss), DD95 pts | lat5+2t: SR p50, P(loss) |
|---|---|---|---|---|---|---|
| ORB15 (ref) | 0.39 / 1.80 / 3.00 | 1.8% | -155 | -15.5 tr | 1.48, 4.5%, -169 | 1.41, 5.3% |
| c10_orw | 1.10 / 2.34 / 3.53 | 0.1% | -118 | -11.8 tr | 2.02, 0.6%, -129 | 1.94, 1.1% |
| a_orw | 1.07 / 2.27 / 3.38 | 0.1% | -108 | -10.8 tr | 1.95, 0.6%, -121 | 1.91, 0.9% |
| ORB15+PMaddon | 0.60 / 1.99 / 3.29 | 1.1% | -148 | -14.8 tr | 1.58, 3.3%, -168 | 1.60, 2.9% |
| c10 | 0.66 / 2.04 / 3.26 | 0.9% | -134 | -13.4 tr | 1.70, 2.5%, -148 | 1.49, 4.2% |
| C2 Tue+Wed [contam.] | -0.12 / 1.35 / 2.86 | 6.9% | -180 | -18.0 tr | 1.27, 8.3%, -182 | 1.35, 6.2% |
| P1_c10orw_plus_C2 | 1.30 / 2.64 / 3.91 | 0.1% | -180 | -18.0 tr | 2.37, 0.2%, -191 | 2.37, 0.2% |
| P2_c10orw_plus_PMaddonleg | 0.86 / 2.17 / 3.57 | 0.4% | -164 | -16.4 tr | 1.77, 1.6%, -193 | 1.88, 1.0% |

## 2. Reading the gates

**G2 fails for every candidate, ORB15 included.** With 88 counted trials and a cross-trial Sharpe sd of 1.29, the expected maximum Sharpe under the null is SR0* = 3.20 (2.70 with N_cl = 32). The best DEV Sharpe in the registry is 2.34 (c10_orw). The variance is large because the registry mixes very different families, from lead-lag fades at about −3.5 to ORB variants at about +2.0. So the prescribed G2 asks "is this Sharpe larger than the luckiest of 88 draws from a population this dispersed?", and none is. Two sensitivity checks, reported but **not** used to pass anyone:
- With V0 = 252/T, the sampling variance of a Sharpe estimate when every true Sharpe is 0, SR0* = 1.05. Every ORB-type candidate then has DSR ≥ 0.97. MIM, C2, O4 and O9 still fail (0.57-0.87).
- Inside the 27-member ORB cluster (V = 0.079, SR0* = 0.57), c10_orw, a_orw, ORB15+PMaddon and c10 all reach DSR 1.000. This only shows that the ORB family as a whole is not noise. It does not show that any single variant beats ORB15.

**G3:** over all trials PBO is low (0.033): the in-sample-best trial usually stays good out of sample, because the ORB family dominates. Within families, the ORB filters (0.258), noise area (0.286), exits (0.282), MIM (0.227), calendar (0.382), index confirmation (0.961) and carry (0.724) are overfit-prone. The OOS-on-IS slope is negative in every family. risk_size (0.105) and pmorb (0.005) pass. pmorb passes mechanically: the combination contains ORB15 and so dominates its own legs. ORB15 itself fails only because the "baseline" family has 2 members (ORB15 vs ORB30), and on DEV the choice between them is a coin flip (0.475). The holdout then settled it clearly for ORB15: ORB30 trails it by 176 pts/yr, NW t −2.49.

**The holdout is where the desks' DEV improvements went.** Paired against ORB15 (table above), no variant beats ORB15 significantly on the holdout. c10_orw's DEV advantage of +110 pts/yr becomes −3 pts/yr. a_orw goes from +93 to −79. NR4 (−271, t −2.23), noise area (−310, t −2.86) and ORB30 (−176, t −2.49) are significantly worse than plain ORB15. The sizing overlays did lower DEV drawdown (−76 against −147), but on the holdout c10_orw's maxDD (−161) is larger than ORB15's (−109).

## 3. Holdout results of the strongest candidates (no candidate is VALIDATED)
- ORB15 (reference): holdout SR 1.58, NW t 2.52, 2-tick 1.35, 5-min late + 2-tick 1.12. By year: 2024H2 0.30, 2025 2.32, 2026 1.22.
- c10_orw: 1.64 / 2.54; 2-tick 1.39; late + 2-tick 1.15; maxDD −161.
- ORB15+PMaddon: 1.70 / 2.74; 2-tick 1.42; late + 2-tick 1.25.
- c10 (ATR trail, no sizing): 1.96 / 2.97; late + 2-tick 1.46. It fails G3 (exit-family PBO 0.282).
- a_orw: 1.32 / 2.15; late + 2-tick 0.75.
- C2 Tue+Wed: 2.38 / 3.44. **Not admissible**: the hypothesis came from research that had already seen 2024-2026.

## 4. Portfolios (weights fixed on DEV: inverse DEV volatility, ORB sleeve = 1 contract)
No sleeve is VALIDATED, so both portfolios are built from the best-evidence sleeves and are themselves **not validated** (G2 fails). Overlap: c10_orw, a_orw, ORB15+PMaddon and c10 all take the same ORB15 entry and cannot be stacked, so each portfolio uses one ORB sleeve (c10_orw, the best DEV risk-adjusted). NR4 and noise area were rejected and are not used.
- **P1 = c10_orw + 1.26 × C2.** DEV SR 2.61, NW t 6.54, corr −0.03. Holdout SR 2.85, NW t 4.13, late + 2-tick 2.70, maxDD −222. Because of C2 this holdout is **contaminated** and is not evidence.
- **P2 = c10_orw + 2.44 × PM add-on leg.** The leg trades 13:15-14:25 only when the baseline ORB15 morning trade is flat; positions can add when c10's trailing exit holds longer than ORB15's stop. DEV SR 2.20, NW t 5.79. Holdout SR 1.47, NW t 2.38, ratio 0.67, late + 2-tick 1.10, maxDD −286. The holdout Sharpe is **below c10_orw alone (1.64)**: the leg (holdout SR 0.60) diluted the portfolio, and 2.44 contracts on a weak sleeve deepened the drawdown.
- Both portfolios count as 2 more trials: DSR with N = 90 is 0.060 (P1) and 0.005 (P2), so both fail.

## 5. Monte Carlo
Headline (DEV bootstrap, 1-year paths):
- ORB15: median SR 1.80 (p5 0.39); P(losing year) 1.8%; 95% worst DD −155 pts = −15.5 million VND per contract. With +1 tick: P(loss) 4.5%, DD −169 pts.
- c10_orw: 2.34 (p5 1.10); 0.1%; −118 pts = −11.8 million VND. With +1 tick: 0.6%.
- P1: 2.64; 0.1%; −180 pts.
- P2: 2.17; 0.4%; −164 pts.
- C2: 1.35 (p5 −0.12); 6.9%; −180 pts.

Method: block bootstrap of DEV daily P&L. It assumes the DEV mean persists, so it is **optimistic**. On the holdout, c10_orw's realised maxDD (−161 pts) was already worse than its bootstrap 95% worst one-year DD (−118), and P2's (−286) was worse than −164. For risk budgeting, treat the bootstrap DD as a floor and use at least 1.5× it.

## 6. Final classification
| candidate | class | reason |
|---|---|---|
| ORB15 (baseline__ORB15) | EXPERIMENTAL (reference rule) | Fails G2 (DSR 0.000; 0.97 only under the V0 sensitivity) and G3 (2-member family coin flip). Passes the holdout (1.58 / 2.52) and manual execution (1.12 HO). It remains the reference that every variant must beat. |
| risk_size__c10_orw | EXPERIMENTAL | Passes G1, G3, G4, G5; fails G2. No holdout gain over ORB15 (−3 pts/yr). |
| intraday_pmorb__ORB15_plus_PMaddon | EXPERIMENTAL | Passes G1, G3 (mechanically), G4, G5; fails G2. Holdout +63 pts/yr over ORB15, t 1.02, not significant. |
| risk_size__a_orw | EXPERIMENTAL | Passes G1, G3, G4, G5; fails G2. Holdout below ORB15 (−79 pts/yr); late + 2-tick holdout 0.75. |
| risk_exit__c10 | EXPERIMENTAL | Best clean holdout (1.96 / 2.97), but fails G2 and G3 (PBO 0.282: the exit choice is not robust in-sample). |
| structural_H4__C2_long_tuewed | EXPERIMENTAL (contaminated) | Fails G2 and G3 (0.382); its holdout pass (2.38) cannot count. Needs a fresh out-of-sample period (from 2027) before any upgrade. |
| baseline__ORB30 | REJECTED | Holdout 0.76 / 1.31, ratio 0.38; significantly worse than ORB15 on the holdout. |
| intraday_noisearea__NA_chk30_vwap1 | REJECTED | Holdout 0.16 / 0.29; late + 2-tick −0.44. |
| intraday_orbfilter__ORB15_NR4 | REJECTED | Holdout 0.69 / 1.08, ratio 0.35; late + 2-tick holdout 0.01. |
| intraday_mim__MIM_pc1400_gtmed | REJECTED | Fails G4 (0.97) and G5 (0.41 / 0.70). |
| structural_H1__O4_long_trendup | REJECTED | Fails G1 (t 2.67), G4 (0.90) and G5 (0.78 / 1.35). |
| structural_H1__O9_long_intrapos_POSTHOC | REJECTED | Post-hoc; fails G4 (0.68) and G5 (0.82 / 1.42). |
| Portfolios P1, P2 | not validated | G2 fails; P1's holdout is contaminated; P2 underperforms its own ORB sleeve on the holdout. |

**VALIDATED: none.**

## 7. Honest overall assessment against the old desk
- The old desk published ORB15 as the only validated rule. Under this committee's protocol (88 counted trials, DSR with cross-trial variance, family PBO), **ORB15 would not earn the "validated" label either**. Its out-of-sample record is real but moderate: holdout SR 1.58, NW t 2.52, falling to 1.12 for a manual follower with 5-minute delay and 2-tick slippage, with a weak 2024H2 (0.30). Its old label claimed more than the evidence supports. It is the best-supported rule we have, not a validated one.
- This round's DEV "improvements" over ORB15 (ATR trail, OR-width sizing, NR4, noise area, ORB30) **did not survive the holdout as improvements**. The two that kept up with ORB15 (c10_orw, ORB15+PMaddon) are statistically indistinguishable from it out of sample. c10 has the best clean holdout but failed in-sample robustness. Nothing in this round justifies replacing ORB15 as the displayed rule. If the product wants to show an alternative, c10 and c10_orw can sit in the library marked "chưa kiểm định".
- Daily trend signal (shown as a signal in PR 69): the closest registered test, O4 (overnight long when the 20-day trend is up), is REJECTED (DEV t 2.67; holdout 0.78 / 1.35; fails manual execution at 0.90). The daily carry rules (H3) and post-extreme-day rules (H5) also failed. This committee did not test the exact PR 69 rule, but nothing in the registry supports showing a daily trend reading as a trading **signal**. At most it can be shown as market context, marked "chưa kiểm định", with no entry or exit implied.
- The only effect with a strong holdout, Tue+Wed long (C2), is contaminated by prior research. It needs out-of-sample data collected from now on, frozen as written, before it can be considered.
- Recommendation to the reviewers (Khánh/Long): publish no rule as "validated". Keep ORB15 as the reference rule with an evidence card that states its holdout numbers and the failed DSR. Put c10_orw, c10, ORB15+PMaddon and C2 in the library as "chưa kiểm định". Start the decay monitor (rolling 250-day Sharpe and CUSUM, literature §3.8) on ORB15 and c10 with today's rules frozen. Re-convene when 12 more months of untouched data exist.

## Deliverable notes
- `strategy_cards.json` holds 26 cards in the TermDefinition schema: 12 candidates, 7 rejected families worth teaching, and 7 validation concepts. There is one extra field, `kind`: strategy, family or concept. Concept cards carry `status: "validated"` to mean the method is established, and their evidence fields are null. Family cards show the DEV evidence of one representative member and the family PBO; their holdout fields are null.
- No strategy card has `status: "validated"`.
