# Desk C pre-declared grid (written before any strategy run)

Common: entries at 14:25 bar open after a signal at the 14:20 bar close (or next 5-min bar open for H2);
costs rt_cost(1.0) per round trip, HOLD per calendar night held, +1 round trip per expiry held through.
Expiry nights handled with F2M as the new front (F1 continuous switches the session after expiry).
DEV = sessions < 2024-07-01. P&L of an overnight/daily hold is attributed to the exit session.

H1 overnight (14:25 open -> next 09:00 open), skip nights following expiry day:
 O1 long always | O2 long iff intraday ret (open->14:20 close) < 0 | O3 short iff intraday ret > 0
 O4 long iff 20d trend up (sum of last 20 roll-adj daily rets incl. today to 14:20 > 0) | O5 short iff 20d trend down
 O6 long always, skip nights > 3 calendar nights (holidays) | O7 long always, weeknights only (nights == 1)
 O8 long iff intraday<0 and trend up
H2 lead-lag 5-min (2020-05+), dB_k = dlogF_k - dlogI_k over last k bars, z = dB_k / sd(dB_k over prior 20 sessions);
 fade: short if z>z*, long if z<-z*; fill next bar open, exit at open of bar t+1+h; entries 09:20..14:15 signal bars; flat by 14:25 close.
 k in {1,3} x z* in {2,3} x h in {1,3}  (8)
H3 carry daily: c1 = (I-F1)/F1*365/tau1 (2020-05+), c2 = (F1-F2)/F2*365/(tau2-tau1) (2018+), at 14:20 close.
 pos = +1 if c>theta, -1 if c<-theta, 0 else; theta in {0, 5%}; rebalance daily or every Monday (weekly). (8)
H4 calendar: diagnostics by sub-period 2018-10..2020, 2021-22, 2023-2024H1 (mean bp, t) for weekday and expiry week;
 registered rules: C1 short Monday (Fri 14:25 open -> Mon 14:25 open), C2 long Tue+Wed (Mon 14:25 open -> Wed 14:25 open),
 C3 long expiry week (Fri before expiry week 14:25 open -> expiry Thu 14:25 open). Trade only if sign-stable in all 3 sub-periods.
H5 extreme: event if |F1 14:20 close / prev ATC close - 1| >= X, X in {3%,5%}; enter 14:25 open same day;
 window W1 = to next 09:00 open, W2 = to next 14:25 close; direction reversal or continuation. (8)
Total planned: 35 variants.
