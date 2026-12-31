# CTM ML paper trading - live forward test

Started 2026-11-10 04:10 UTC · last run 2026-12-31 19:07 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,975.35 (start $10,000) |
| Closed trades | 9 |
| Win rate | 33% |
| Average R per trade | -0.108 (backtest: about +0.12) |
| Total R | -0.97 |
| Worst drawdown | -3.28 R |
| Open trades | 1 |

## Open trades

| Symbol | Side | Entry (UTC) | Entry | SL | TP | Pred |
|---|---|---|---|---|---|---|
| EURUSD | BUY | 2026-12-31 17:00 | 1.05521 | 1.05362 | 1.05839 | 0.135 |

## Last 20 closed trades

| Symbol | Side | Entry (UTC) | Exit (UTC) | Reason | R | $ |
|---|---|---|---|---|---|---|
| EURUSD | BUY | 2026-12-31 16:00 | 2026-12-31 17:00 | SL | -1.078 | -26.95 |
| AUDUSD | BUY | 2026-11-30 17:00 | 2026-12-01 03:00 | TP | 1.869 | 46.51 |
| AUDUSD | BUY | 2026-11-30 12:00 | 2026-11-30 16:00 | SL | -1.163 | -29.03 |
| AUDUSD | BUY | 2026-11-30 08:00 | 2026-11-30 09:00 | SL | -1.171 | -29.33 |
| AUDUSD | BUY | 2026-11-23 16:00 | 2026-11-24 15:00 | TP | 1.9 | 47.36 |
| XAGUSD | BUY | 2026-11-23 03:00 | 2026-11-23 14:00 | TP | 1.95 | 48.61 |
| AUDJPY | BUY | 2026-11-23 01:00 | 2026-11-23 13:00 | SL | -1.07 | -26.76 |
| AUDUSD | BUY | 2026-11-23 03:00 | 2026-11-23 13:00 | SL | -1.103 | -27.5 |
| AUDUSD | BUY | 2026-11-23 01:00 | 2026-11-23 03:00 | SL | -1.102 | -27.56 |

Full journal: `data/trades.csv` · every signal: `data/signals.csv`. Paper trades on Deriv public prices, spread deducted; no real or demo orders are placed.
