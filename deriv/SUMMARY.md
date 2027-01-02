# Deriv CV 01 — ICT OTE paper bot (volatility indices, risk 1 ATR : target 1.5 ATR)

Started 2026-11-28 08:20 UTC · last run 2027-01-02 02:08 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,639.34 |
| Closed trades | 43 |
| Win rate | 28% (backtest 46.7%, break-even ~41%) |
| Average R | -0.340 (backtest +0.137, out-of-sample -0.06) |
| t-stat | -1.99 (2.0 needed; ~330 trades for a fair verdict) |
| Open trades | 0 |

**Forward-test status:** collecting data: 43/150 trades to the first checkpoint

Pre-set checkpoints (decided 28 Nov 2026, before any forward trade): at 150 trades continue only if average R > 0 and win > 41%; at 330 trades the edge counts as real only if t >= 2. Costs include 0.03R spread and overnight swap at 7.5%/yr.

- R_50 SELL 2027-01-01 19:00 → SL -1.03R $-24.88
- 1HZ100V SELL 2026-12-31 20:00 → TP 1.456R $35.04
- R_75 SELL 2026-12-31 17:00 → TP 1.47R $35.25
- 1HZ75V SELL 2026-12-29 22:00 → TP 1.454R $34.76
- R_75 BUY 2026-12-29 15:00 → SL -1.03R $-24.68
- R_50 BUY 2026-12-28 19:00 → TP 1.444R $34.47
- R_100 BUY 2026-12-27 13:00 → SL -1.03R $-24.66
- 1HZ75V BUY 2026-12-25 19:00 → SL -1.044R $-25.06
- 1HZ10V SELL 2026-12-22 17:00 → SL -1.03R $-24.78
- R_75 SELL 2026-12-20 02:00 → SL -1.03R $-24.84
- 1HZ50V SELL 2026-12-19 14:00 → SL -1.03R $-24.98
- R_100 SELL 2026-12-19 08:00 → SL -1.03R $-24.98
- 1HZ100V BUY 2026-12-18 09:00 → SL -1.03R $-25.04
- R_75 SELL 2026-12-17 13:00 → SL -1.03R $-25.1
- 1HZ50V BUY 2026-12-16 21:00 → SL -1.055R $-25.79
- R_50 SELL 2026-12-15 09:00 → TP 1.445R $35.28
- 1HZ10V BUY 2026-12-15 20:00 → SL -1.03R $-25.14
- 1HZ25V SELL 2026-12-12 17:00 → TP 1.47R $35.75
- 1HZ50V SELL 2026-12-11 20:00 → TP 1.446R $35.03
- 1HZ100V BUY 2026-12-10 18:00 → SL -1.041R $-25.35
