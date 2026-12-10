# Short-horizon edge in VN30F1M: literature survey, hypotheses, validation, sizing

Scope: VN30F1M, retail-accessible, OHLCV 1/5-min + daily (F1M, F2M, VN30 index) since 2018-10. Round-trip cost = 2 x (0.057 + 0.1) = **0.314 pt, about 1.9 bp at 1,650**. Every rule below is flat by 14:25 unless it says it holds overnight. "Last 30 min of continuous trading" means 14:00-14:30. Time-of-day τ counts **trading minutes** from 09:00, so the lunch break is skipped.

Verification note: WebFetch could not reach most PDF hosts from this session, so the details come from abstracts, repository records and secondary summaries found with WebSearch. Items marked **[unverified]** were not confirmed in the primary text.

---

## 1. Ranked testable hypotheses

Ranking criteria: (a) closeness to the mechanism that already survived (ORB15), (b) gross edge per trade large compared with 1.9 bp, (c) n large enough to test.

### H1. Noise-area breakout with a VWAP trailing stop
- **Source:** Zarattini, C., Aziz, A., Barbon, A. (2024/2025), "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)", Swiss Finance Institute RP 24-97, SSRN 4824172. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4824172 ; https://ideas.repec.org/p/chf/rpseri/rp2497.html . Reported result: SPY 2007-2024, net 19.6% a year, Sharpe 1.33. It enters as soon as there is an abnormal demand/supply imbalance and exits on dynamic trailing stops.
- **Mechanism:** Order-flow imbalance and hedging-driven trend days. A move beyond the usual range for that time of day carries information, where a move inside the range is noise.
- **Rule** (parameters from the paper as described by the authors' slide deck and public replications; exact formulas **[unverified]**):
  - σ(τ) = mean over the previous **14** days of |Close(d,τ)/Open(d) − 1|.
  - UB(τ) = max(Open_t, Close_{t−1})·(1+σ(τ)); LB(τ) = min(Open_t, Close_{t−1})·(1−σ(τ)). Volatility multiplier = 1.
  - Check only on bars ending at :00 and :30.
  - Long if the 30-min-boundary close is above UB; short if it is below LB.
  - Long exit when price < max(UB, VWAP). Short exit when price > min(LB, VWAP). VWAP is built from the session's 1-min typical price × volume.
  - Flat at 14:25.
- **Expected sign:** positive.
- **Transfer to VN30F:** It is a generalised ORB with a time-varying band, so it is the closest relative of ORB15, our only survivor. The gap-adjusted bands deal with the overnight drift. The risk is that a public replication found the noise-band trailing exit the weakest exit on futures (TradingView/QuantConnect replications [unverified]). The ±7% limit rarely binds intraday.

### H2. Unconditional overnight long (ATC → next 09:15)
- **Source:** Lou, D., Polk, C., Skouras, S. (2019), "A tug of war: Overnight versus intraday expected returns", JFE 134(1):192-213. https://personal.lse.ac.uk/polk/research/TugOfWar.pdf . Clientele effects: individuals trade at the open, institutions trade during the day.
- **Mechanism:** Overnight risk premium and retail opening demand. In-house drift is +5 bp/day overnight (t 3.9).
- **Rule:** Buy 1 unit at the 14:45 ATC price and sell at the 09:15 bar close the next day. Roll on expiry week to the next contract at the ATC before expiry. No parameters.
- **Expected sign:** positive. Gross ≈ 5 bp against 1.9 bp cost plus the overnight fee.
- **Transfer:** The drift is our own finding, so this is a tradability test, not a discovery. The key risk is gap risk up to the ±7% limit. Must be tested net of the overnight position fee and roll.

### H3. End-of-day reversal used to condition H2
- **Source:** Baltussen, G., Da, Z., Soebhag, A., "End-of-Day Reversal", working paper. https://www3.nd.edu/~zda/EOD.pdf . Large last-half-hour moves reverse over the next day, attributed to closing-auction price pressure. Reported effect: 3.78-6.86 bp/day, cross-sectional US stocks.
- **Mechanism:** Liquidity provision against non-informational closing flow. The ATC is exactly that kind of flow.
- **Rule:** r_EOD = ln(ATC price / price at 14:00). z = r_EOD / σ_EOD, where σ_EOD is the std of r_EOD over the prior 60 days. If z < −1: go long ATC → 09:15. If z > +1: stay flat, which skips the overnight long. Thresholds ±1σ are fixed a priori; this is our choice, not taken from the paper.
- **Expected sign:** returns after down-closes greater than after up-closes.
- **Transfer:** The paper's evidence is cross-sectional for stocks, so an index-level result is not implied. The ATC in VN30F is small and retail-heavy, so price pressure is plausible.

### H4. Conditional market intraday momentum (last 30 min)
- **Sources:**
  - Gao, L., Han, Y., Li, S.Z., Zhou, G. (2018), "Market intraday momentum", JFE 129(2):394-414, doi:10.1016/j.jfineco.2018.05.009. https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414 . Predictability rises with volatility and volume.
  - Baltussen, G., Da, Z., Lammers, S., Martens, M. (2021), "Hedging demand and market intraday momentum", JFE 142(1):377-403. https://www3.nd.edu/~zda/intramom.pdf . Found in more than 60 futures; driven by gamma hedging.
  - Li, Z., Sakkas, A., Urquhart, A. (2022), "Intraday time series momentum: Global evidence and links to market characteristics", J. Financial Markets 57:100619. https://centaur.reading.ac.uk/95566 . Stronger when liquidity is low, volatility is high and information is discrete.
- **Rule (two fixed variants, counted as 2 trials):**
  - (a) Baltussen: sign of r(prev ATC → 14:00) gives the position held 14:00-14:30.
  - (b) Gao-conditional: sign of r(prev ATC → 09:30), traded 14:00-14:30, **only** on days when RV(09:00-09:30) is in the top tercile of the prior 250 days.
- **Expected sign:** positive.
- **Transfer:** The unconditional version already failed in-house. VN30F has no options or leveraged-ETF gamma, so the main mechanism in Baltussen et al. is absent. The APAC ETF evidence is weak outside China and Japan (Limkriangkrai, Chai, Zheng 2023, Pacific-Basin Fin. J. 80:102086, https://ideas.repec.org/a/eee/pacfin/v80y2023ics0927538x2300152x.html). Prior is low. Test only because the conditioning has literature support.

### H5. Afternoon-session ORB (13:00-13:15 range)
- **Sources:**
  - ORB logic: Zarattini, Barbon, Aziz (2024), "A Profitable Day Trading Strategy for the U.S. Equity Market", SFI RP 24-98, SSRN 4729284. https://ideas.repec.org/p/chf/rpseri/rp2498.html
  - VNINDEX 1-min study ("High-frequency dynamics of the Vietnam stock market", VNU J. Econ. Bus. 5(2), 2025). https://jeb.ueb.edu.vn/index.php/jeb/article/download/395/295/2162 . Volatility follows a modified U-shape peaking 13:00-14:00; strong intraday momentum; delayed information diffusion in a retail-heavy market.
- **Mechanism:** The lunch break is a second "open": news over lunch accumulates and is resolved after 13:00.
- **Rule:** Identical to the in-house ORB15, shifted. Range = high/low of 13:00-13:15. Enter on the first 1-min close outside the range. Close-based stop at the opposite side. Flat 14:25.
- **Expected sign:** positive.
- **Transfer:** It uses the one Vietnam-specific intraday fact found. The window is shorter (75 min), so the per-trade gross is smaller.

### H6. Timely ORB (TORB) with volume and variance normalisation
- **Source:** Tsai et al. (2019), "Assessing the Profitability of Timely Opening Range Breakout on Index Futures Markets", IEEE Access, doi:10.1109/ACCESS.2019.2899177. https://api.crossref.org/works/10.1109%2FACCESS.2019.2899177 . Tested on TAIEX, HSI and US index futures. Uses per-minute mean volume (PMMV) and per-minute variance of return (PMVR). A 20% p.a. TAIEX figure circulates in secondary sources **[unverified]**.
- **Rule:** Exact TORB thresholds **[unverified]**; obtain them from the paper before testing, with no tuning. Fallback specification: trade the ORB15 signal only if first-15-min volume / mean first-15-min volume over the prior 14 days is ≥ 1, and first-15-min realised variance per minute is ≥ its 14-day median.
- **Expected sign:** positive.
- **Transfer:** This is the only Asian index-futures ORB paper found. TAIEX is also a retail-heavy, price-limited market.

### H7. Daily time-series reversal after extreme days
- **Source:** Xiang, Luo, Yu, "Market time-series reversal: evidence from China's market", Technological and Economic Development of Economy. https://journals.vilniustech.lt/index.php/TEDE/article/view/22634 . Reversal in CSI300 ETF and index futures, in a retail-dominated market. Related: Li, Shen, Wang, Zhang (2020), "Does intraday time-series momentum exist in Chinese stock index futures market?", FRL 35. https://ideas.repec.org/a/eee/finlet/v35y2020ics1544612319304337.html (findings not read).
- **Rule:** If |r_{d}(close-to-close)| > 2·σ_60d, go against the sign from the day-(d+1) 09:15 bar close to 14:25. **Exact horizon and threshold from Xiang et al. [unverified]**; 2σ is our a-priori choice.
- **Expected sign:** negative autocorrelation.
- **Transfer:** Retail overreaction is plausible, since individuals were about 91% of VN30F volume in 2019 (https://english.vtv.vn/other-news/derivatives-volume-rises-again-individuals-dominate-trading-20181224152353287.htm and VNA reports; recent share **[unverified]**). n is small: about 5% of days, so roughly 100 events.

### H8. Intraday periodicity (same-slot continuation)
- **Source:** Heston, S., Korajczyk, R., Sadka, R. (2010), "Intraday Patterns in the Cross-Section of Stock Returns", JF 65(4):1369-1407. https://arxiv.org/pdf/1005.3535.pdf . Half-hour returns continue at daily multiples for about 40 days.
- **Rule:** Split each day into 9 half-hour slots, 09:00-14:30, excluding lunch. Signal for slot k on day d = sign of the mean of r_{k} over days d−1…d−40. Trade only the slot with the largest |signal t-stat|, at most 1 round trip per day.
- **Expected sign:** positive.
- **Transfer:** The paper is cross-sectional, so time-series transfer to a single index is weak. Expected per-slot means are of order 1 bp, below the 1.9 bp cost. Rank low; useful mainly as a diagnostic for H4 and H5.

### H9. Intraday momentum damped by VWAP stretch (practitioner, not peer-reviewed)
- **Source:** algotrade-plutus/vn30f-luna (GitHub). https://github.com/algotrade-plutus/vn30f-luna . 30-min VN30F1M momentum persists 1-4 h but decays as price stretches from session VWAP; results in-sample only.
- **Rule (a-priori):** On 30-min bars from 09:30, take a position in the sign of r(open→now) if sign(close − VWAP) agrees **and** |close − VWAP| < 1·σ(τ) (σ as in H1). Hold 4 bars or until 14:25.
- **Expected sign:** positive.
- **Transfer:** Native to VN30F, but unvalidated. Count it as a trial.

### H10. Price-limit magnet (not recommended)
- **Sources:** Mixed evidence. Berkman and Steenbeek (Nikkei futures) report a magnet effect; Arak and Cook (T-bond futures) report reversal. Overview: https://qmul.ac.uk/sef/media/econ/research/workingpapers/2006/items/wp579.pdf ; https://ideas.repec.org/a/kap/jfsres/v12y1997i1p5-20.html .
- **Rule:** Go with the trend when |intraday move| reaches 5% (5/7 of the limit); exit at the limit or at 14:25.
- **Transfer:** There are too few ±5% days since 2018 to test, apart from the 2020 and 2022 episodes. Listed only so it is counted as considered, not tested.

---

## 2. ORB15 enhancements (each one is a pre-registered trial)

1. **Relative-volume ("in play") filter.** Zarattini, Barbon, Aziz, SSRN 4729284: ORB works on stocks-in-play, ranked by first-5-min volume against the average over the prior 14 days. **Rule:** take the ORB15 signal only if RV15 = Vol(09:00-09:15) / mean_14d(Vol(09:00-09:15)) ≥ 1.0. The paper ranks by RV and does not use a threshold; 1.0 is our choice.
2. **Range-compression filter.** Crabel (1990), *Day Trading with Short-Term Price Patterns and Opening Range Breakout*; secondary descriptions only [unverified primary]. **Rule:** trade only when yesterday was NR7 (narrowest daily high-low of the last 7 days) or NR4. As an alternative test, scale size by 1.5 on NR7 days.
3. **Volatility-regime filter.** Gao et al. and Li-Sakkas-Urquhart find momentum stronger at high volatility; Zarattini et al. test volatility regimes. **Rule:** trade ORB15 only if ATR14(daily) / ATR14 median over 250 days ≥ 1. Report both halves; a monotone pattern is the evidence.
4. **Wider, time-based exits.** One public futures ORB replication found stops tighter than about 4×ATR hurt results [unverified]. **Rules to test (2 trials):**
   - (a) Replace the opposite-side stop with entry ∓ max(range, 0.5·ATR14_daily).
   - (b) Keep the stop, and add a VWAP trail once open P&L > 1·range: exit when close crosses VWAP. Uses Zarattini-Aziz-Barbon's exit logic.
5. **Overnight hold of winners.** Combines ORB with H2: if the ORB long is in profit at 14:25, keep it through ATC → 09:15. Uses the overnight drift with no extra entry cost.
6. **Directional asymmetry.** Given the +5 bp overnight and negative intraday drift, report long and short legs separately. Do not drop a leg unless the decision is pre-registered.
7. **Cost realism.** Ignoring slippage turned a "gross reproduced" ORB into "net zero" on five indices in one replication (https://www.mql5.com/en/blogs/post/776235, blog, not peer-reviewed). Always charge 1 tick per side and stress-test to 2 and 3 ticks.

---

## 3. Validation protocol

**3.1 Trial registry.** Log every variant ever run, including the failed in-house rules (≈ 6 families plus their parameter grids), H1-H10 and every item in Section 2. N_raw = total count. N_eff = number of clusters from hierarchical clustering of the strategies' daily-return correlation matrix (López de Prado's recommendation in AFML).

**3.2 Deflated Sharpe Ratio.** Bailey and López de Prado (2014), JPM 40(5):94-107, SSRN 2460551, https://papers.ssrn.com/abstract=2460551 . Use the non-annualised daily SR, T days, skew γ3 and Pearson kurtosis γ4.
- PSR(SR*) = Φ( (SR − SR*)·√(T−1) / √(1 − γ3·SR + ((γ4−1)/4)·SR²) )
- SR0* = √V[SR_n] · ( (1−γ_E)·Φ⁻¹(1 − 1/N) + γ_E·Φ⁻¹(1 − 1/(N·e)) ), with γ_E ≈ 0.5772 and V[SR_n] the variance of SR across trials.
- DSR = PSR(SR0*). **Accept only if DSR ≥ 0.95.**

**3.3 Multiple-testing haircut.**
- Harvey, Liu, Zhu (2016), RFS 29(1):5-68, https://www.nber.org/papers/w20592 : require t > 3.0.
- Harvey and Liu (2015), "Backtesting", JPM, https://people.duke.edu/~charvey/Research/Published_Papers/P120_Backtesting.PDF :
  - t = SR_ann·√years
  - p_adj = min(1, N·p) for Bonferroni, or use BHY
  - haircut SR = SR implied by p_adj
- Use Newey-West t on daily P&L, with lag = 5.
- Annualise with Lo (2002), FAJ 58(4):36-52, https://ideas.repec.org/a/taf/ufajxx/v58y2002i4p36-52.html : SR(q) = SR·q / √(q + 2Σ_{k=1}^{q−1}(q−k)ρ_k).

**3.4 PBO via CSCV.** Bailey, Borwein, López de Prado, Zhu, J. Computational Finance 20(4), https://papers.ssrn.com/abstract=2326253 .
1. Build the T×M matrix of daily returns over the M variants of one family.
2. Split into S = 16 contiguous blocks.
3. For each of the C(16,8) = 12,870 IS/OOS splits: pick n* = argmax IS Sharpe, find its OOS relative rank ω ∈ (0,1), and compute λ = ln(ω/(1−ω)).
4. **PBO = #{λ ≤ 0} / 12,870. Reject the family if PBO > 0.2.** Also report the slope of OOS SR on IS SR; a negative slope means overfitting.

**3.5 Reality Check / SPA.** White (2000), Econometrica 68(5):1097-1126, https://econometricsociety.org/publications/econometrica/browse/2000/09/01/reality-check-data-snooping ; Hansen (2005), JBES 23(4):365-380, doi:10.1198/073500105000000063.
- d_{k,t} = r_{k,t} − r_{0,t}, where the benchmark r_0 = 0 (flat) or buy-and-hold.
- T_SPA = max(0, max_k √n·d̄_k / ω̂_k).
- p-value from B = 2,000 stationary-bootstrap resamples (mean block 10 days), with Hansen's recentring of poor models (keep d̄_k only if √n·d̄_k/ω̂_k > −√(2 ln ln n)).
- Run over the whole registry. Accept if p < 0.05.

**3.6 Purged walk-forward.** AFML (López de Prado 2018, Wiley), ch. 7 (purged k-fold, embargo) and ch. 12 (combinatorial purged CV). TOC: https://catalogimages.wiley.com/images/db/pdf/9781119482086.toc.pdf .
- Rules are pre-specified, so walk-forward only re-estimates rolling quantities (σ, terciles, vol targets) on data that strictly precedes each date.
- For overnight holds, purge the day whose label spans the boundary, and embargo 1 day.
- Folds: anchored, one per year from 2020. The final holdout is 2025-01 onward, touched once.
- Meta-labeling (AFML ch. 3) is allowed only as a secondary model that sizes or filters primary ORB signals. Its labels come from the triple barrier: upper/lower = ±1·range and vertical = 14:25. Its features are restricted to the pre-registered filters in Section 2, and its trials are counted.

**3.7 Cost stress.**
- Re-run at slippage of 1, 2 and 3 ticks per side and commission ×1.5.
- Report break-even slippage s* = (gross P&L per trade − 2·0.057) / 2, in points.
- Require s* ≥ 2 ticks. Costs from Almgren and Chriss (J. Risk 3(2), 2000/01, doi:10.21314/JOR.2001.041) and Kissell's I-Star model (*The Science of Algorithmic Trading and Portfolio Management*, 2013) matter only once size exceeds a few % of 1-min volume. Check that size < 5% of the median 1-min volume at entry time.

**3.8 Decay monitoring** (needed: ORB15 Sharpe fell from 1.5 to 0.6-1.1).
- Rolling 250-day Sharpe with a bootstrap band.
- One-sided CUSUM on standardised daily P&L z_t = r_t/σ̂: S_t = max(0, S_{t−1} + (μ_0/σ̂ − z_t) − k), with k = 0.5·μ_0/σ̂ and alarm h = 5.
- Action on alarm: halve size. Action on a second alarm, or rolling 2-year NW t < 1: retire.
- Also report Sharpe by calendar year and the regression r_t = a + b·t (trend in alpha).

---

## 4. Sizing and risk overlay

**4.1 Volatility targeting.**
- Sources: Moreira and Muir (2017), JF 72(4):1611-1644, https://www.nber.org/papers/w22208 ; Moskowitz, Ooi, Pedersen (2012), JFE 104(2):228-250, https://papers.ssrn.com/abstract=2089463 (40% target, EWMA vol); Zarattini et al. use a daily-vol target [parameters unverified].
- Contracts: N_t = floor( σ_tgt,daily · Equity_t / (σ̂_t[pts] · 100,000 VND) ).
- σ̂_t = EWMA of daily |Δprice|² with centre of mass 60 days (MOP), or the 14-day std (Zarattini).
- Moreira-Muir variant: w_t = c / RV_{t−1}, with RV over the prior 21 days and a cap of w ≤ 2.
- Caveats:
  - Cederburg et al. (JFE 2020) find gains in only 53 of 103 portfolios.
  - Kim, Tse, Wald (J. Fin. Markets 2016) attribute much of TSMOM to the vol scaling itself (https://econpapers.repec.org/RePEc:eee:finmar:v:30:y:2016:i:c:p:103-124). Test the overlay as a separate trial.
- At about 21 pts daily vol, 1 contract ≈ 2.1m VND daily σ. Integer contracts make small accounts lumpy.

**4.2 Fractional Kelly.** Thorp, "The Kelly criterion in blackjack, sports betting and the stock market", https://www.Gwern.net/doc/statistics/decision/2006-thorp.pdf ; MacLean-Thorp-Ziemba on fractional Kelly.
- Full-Kelly leverage f* = μ/σ² = SR/σ, per period.
- Growth at fraction c of Kelly: g(c)/g* = 2c − c². At c = 0.5: 75% of the growth with 25% of the variance.
- Under continuous-time GBM, P(equity ever falls to fraction x of its current level) = x^{(2/c) − 1}. Full Kelly: P(halving) = 50%. Half Kelly: 12.5%.
- **Recommendation:** c ≤ 0.25, applied to the **DSR/haircut-adjusted** SR, not the backtest SR. For ORB at a haircut SR of about 0.7 with σ_strategy ≈ 10% annualised, full Kelly is ≈ 7×, so c = 0.25 gives ≈ 1.75× vol-equivalent. Cap further by the ±7% limit rule in 4.4.

**4.3 Drawdown control.** Grossman and Zhou (1993), Math. Finance 3(3):241-276, https://ideas.repec.org/a/bla/mathfi/v3y1993i3p241-276.html .
- Exposure_t = m · (W_t − α·M_t) / W_t, where M_t is the running equity peak and α = 1 − DD_max. Example: DD_max = 20% gives α = 0.8.
- Size goes to zero as drawdown approaches DD_max.
- The discrete-time version loses optimality (Klass and Nowicki 2005), so use it as a cap: N_t = min(N_vol, N_Kelly, N_GZ).

**4.4 Gap and limit risk** (VN30F-specific).
- For overnight holds (H2, H3, ORB enhancement 5): N_overnight · 0.07 · P · 100,000 ≤ 5% of equity. This limits the worst limit-down open loss to 5%.
- Intraday: hard stop at 3·σ̂_daily from entry, regardless of signal.

**4.5 Combining signals.** Carver, *Systematic Trading* (secondary summaries: https://qoppac.blogspot.com/2016/01/pysystemtrader-estimated-forecast.html):
- Scale each rule's forecast to mean |forecast| = 10 and cap at ±20.
- Position = vol-scalar × combined forecast / 10, using equal weights unless there is evidence for others.
- Isichenko, *Quantitative Portfolio Management* (Wiley 2021, https://oreilly.com/library/view/quantitative-portfolio-management/9781119821328) covers forecast combination with costs; it is equity stat-arb oriented.

---

## 5. Coverage notes (sources not cited for rules)
- **Chan,** *Algorithmic Trading* (Wiley 2013), ch. 7 "Intraday Momentum Strategies" (opening gap, news momentum): https://oreilly.com/library/view/algorithmic-trading-winning/9781118746912 . Gap strategies already failed in-house.
- **Sinclair:** *Volatility Trading* and *Positional Option Trading* are about options; not applicable because we have no options data. Sinclair and Mack, *Retail Options Trading*, frames retail edge as risk premia plus transient inefficiencies (bibliographic details unverified).
- **AQR:** Frazzini, Israel, Moskowitz, "Trading Costs" (2018), https://papers.ssrn.com/abstract=3229719 , based on institutional equity data, so it is not directly applicable. "Trends Everywhere" and TSMOM: daily trend already failed in-house.
- **MIT 18.S096** (Fall 2013, https://ocw.mit.edu/courses/18-s096-topics-in-mathematics-with-applications-in-finance-fall-2013/): background on time series, regularisation and risk; no strategy content. **MIT 15.450:** not found in search.
- **Jane Street / Citadel / SIG / Two Sigma:** no public methodological material on intraday index-futures alpha or backtest validation was found. Their methods are proprietary. Nothing is attributed to them here.
- **KOSPI200, Nifty:** no ORB or intraday-momentum paper specific to these was found. Korean ETFs show only weak intraday momentum (Limkriangkrai et al. 2023).
- **VN30F peer-reviewed intraday studies:** none found. The only Vietnam-specific intraday evidence is the VNINDEX 1-min study (H5) and the GitHub note (H9).

**Suggested test order:** H1 → ORB enhancements 1, 3, 4, 5 → H2/H3 → H5 → H6 → H4 → H7 → H8, H9. Register all trials before running any of them.
