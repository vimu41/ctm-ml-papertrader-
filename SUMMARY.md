# CTM ML v3 paper trading - live forward test (risk 1 ATR, target 1.5 ATR)

Started 2026-11-10 04:10 UTC · last run 2026-11-30 13:07 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,903.57 (start $10,000) |
| Closed trades | 10 |
| Win rate | 30% |
| Average R per trade | -0.387 (v3 backtest: about +0.03, win 47%) |
| Total R | -3.87 |
| Worst drawdown | -5.32 R |
| Open trades | 1 |

## Open trades

| Symbol | Side | Entry (UTC) | Entry | SL | TP | Pred |
|---|---|---|---|---|---|---|
| AUDUSD | BUY | 2026-11-30 12:00 | 0.66073 | 0.65981 | 0.66211 | 0.495 |

## Last 20 closed trades

| Symbol | Side | Entry (UTC) | Exit (UTC) | Reason | R | $ |
|---|---|---|---|---|---|---|
| AUDUSD | BUY | 2026-11-30 09:00 | 2026-11-30 12:00 | SL | -1.169 | -29.03 |
| AUDUSD | BUY | 2026-11-30 08:00 | 2026-11-30 09:00 | SL | -1.171 | -29.07 |
| EURAUD | BUY | 2026-11-30 05:00 | 2026-11-30 08:00 | TP | 1.336 | 33.24 |
| AUDUSD | BUY | 2026-11-30 05:00 | 2026-11-30 08:00 | SL | -1.16 | -28.86 |
| AUDUSD | BUY | 2026-11-30 02:00 | 2026-11-30 05:00 | TP | 1.343 | 33.41 |
| EURAUD | BUY | 2026-11-30 02:00 | 2026-11-30 04:00 | SL | -1.164 | -28.97 |
| AUDUSD | BUY | 2026-11-30 01:00 | 2026-11-30 02:00 | SL | -1.164 | -29.04 |
| AUDJPY | BUY | 2026-11-23 01:00 | 2026-11-23 13:00 | SL | -1.07 | -26.76 |
| AUDUSD | BUY | 2026-11-23 04:00 | 2026-11-23 13:00 | SL | -1.104 | -27.59 |
| XAGUSD | BUY | 2026-11-23 03:00 | 2026-11-23 06:00 | TP | 1.45 | 36.24 |

Full journal: `data/trades.csv` · every signal: `data/signals.csv`. Paper trades on Deriv public prices, spread deducted; no real or demo orders are placed.
