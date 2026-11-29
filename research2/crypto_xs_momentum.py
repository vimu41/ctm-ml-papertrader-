"""Idea 2: crypto cross-sectional momentum, 10 Binance coins, weekly rebalance (Monday 00:00 UTC), 2019-2026.
Cost 0.2% per side on traded value (same as our crypto bot). Caveat: these 10 coins are today's survivors
(survivorship bias makes every long-only crypto strategy look better than it really was)."""
import glob, numpy as np, pandas as pd
C = {}
for p in sorted(glob.glob('crypto/history/*_1h.csv.gz')):
    d = pd.read_csv(p); t = pd.to_datetime(d.time, unit='ms' if d.time.iloc[0] > 1e11 else 's')
    C[p.split('/')[-1].split('_')[0].replace('USDT', '')] = pd.Series(d.close.values, index=t)
px = pd.DataFrame(C).resample('W-MON', label='left', closed='left').last()   # weekly closes
ret = px.pct_change(); COST = 0.002

def backtest(weights):
    w = weights.fillna(0); turn = w.diff().abs().sum(axis=1).fillna(w.abs().sum(axis=1))
    r = (w.shift(1) * ret).sum(axis=1) - turn.shift(1).fillna(0) * COST
    return r.loc['2020':]

def stats(r):
    ann = (1 + r).prod() ** (52 / len(r)) - 1; vol = r.std() * np.sqrt(52); eq = (1 + r).cumprod()
    return f'CAGR {ann * 100:7.1f}%  vol {vol * 100:5.1f}%  Sharpe {r.mean() / r.std() * np.sqrt(52):5.2f}  maxDD {(eq / eq.cummax() - 1).min() * 100:6.1f}%  ' + \
           str((r.groupby(r.index.year).apply(lambda x: (1 + x).prod() - 1) * 100).round(0).astype(int).to_dict())

avail = px.notna() & px.shift(12).notna()
ew = avail.astype(float).div(avail.sum(axis=1), axis=0)
btc_up = (px.BTC > px.BTC.rolling(20).mean())
S = {'Buy & hold BTC': pd.DataFrame({'BTC': 1.0}, index=px.index).reindex(columns=px.columns),
     'Equal weight all 10 (weekly)': ew}
for lb in (4, 12):
    mom = px / px.shift(lb) - 1; rank = mom.where(avail).rank(axis=1, ascending=False)
    top = (rank <= 3).astype(float) / 3
    S[f'Top-3 momentum ({lb}w)'] = top
    S[f'Top-3 momentum ({lb}w) + BTC trend filter'] = top.mul(btc_up.astype(float), axis=0)
    bot = (rank >= avail.sum(axis=1).values[:, None] - 2).astype(float) / 3
    S[f'Long top-3 / short bottom-3 ({lb}w)'] = top - bot
S['Equal weight + BTC trend filter'] = ew.mul(btc_up.astype(float), axis=0)
print('Weekly rebalance, 2020-2026, cost 0.2%/side\n')
for k, w in S.items(): print(f'{k:42s} {stats(backtest(w))}')
