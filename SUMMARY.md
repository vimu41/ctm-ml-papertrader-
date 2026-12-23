# CTM ML v3 paper trading - live forward test (risk 1 ATR, target 1.5 ATR)

Started 2026-11-10 04:10 UTC · last run 2026-12-23 20:10 UTC

| Metric | Value |
|---|---|
| Paper balance | $9,863.15 (start $10,000) |
| Closed trades | 20 |
| Win rate | 35% |
| Average R per trade | -0.275 (v3 backtest: about +0.03, win 47%) |
| Total R | -5.49 |
| Worst drawdown | -8.44 R |
| Open trades | 1 |

## Open trades

| Symbol | Side | Entry (UTC) | Entry | SL | TP | Pred |
|---|---|---|---|---|---|---|
| AUDJPY | SELL | 2026-12-23 20:00 | 105.205 | 105.33179 | 105.01482 | 0.466 |

## Last 20 closed trades

| Symbol | Side | Entry (UTC) | Exit (UTC) | Reason | R | $ |
|---|---|---|---|---|---|---|
| AUDUSD | SELL | 2026-12-21 18:00 | 2026-12-22 06:00 | TP | 1.304 | 32.13 |
| AUDJPY | SELL | 2026-12-21 16:00 | 2026-12-21 23:00 | SL | -1.215 | -29.96 |
| EURUSD | BUY | 2026-12-21 06:00 | 2026-12-21 11:00 | TP | 1.408 | 34.6 |
| AUDUSD | SELL | 2026-12-17 11:00 | 2026-12-17 13:00 | SL | -1.135 | -27.98 |
| EURUSD | SELL | 2026-12-17 10:00 | 2026-12-17 11:00 | SL | -1.147 | -28.34 |
| EURGBP | SELL | 2026-12-15 20:00 | 2026-12-16 08:00 | SL | -1.263 | -31.29 |
| EURAUD | SELL | 2026-12-15 17:00 | 2026-12-15 18:00 | SL | -1.13 | -28.08 |
| USDCAD | SELL | 2026-12-14 16:00 | 2026-12-14 23:00 | TP | 1.367 | 33.86 |
| AUDUSD | BUY | 2026-12-01 00:00 | 2026-12-01 03:00 | TP | 1.355 | 33.44 |
| AUDUSD | BUY | 2026-11-30 12:00 | 2026-11-30 16:00 | SL | -1.163 | -28.8 |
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
