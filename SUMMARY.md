# CTM ML v3 paper trading - live forward test (risk 1 ATR, target 1.5 ATR)

Started 2026-11-10 04:10 UTC · last run 2026-11-30 05:07 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,957.29 (start $10,000) |
| Closed trades | 6 |
| Win rate | 33% |
| Average R per trade | -0.285 (v3 backtest: about +0.03, win 47%) |
| Total R | -1.71 |
| Worst drawdown | -4.50 R |
| Open trades | 2 |

## Open trades

| Symbol | Side | Entry (UTC) | Entry | SL | TP | Pred |
|---|---|---|---|---|---|---|
| AUDUSD | BUY | 2026-11-30 05:00 | 0.66425 | 0.66331 | 0.66566 | 0.478 |
| EURAUD | BUY | 2026-11-30 05:00 | 1.64471 | 1.64289 | 1.64745 | 0.455 |

## Last 20 closed trades

| Symbol | Side | Entry (UTC) | Exit (UTC) | Reason | R | $ |
|---|---|---|---|---|---|---|
| AUDUSD | BUY | 2026-11-30 02:00 | 2026-11-30 05:00 | TP | 1.343 | 33.41 |
| EURAUD | BUY | 2026-11-30 02:00 | 2026-11-30 04:00 | SL | -1.164 | -28.97 |
| AUDUSD | BUY | 2026-11-30 01:00 | 2026-11-30 02:00 | SL | -1.164 | -29.04 |
| AUDJPY | BUY | 2026-11-23 01:00 | 2026-11-23 13:00 | SL | -1.07 | -26.76 |
| AUDUSD | BUY | 2026-11-23 04:00 | 2026-11-23 13:00 | SL | -1.104 | -27.59 |
| XAGUSD | BUY | 2026-11-23 03:00 | 2026-11-23 06:00 | TP | 1.45 | 36.24 |

Full journal: `data/trades.csv` · every signal: `data/signals.csv`. Paper trades on Deriv public prices, spread deducted; no real or demo orders are placed.
