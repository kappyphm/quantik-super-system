# Desk B (risk) — DEV only, 41 variants registered
Nominee 1: ORB15 entry + ATR trailing stop (D = 1.0·ATR5·√12, ATR5 = mean 5-min true range over prior 14 sessions; long exits when a 5-min close < highest high since entry − D; next-bar-open fill) + size w = min(median OR width over prior 60 sessions / today's OR width, 2). DEV Sharpe 2.34, NW t 6.02, maxDD −76 (baseline −147), break-even 8.6 ticks/side.
Nominee 2 (conservative): baseline exit + same inverse-OR-width sizing. Sharpe 2.25, NW t 5.90, maxDD −71.
Negatives: profit targets, time stops, VWAP trail, k=1.5, Kelly, drawdown control, regime filters.
Latency Sharpe (baseline / ATR): 0m 1.78/2.03, 1m 1.59/1.79, 5m 1.68/1.83, 10m 1.90/1.99.
Decay rule (t250<1 & exp<0.3): almost never fired on DEV; not validatable in-sample.
