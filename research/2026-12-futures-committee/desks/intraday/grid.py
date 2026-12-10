"""Desk A (intraday) pre-declared grid. Written BEFORE any backtest was run. Do not edit after running.

H1 Noise-area intraday momentum (Zarattini, Aziz & Barbon 2024)
   sigma_t = mean_{prior 14 sessions} |C_t/O_day - 1|, UB = max(O, PC)(1+sigma_t), LB = min(O, PC)(1-sigma_t)
   (roll days: PC replaced by O). Decisions only at bar closes on the check grid, fill next bar open,
   flat at 14:25 close, last new entry at bar <= 14:15.
   grid: check in {15, 30} min  x  vwap_stop in {on, off}                         -> 4 variants
H2 ORB15 filters (baseline orb() rules, filter decided by 09:15 or from prior days)
   a  OR width / median(OR width, prior 20 sessions): <=0.75, <=1.0, >=1.33       -> 3
   b  OR volume / mean(OR volume, prior 14 sessions): >=1.0, >=1.5, >=2.0         -> 3
   c  |gap| / ATR14 (ATR14 = mean prior 14 session H-L of 5m bars; roll days excluded):
      <=0.10, >=0.10, >=0.25                                                         -> 3
   d  prior-day range: NR4, NR7, WR4 (prior day widest of last 4)                   -> 3
H3 Market intraday momentum (Baltussen, Da, Lammers & Martens 2021; Gao et al 2018)
   a  sign(C_13:55 / PC - 1) -> hold 14:00 open .. 14:25 close; roll days skipped.
      all days; |r| > trailing-60 median |r|; |r| > trailing-60 67th pct          -> 3
   b  morning signal -> hold 13:00 open .. 14:25 close:
      O->C_09:55 ; PC->C_09:55 (roll skipped) ; O->C_11:25                          -> 3
H4 ORB15 with VN30 index confirmation (idx_5; days without idx data: no trade)
   i   enter at first bar k where fut C_k outside fut OR AND idx C_k outside idx OR same side
   ii  enter at first bar k where fut C_k outside fut OR AND idx C_k on same side of idx open
   iii only take baseline's first futures breakout bar if idx confirms (as i) at that bar; else skip day
                                                                                     -> 3
Total pre-declared: 25 variants, all registered at 1-tick costs (2-tick reported as sensitivity of the
same rule, not a separate selection).
"""
# Amendment before running H4 (data-forced, no results seen): idx_5 has no 09:00-09:10 bars (VN30 ATO until 09:15).
# idx OR := high/low of the idx 09:15 bar (contains the opening-auction print), known at 09:20 = fut bar k=3 close.
# idx open := open of idx 09:15 bar. Confirmation at bar k uses idx C_k (same timestamp as fut C_k); idx bars ffilled.
# Orchestrator addition (declared before running anything):
# H5 afternoon ORB (literature.md H5): range = H/L of 13:00,13:05,13:10 5-min bars; ORB15 entry/exit logic,
#    signals on bar closes 13:15..14:15, fill next open, opposite-side close stop, flat 14:25 close.
#    variants: PMORB_standalone; PMORB_addon_leg (PM trades only on days the morning ORB15 did not trade or
#    had already exited by the PM entry fill); ORB15_plus_PMaddon (sum of baseline ORB15 and the add-on leg) -> 3
# H6 Timely ORB (Tsai et al. 2019): paper thresholds could not be verified (literature.md marks them
#    [unverified]); use the survey's fixed fallback: ORB15 only if RV15 >= 1 (14d mean) AND first-15-min realised
#    variance per minute >= its 14-day median (5-min log returns within 09:00-09:15 incl. open->first close)  -> 1
# Grand total: 29 registered variants.
