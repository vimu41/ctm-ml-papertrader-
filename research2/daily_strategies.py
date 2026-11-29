"""Idea 1 (daily trend following) + idea 5 (per-market strategy selection), Deriv MT5 daily data 2015-2026.
Each market is sized to 10% annual volatility (60-day estimate), positions decided on day t close, earn day t+1 return.
Costs: spread on every position change (Deriv typical spread) + financing on the notional held
(forex 2%/yr, metals 3%/yr, crypto 10%/yr - conservative stand-ins for swap). Portfolio = equal-risk average of markets.
Strategies (all classic, parameters fixed in advance, no optimisation):
  T1 TSMOM 12m      : sign of the last 252-day return
  T2 TSMOM blend    : average sign of 21/63/126/252-day returns (Moskowitz-Ooi-Pedersen style)
  T3 MA 50/200      : long above, short below
  T4 Donchian 55/20 : turtle breakout (enter on 55-day high/low, exit on 20-day opposite)
  T5 Mean reversion : fade 20-day z-score beyond 2, hold 5 days
  T6 Ichimoku daily : side of the cloud"""
import os, sys, glob, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/ml'); import ctm_ml_v2 as M
VOL_T = 0.10

def load():
    P = {}
    for p in sorted(glob.glob(f'{M.DATA}/*_D1.csv')):
        s = os.path.basename(p)[:6]; d = pd.read_csv(p); d['date'] = pd.to_datetime(d.time, unit='s').dt.normalize()
        P[s] = d.set_index('date')[['open', 'high', 'low', 'close']]
    return P

def signals(d):
    c, h, l = d.close, d.high, d.low; out = {}
    out['T1 TSMOM 12m'] = np.sign(c / c.shift(252) - 1)
    out['T2 TSMOM blend'] = sum(np.sign(c / c.shift(k) - 1) for k in (21, 63, 126, 252)) / 4
    m50, m200 = c.rolling(50).mean(), c.rolling(200).mean(); out['T3 MA 50/200'] = np.sign(m50 - m200)
    hi55, lo55, hi20, lo20 = h.rolling(55).max().shift(), l.rolling(55).min().shift(), h.rolling(20).max().shift(), l.rolling(20).min().shift()
    pos = np.zeros(len(c)); cv = c.values
    for i in range(1, len(c)):
        p = pos[i - 1]
        if p == 0:
            p = 1 if cv[i] > hi55.iloc[i] else -1 if cv[i] < lo55.iloc[i] else 0
        elif p > 0 and cv[i] < lo20.iloc[i]: p = 0
        elif p < 0 and cv[i] > hi20.iloc[i]: p = 0
        pos[i] = p
    out['T4 Donchian 55/20'] = pd.Series(pos, index=c.index)
    z = (c - c.rolling(20).mean()) / c.rolling(20).std(); e = np.where(z > 2, -1, np.where(z < -2, 1, 0)).astype(float)
    mr = pd.Series(e, index=c.index).replace(0, np.nan).ffill(limit=4).fillna(0); out['T5 Mean reversion'] = mr
    mid = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    sa = ((mid(9) + mid(26)) / 2).shift(26); sb = mid(52).shift(26)
    out['T6 Ichimoku'] = pd.Series(np.where(c > np.maximum(sa, sb), 1, np.where(c < np.minimum(sa, sb), -1, 0)), index=c.index)
    return {k: v.fillna(0) for k, v in out.items()}

def market_returns(s, d, sig):
    r = d.close.pct_change(); vol = r.rolling(60).std() * np.sqrt(252)
    w = (VOL_T / vol).clip(upper=10 if s not in ('BTCUSD', 'ETHUSD') else 3) * sig      # notional weight
    fin = 0.10 if s in ('BTCUSD', 'ETHUSD') else 0.03 if s.startswith('XA') else 0.02
    spread = M.REAL.get(s, 0) / d.close
    net = w.shift(1) * r - (w.diff().abs() * spread / 2).shift(1).fillna(0) - (w.abs() * fin / 252).shift(1)
    return net.loc['2016':]                       # 2015 used for warm-up

def stats(x):
    x = x.dropna(); ann = x.mean() * 252; vol = x.std() * np.sqrt(252); eq = (1 + x).cumprod()
    return dict(ann=ann * 100, vol=vol * 100, sharpe=ann / vol if vol else 0, maxdd=(eq / eq.cummax() - 1).min() * 100)

if __name__ == '__main__':
    P = load(); R = {}                            # R[strategy][market] = daily net returns
    for s, d in P.items():
        for k, sig in signals(d).items(): R.setdefault(k, {})[s] = market_returns(s, d, sig)
    print('Portfolio of all 19 markets (forex 15 pairs, gold, silver, BTC, ETH), 2016-2026, net of spread + financing, 10% vol per market\n')
    print(f'{"strategy":20s} {"ann %":>7s} {"vol %":>6s} {"Sharpe":>7s} {"maxDD %":>8s}   per-year return %')
    port = {}
    for k, mk in R.items():
        df = pd.DataFrame(mk); pr = df.mean(axis=1); port[k] = pr; st = stats(pr)
        yr = (pr.groupby(pr.index.year).sum() * 100).round(1).to_dict()
        print(f'{k:20s} {st["ann"]:7.1f} {st["vol"]:6.1f} {st["sharpe"]:7.2f} {st["maxdd"]:8.1f}   {yr}')
    # per-market Sharpe table
    print('\nPer-market Sharpe (2016-2026):')
    tab = pd.DataFrame({k: {s: stats(v)['sharpe'] for s, v in mk.items()} for k, mk in R.items()}).round(2)
    print(tab.to_string())
    # walk-forward per-market selection: each year pick, per market, the strategy with best trailing-3-year Sharpe
    years = range(2019, 2027); sel_ret = []; picks = {}
    for Y in years:
        for s in P:
            best, bs = None, -9
            for k, mk in R.items():
                past = mk[s].loc[f'{Y - 3}':f'{Y - 1}']; sh = stats(past)['sharpe']
                if sh > bs: best, bs = k, sh
            sel_ret.append(R[best][s].loc[str(Y)].rename(s)); picks.setdefault(Y, {})[s] = best.split()[0]
    sel = pd.concat(sel_ret, axis=1).T.groupby(level=0).sum().T if False else None
    by_year = []
    for Y in years:
        cols = [R[[k for k in R if k.startswith(picks[Y][s] + ' ')][0]][s].loc[str(Y)].rename(s) for s in P]
        by_year.append(pd.concat(cols, axis=1).mean(axis=1))
    selp = pd.concat(by_year)
    print('\nWalk-forward PER-MARKET selection (pick best of T1-T6 per market on the previous 3 years, trade next year), 2019-2026:')
    st = stats(selp); print(f'{"per-market pick":20s} {st["ann"]:7.1f} {st["vol"]:6.1f} {st["sharpe"]:7.2f} {st["maxdd"]:8.1f}   {(selp.groupby(selp.index.year).sum() * 100).round(1).to_dict()}')
    for k in R:
        p2 = port[k].loc['2019':]; st = stats(p2)
        print(f'{"same for all: " + k.split()[0]:20s} {st["ann"]:7.1f} {st["vol"]:6.1f} {st["sharpe"]:7.2f} {st["maxdd"]:8.1f}')
    print('\nPicks per year:'); print(pd.DataFrame(picks).to_string())
