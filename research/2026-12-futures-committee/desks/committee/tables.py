"""Render markdown tables for VERDICT.md from gates.json / pmc.json / diag_extra.json."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
G = json.load(open(f"{H}/gates.json")); P = json.load(open(f"{H}/pmc.json")); X = json.load(open(f"{H}/diag_extra.json"))
pf = lambda b: "PASS" if b else "FAIL"
SHORT = {"baseline__ORB15": "ORB15 (ref)", "baseline__ORB30": "ORB30", "intraday_noisearea__NA_chk30_vwap1": "NA_chk30_vwap1",
 "intraday_orbfilter__ORB15_NR4": "ORB15_NR4", "intraday_mim__MIM_pc1400_gtmed": "MIM_pc1400_gtmed", "intraday_pmorb__ORB15_plus_PMaddon": "ORB15+PMaddon",
 "risk_size__c10_orw": "c10_orw", "risk_size__a_orw": "a_orw", "risk_exit__c10": "c10", "structural_H4__C2_long_tuewed": "C2 Tue+Wed [contam.]",
 "structural_H1__O4_long_trendup": "O4 trend-up overnight", "structural_H1__O9_long_intrapos_POSTHOC": "O9 [post-hoc]"}
o = []
o.append("| candidate | G1 DEV SR / NW t (thr) | G2 DSR N=88 | G3 PBO fam / all | G4 SR lat5+2t (DEV) | G5 HO SR / NW t / ratio | verdict gates |")
o.append("|---|---|---|---|---|---|---|")
for k, v in G["cands"].items():
    o.append(f"| {SHORT[k]} | {v['dev_sr']:.2f} / {v['dev_nwt']:.2f} (>{v['g1_thr']:.2f}) {pf(v['G1'])} | {v['dsr_Nprim']:.3f} {pf(v['G2'])} | {v['pbo_family']:.3f} / {v['pbo_all']:.3f} {pf(v['G3'])} | {v['dev_sr_lat5_t2']:.2f} {pf(v['G4'])} | {v['ho_sr']:.2f} / {v['ho_nwt']:.2f} / {v['ho_ratio']:.2f} {pf(v['G5'])} | {''.join('1' if v[g] else '0' for g in ['G1','G2','G3','G4','G5'])} |")
o.append("\n### DSR detail (DEV; SR0* is the annualised hurdle)\n")
o.append("| candidate | DSR N=88 (SR0* 3.20) | DSR N=111 | DSR N_cl=32 (SR0* 2.70) | sens: DSR V0, N=88 (SR0* 1.05) | sens: DSR V0, N=32 |")
o.append("|---|---|---|---|---|---|")
for k, v in G["cands"].items():
    o.append(f"| {SHORT[k]} | {v['dsr_Nprim']:.3f} | {v['dsr_Nall']:.3f} | {v['dsr_Ncl']:.3f} | {v['dsr_V0_Nprim']:.3f} | {v['dsr_V0_Ncl']:.3f} |")
o.append("\n### PBO (CSCV, S=16, 12,870 splits, DEV)\n")
o.append("| set | n strategies | PBO | median OOS SR of IS-best | P(OOS SR<0) | slope OOS~IS |")
o.append("|---|---|---|---|---|---|")
for k, v in G["pbo"].items():
    o.append(f"| {k} | {v['n']} | {v['pbo']:.3f} | {v['oos_sr_of_is_best_median']:.2f} | {v['p_oos_loss']:.3f} | {v['slope']:.2f} |")
o.append("\n### Holdout detail (sessions 2024-07-01 .. 2026-12-07, n=608)\n")
o.append("| candidate | HO SR | NW t | SR 2-tick | SR lat5+2t (NW t) | ann pts | maxDD pts | SR 2024H2 / 2025 / 2026 | DEV ann pts / maxDD |")
o.append("|---|---|---|---|---|---|---|---|---|")
for k, v in G["cands"].items():
    y = v["ho_by_year"]
    o.append(f"| {SHORT[k]} | {v['ho_sr']:.2f} | {v['ho_nwt']:.2f} | {v['ho_sr_t2']:.2f} | {v['ho_sr_lat5_t2']:.2f} ({v['ho_nwt_lat5_t2']:.2f}) | {v['ho_ann_pts']:.0f} | {v['ho_mdd']:.0f} | {y['2024']} / {y['2025']} / {y['2026']} | {v['dev_ann_pts']:.0f} / {v['dev_mdd']:.0f} |")
o.append("\n### Paired difference versus ORB15 (daily P&L difference, NW t)\n")
o.append("| candidate | DEV pts/yr (t) | HOLDOUT pts/yr (t) |"); o.append("|---|---|---|")
for k, v in X["paired"].items():
    o.append(f"| {SHORT[k]} | {v['diff_dev_ann']:+.0f} ({v['diff_dev_nwt']:.2f}) | {v['diff_ho_ann']:+.0f} ({v['diff_ho_nwt']:.2f}) |")
o.append("\n### Portfolios\n")
o.append("| portfolio | weights (contracts) | DEV SR / NW t | DSR N=90 / N_cl=34 / V0 | DEV lat5+2t | HO SR / NW t / ratio | HO 2-tick | HO lat5+2t | HO maxDD | HO SR 2024H2/2025/2026 |")
o.append("|---|---|---|---|---|---|---|---|---|---|")
for k, v in P["portfolios"].items():
    w = ", ".join(f"{SHORT.get(a, a.split('__')[1])} {b:.2f}" for a, b in v["weights"].items()); y = v["ho_by_year"]
    o.append(f"| {k} | {w} | {v['dev_sr']:.2f} / {v['dev_nwt']:.2f} | {v['dsr_Nprim']:.3f} / {v['dsr_Ncl']:.3f} / {v['dsr_V0']:.3f} | {v['dev_sr_lat5_t2']:.2f} | {v['ho_sr']:.2f} / {v['ho_nwt']:.2f} / {v['ho_ratio']:.2f} | {v['ho_sr_t2']:.2f} | {v['ho_sr_lat5_t2']:.2f} | {v['ho_mdd']:.0f} | {y['2024']} / {y['2025']} / {y['2026']} |")
o.append("\n### Monte Carlo (stationary block bootstrap of DEV daily P&L, mean block 10, 5,000 one-year paths of 252 sessions)\n")
o.append("| strategy | 1y SR p5 / p50 / p95 | P(losing year) | 95% worst maxDD pts | = VND / contract | +1 tick/side: SR p50, P(loss), DD95 pts | lat5+2t: SR p50, P(loss) |")
o.append("|---|---|---|---|---|---|---|")
for k, v in P["mc"].items():
    b, s, l = v["base"], v["cost_shock_+1tick"], v["lat5_2tick"]
    o.append(f"| {SHORT.get(k, k)} | {b['sr_p5']:.2f} / {b['sr_p50']:.2f} / {b['sr_p95']:.2f} | {b['p_losing_year']*100:.1f}% | {b['dd95_pts']:.0f} | {b['dd95_vnd']/1e6:.1f} tr | {s['sr_p50']:.2f}, {s['p_losing_year']*100:.1f}%, {s['dd95_pts']:.0f} | {l['sr_p50']:.2f}, {l['p_losing_year']*100:.1f}% |")
open(f"{H}/tables.md", "w").write("\n".join(o) + "\n"); print("\n".join(o))
