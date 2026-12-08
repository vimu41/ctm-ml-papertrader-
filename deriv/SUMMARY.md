# Deriv CV 01 — ICT OTE paper bot (volatility indices, risk 1 ATR : target 1.5 ATR)

Started 2026-11-28 08:20 UTC · last run 2026-12-08 21:09 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,733.42 |
| Closed trades | 20 |
| Win rate | 20% (backtest 46.7%, break-even ~41%) |
| Average R | -0.538 (backtest +0.137, out-of-sample -0.06) |
| t-stat | -2.40 (2.0 needed; ~330 trades for a fair verdict) |
| Open trades | 0 |

**Forward-test status:** collecting data: 20/150 trades to the first checkpoint

Pre-set checkpoints (decided 28 Nov 2026, before any forward trade): at 150 trades continue only if average R > 0 and win > 41%; at 330 trades the edge counts as real only if t >= 2. Costs include 0.03R spread and overnight swap at 7.5%/yr.

- 1HZ10V SELL 2026-12-08 11:00 → SL -1.03R $-25.13
- R_25 BUY 2026-12-08 04:00 → SL -1.03R $-25.33
- 1HZ10V SELL 2026-12-08 07:00 → SL -1.03R $-25.26
- 1HZ10V SELL 2026-12-07 21:00 → SL -1.141R $-28.05
- R_75 BUY 2026-12-07 12:00 → SL -1.03R $-25.4
- 1HZ25V SELL 2026-12-06 11:00 → SL -1.03R $-25.46
- 1HZ25V BUY 2026-12-05 13:00 → TP 1.47R $36.21
- 1HZ75V SELL 2026-12-04 18:00 → TP 1.47R $36.03
- R_75 SELL 2026-12-04 18:00 → TP 1.47R $36.03
- R_50 SELL 2026-12-04 12:00 → SL -1.03R $-25.32
- R_75 SELL 2026-12-04 12:00 → SL -1.03R $-25.32
- 1HZ50V SELL 2026-12-03 19:00 → TP 1.444R $35.36
- 1HZ75V BUY 2026-12-03 07:00 → SL -1.03R $-25.42
- 1HZ10V BUY 2026-12-03 14:00 → SL -1.03R $-25.35
- 1HZ10V BUY 2026-12-03 07:00 → SL -1.03R $-25.42
- R_10 SELL 2026-12-02 04:00 → SL -1.03R $-25.55
- R_25 SELL 2026-12-02 02:00 → SL -1.03R $-25.55
- 1HZ50V SELL 2026-11-30 21:00 → SL -1.054R $-26.21
- R_25 BUY 2026-11-30 10:00 → SL -1.03R $-25.69
- 1HZ75V SELL 2026-11-29 14:00 → SL -1.03R $-25.75
