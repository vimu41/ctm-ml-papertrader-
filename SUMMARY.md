# CTM ML v3 paper trading - live forward test (risk 1 ATR, target 1.5 ATR)

Started 2026-11-10 04:10 UTC · last run 2026-11-30 02:07 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,952.85 (start $10,000) |
| Closed trades | 4 |
| Win rate | 25% |
| Average R per trade | -0.472 (v3 backtest: about +0.03, win 47%) |
| Total R | -1.89 |
| Worst drawdown | -3.34 R |
| Open trades | 2 |

## Open trades

| Symbol | Side | Entry (UTC) | Entry | SL | TP | Pred |
|---|---|---|---|---|---|---|
| AUDUSD | BUY | 2026-11-30 02:00 | 0.66327 | 0.66231 | 0.66470 | 0.478 |
| EURAUD | BUY | 2026-11-30 02:00 | 1.64449 | 1.64267 | 1.64723 | 0.456 |

## Last 20 closed trades

| Symbol | Side | Entry (UTC) | Exit (UTC) | Reason | R | $ |
|---|---|---|---|---|---|---|
| AUDUSD | BUY | 2026-11-30 01:00 | 2026-11-30 02:00 | SL | -1.164 | -29.04 |
| AUDJPY | BUY | 2026-11-23 01:00 | 2026-11-23 13:00 | SL | -1.07 | -26.76 |
| AUDUSD | BUY | 2026-11-23 04:00 | 2026-11-23 13:00 | SL | -1.104 | -27.59 |
| XAGUSD | BUY | 2026-11-23 03:00 | 2026-11-23 06:00 | TP | 1.45 | 36.24 |

Full journal: `data/trades.csv` · every signal: `data/signals.csv`. Paper trades on Deriv public prices, spread deducted; no real or demo orders are placed.
