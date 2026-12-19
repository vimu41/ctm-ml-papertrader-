# Deriv CV 01 — ICT OTE paper bot (volatility indices, risk 1 ATR : target 1.5 ATR)

Started 2026-11-28 08:20 UTC · last run 2026-12-19 17:07 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,673.70 |
| Closed trades | 32 |
| Win rate | 25% (backtest 46.7%, break-even ~41%) |
| Average R | -0.413 (backtest +0.137, out-of-sample -0.06) |
| t-stat | -2.16 (2.0 needed; ~330 trades for a fair verdict) |
| Open trades | 1 |

**Forward-test status:** collecting data: 32/150 trades to the first checkpoint

Pre-set checkpoints (decided 28 Nov 2026, before any forward trade): at 150 trades continue only if average R > 0 and win > 41%; at 330 trades the edge counts as real only if t >= 2. Costs include 0.03R spread and overnight swap at 7.5%/yr.

- R_100 SELL 2026-12-19 08:00 → SL -1.03R $-24.98
- 1HZ100V BUY 2026-12-18 09:00 → SL -1.03R $-25.04
- R_75 SELL 2026-12-17 13:00 → SL -1.03R $-25.1
- 1HZ50V BUY 2026-12-16 21:00 → SL -1.055R $-25.79
- R_50 SELL 2026-12-15 09:00 → TP 1.445R $35.28
- 1HZ10V BUY 2026-12-15 20:00 → SL -1.03R $-25.14
- 1HZ25V SELL 2026-12-12 17:00 → TP 1.47R $35.75
- 1HZ50V SELL 2026-12-11 20:00 → TP 1.446R $35.03
- 1HZ100V BUY 2026-12-10 18:00 → SL -1.041R $-25.35
- R_25 SELL 2026-12-10 15:00 → SL -1.03R $-25.0
- R_100 BUY 2026-12-10 06:00 → TP 1.47R $35.68
- R_10 BUY 2026-12-09 01:00 → SL -1.03R $-25.06
- 1HZ10V SELL 2026-12-08 11:00 → SL -1.03R $-25.13
- R_25 BUY 2026-12-08 04:00 → SL -1.03R $-25.33
- 1HZ10V SELL 2026-12-08 07:00 → SL -1.03R $-25.26
- 1HZ10V SELL 2026-12-07 21:00 → SL -1.141R $-28.05
- R_75 BUY 2026-12-07 12:00 → SL -1.03R $-25.4
- 1HZ25V SELL 2026-12-06 11:00 → SL -1.03R $-25.46
- 1HZ25V BUY 2026-12-05 13:00 → TP 1.47R $36.21
- 1HZ75V SELL 2026-12-04 18:00 → TP 1.47R $36.03
