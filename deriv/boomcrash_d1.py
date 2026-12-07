"""Dec 7 user request: a D1 (daily) trading method for Boom/Crash. 1 year of H1 -> daily candles (UTC days), 6 indices.
Every rule is pre-specified (no tuning). A trade is held 1 day unless the rule says otherwise. Returns in % of price,
in the trade direction. Costs: 0.02% spread per round trip + swap 7.5%/yr (0.0205% per day held).
Edge check: each rule is compared with 2,000 'random direction, same days' runs (p-value) — a real edge must beat luck.
Rules (Boom shown; Crash is the mirror: 'with drift' = SELL Boom / BUY Crash):
 R1 drift every day          trade with the drift every day
 R2 drift + D1 trend         with the drift only when close < SMA20 (Boom) / > SMA20 (Crash)
 R3 SMA20 trend follow       long if close > SMA20 else short (both directions)
 R4 Donchian 20 breakout     enter on a 20-day high/low break, exit on the opposite 10-day break
 R5 fade the spike day       after a day with a spike-size move (> 3x median |day|) in the spike direction, trade with the drift
 R6 yesterday continuation   same direction as yesterday's candle
 R7 best weekday             pick the best weekday (direction too) in the first 70%, test it on the last 30%"""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); rng = np.random.default_rng(7)
SPREAD, SWAP = 0.0002, 0.075 / 365
SYMS = ['BOOM1000', 'BOOM500', 'BOOM300N', 'CRASH1000', 'CRASH500', 'CRASH300N']

def daily(s):
    d = pd.read_csv(f'{H}/history/{s}_H1.csv.gz').iloc[3:]
    d['day'] = pd.to_datetime(d.time, unit='s').dt.normalize()
    g = d.groupby('day').agg(o=('open', 'first'), h=('high', 'max'), l=('low', 'min'), c=('close', 'last'))
    return g.iloc[1:-1]

def positions(g, boom):
    c = g.c; r = c.pct_change(); drift = -1 if boom else 1; n = len(c); P = {}
    sma = c.rolling(20).mean()
    P['R1 drift every day'] = pd.Series(drift, index=c.index).where(sma.notna(), 0)
    P['R2 drift + D1 trend'] = pd.Series(np.where((c < sma) if boom else (c > sma), drift, 0), index=c.index)
    P['R3 SMA20 trend follow'] = pd.Series(np.where(sma.isna(), 0, np.where(c > sma, 1, -1)), index=c.index)
    hi20, lo20 = g.h.rolling(20).max().shift(1), g.l.rolling(20).min().shift(1)
    hi10, lo10 = g.h.rolling(10).max().shift(1), g.l.rolling(10).min().shift(1)
    pos = 0; dc = []
    for i in range(n):
        if pos == 0:
            if c.iloc[i] > hi20.iloc[i]: pos = 1
            elif c.iloc[i] < lo20.iloc[i]: pos = -1
        elif pos == 1 and c.iloc[i] < lo10.iloc[i]: pos = 0
        elif pos == -1 and c.iloc[i] > hi10.iloc[i]: pos = 0
        dc.append(pos)
    P['R4 Donchian 20/10'] = pd.Series(dc, index=c.index)
    med = r.abs().rolling(30).median(); spike = (r * (1 if boom else -1)) > 3 * med
    P['R5 fade the spike day'] = pd.Series(np.where(spike, drift, 0), index=c.index)
    P['R6 yesterday continuation'] = np.sign(r).fillna(0)
    cut = int(n * 0.7); wd = c.index.dayofweek; nxt = r.shift(-1)
    m = nxt.iloc[:cut].groupby(wd[:cut]).mean(); best = m.abs().idxmax(); dirn = np.sign(m[best])
    P['R7 best weekday (test part only)'] = pd.Series(np.where((wd == best) & (np.arange(n) >= cut), dirn, 0), index=c.index)
    return P, r

rows = {}; port = {}
for s in SYMS:
    g = daily(s); P, r = positions(g, s.startswith('BOOM')); nxt = r.shift(-1).fillna(0)
    for k, p in P.items():
        p = p.astype(float); gross = p * nxt
        trades = (p != p.shift(1).fillna(0)) & (p != 0)
        net = gross - (p != 0) * SWAP - trades * SPREAD
        # luck test: same days in the market, random direction
        on = (p != 0).values; x = nxt.values[on]; obs = net.sum()
        rnd = np.array([(rng.choice([-1, 1], on.sum()) * x).sum() - (p != 0).sum() * SWAP - trades.sum() * SPREAD for _ in range(2000)])
        rows.setdefault(k, []).append(dict(sym=s, days=int(on.sum()), net_pct=obs * 100, p=np.mean(rnd >= obs))); port.setdefault(k, []).append(net)
print(f'{"rule":34s} {"index":10s} {"days in":>7s} {"net % (1y)":>10s} {"p luck":>7s}')
summary = []
for k, L in rows.items():
    for x in L: print(f'{k:34s} {x["sym"]:10s} {x["days"]:7d} {x["net_pct"]:+10.1f} {x["p"]:7.2f}')
    pr = pd.concat(port[k], axis=1).fillna(0).mean(1)          # equal 1/6 of equity per index, unleveraged
    eq = (1 + pr).cumprod(); tot = (eq.iloc[-1] - 1) * 100; dd = (eq / eq.cummax() - 1).min() * 100
    summary.append((k, tot, dd, np.mean([x['p'] for x in L]), sum(x['p'] < 0.05 for x in L)))
    print()
print('SUMMARY: portfolio with 1/6 of equity in each index, unleveraged, compounded daily (Dec 7 fix: earlier version summed % across indices)')
for k, tot, dd, mp, nsig in summary:
    print(f'  {k:34s} portfolio net {tot:+7.1f}%  maxDD {dd:6.1f}%   avg p {mp:.2f}   indices with p<0.05: {nsig}/6')
print('\nRead: p < 0.05 on most indices = possible edge. p around 0.5 = same as tossing a coin. With 7 rules x 6 indices = 42 tests,'
      ' about 2 will show p < 0.05 by pure luck.')
