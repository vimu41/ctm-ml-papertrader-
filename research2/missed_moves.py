"""Missed-move analysis: since the bots started (19 Nov 2026), which big moves happened, what did the bots' models say
just before each one, and would looser filters or simple technical rules have caught them - at what cost in false signals?"""
import csv, glob, os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
START = pd.Timestamp('2026-11-19 05:00')
sig3 = pd.read_csv(f'{H}/../data/signals.csv'); sig3['t'] = pd.to_datetime(sig3.bar_utc)
sig3 = sig3.drop_duplicates(['symbol', 't'], keep='last').set_index(['symbol', 't'])
sig2 = pd.read_csv(f'{H}/../fx_v2/data/signals.csv'); sig2['t'] = pd.to_datetime(sig2.bar_utc)
sig2 = sig2.drop_duplicates(['symbol', 't'], keep='last').set_index(['symbol', 't'])
rows, moves = [], []
for f in sorted(glob.glob(f'{H}/recent/*_H1.csv')):
    s = os.path.basename(f).split('_')[0]; h = pd.read_csv(f); h['t'] = pd.to_datetime(h.time, unit='s')
    o, hi, lo, c = (h[k].values for k in ('open', 'high', 'low', 'close')); n = len(c)
    tr = np.maximum(hi - lo, np.maximum(abs(hi - np.r_[c[0], c[:-1]]), abs(lo - np.r_[c[0], c[:-1]]))); atr = pd.Series(tr).rolling(14).mean().values
    e50, e200 = pd.Series(c).ewm(span=50).mean().values, pd.Series(c).ewm(span=200).mean().values
    hi24, lo24 = pd.Series(hi).shift(1).rolling(24).max().values, pd.Series(lo).shift(1).rolling(24).min().values
    d = pd.Series(c).diff(); rsi = (100 - 100 / (1 + d.clip(lower=0).rolling(14).mean() / (-d.clip(upper=0)).rolling(14).mean())).values
    for i in range(220, n - 1):
        if h.t[i] < START or not atr[i] > 0: continue
        res = {}
        for sd in (1, -1):               # our trade: enter at close, SL 1 ATR, TP 1.5 ATR, 48 bars
            e = c[i]; sl, tp = e - sd * atr[i], e + sd * 1.5 * atr[i]; r = None
            for j in range(i + 1, min(n, i + 49)):
                if (lo[j] <= sl) if sd > 0 else (hi[j] >= sl): r = -1; break
                if (hi[j] >= tp) if sd > 0 else (lo[j] <= tp): r = 1.5; break
            res[sd] = r
            fav = (max(hi[i + 1:i + 25]) - e) if sd > 0 else (e - min(lo[i + 1:i + 25])) if i + 1 < n else 0
            adv = (e - min(lo[i + 1:i + 7])) if sd > 0 else (max(hi[i + 1:i + 7]) - e)
            res[f'fav{sd}'] = fav / atr[i]; res[f'adv{sd}'] = adv / atr[i]
        k = (s, h.t[i]); p3 = sig3.loc[k] if k in sig3.index else None; p2 = sig2.loc[k] if k in sig2.index else None
        rows.append(dict(sym=s, t=h.t[i], hour=h.t[i].hour, rL=res[1], rS=res[-1], favL=res['fav1'], favS=res['fav-1'], advL=res['adv1'], advS=res['adv-1'],
                         p3L=p3.pred_long if p3 is not None else np.nan, p3S=p3.pred_short if p3 is not None else np.nan, thr=p3.thr if p3 is not None else np.nan,
                         act3=p3.action if p3 is not None else '', p2L=p2.pred_long if p2 is not None else np.nan, p2S=p2.pred_short if p2 is not None else np.nan,
                         trendL=c[i] > e200[i] and e50[i] > e200[i], trendS=c[i] < e200[i] and e50[i] < e200[i],
                         brkL=c[i] > hi24[i], brkS=c[i] < lo24[i], rsi=rsi[i], tp_pips=1.5 * atr[i]))
D = pd.DataFrame(rows)
print(f'Period {D.t.min()} .. {D.t.max()}  ·  {D.sym.nunique()} symbols  ·  {len(D)} H1 bars checked\n')
print(f'Any random bar: long wins {np.mean(D.rL == 1.5) * 100:.1f}%, short wins {np.mean(D.rS == 1.5) * 100:.1f}% (break-even 40%)\n')
# big moves: >= 4 ATR in 24h with < 1 ATR against in the first 6h; keep the first bar of each cluster
big = []
for sd, fv, ad in ((1, 'favL', 'advL'), (-1, 'favS', 'advS')):
    m = D[(D[fv] >= 4) & (D[ad] < 1)].sort_values(['sym', 't'])
    last = {}
    for r in m.itertuples():
        if r.sym in last and (r.t - last[r.sym]).total_seconds() < 12 * 3600: last[r.sym] = r.t; continue
        last[r.sym] = r.t; big.append((r.Index, sd))
print(f'BIG MOVES (>= 4 ATR within 24h, < 1 ATR against first): {len(big)}')
print(f'{"pair":7s} {"start (UTC)":17s} {"dir":4s} {"size":>5s} {"v3 P":>6s} {"thr":>6s} {"v3 rank":>8s} {"v2 R":>6s}  {"trend":5s} {"24h brk":7s}  bot action')
allp = pd.concat([D.p3L, D.p3S]).dropna()
caught3 = caught2 = trend_ok = brk_ok = 0
for idx, sd in sorted(big, key=lambda x: D.t[x[0]]):
    r = D.loc[idx]; p = r.p3L if sd > 0 else r.p3S; p2 = r.p2L if sd > 0 else r.p2S
    rank = (allp < p).mean() * 100 if p == p else np.nan
    tr_ok = r.trendL if sd > 0 else r.trendS; bk = r.brkL if sd > 0 else r.brkS
    caught3 += (p >= r.thr) if p == p else 0; caught2 += (p2 > 0.10) if p2 == p2 else 0; trend_ok += tr_ok; brk_ok += bk
    print(f'{r.sym:7s} {str(r.t)[:16]:17s} {"BUY" if sd > 0 else "SELL":4s} {r.favL if sd > 0 else r.favS:5.1f} {p:6.3f} {r.thr:6.3f} {rank:7.1f}% {p2:+6.2f}  {"yes" if tr_ok else "no":5s} {"yes" if bk else "no":7s}  {r.act3}')
print(f'\nv3 P above its threshold at the start: {caught3}/{len(big)} · v2 above +0.10R: {caught2}/{len(big)} · EMA trend agreed: {trend_ok}/{len(big)} · 24h breakout: {brk_ok}/{len(big)}')
# what would each rule have done over ALL bars in the period (the false-signal side)
print('\nIf we had traded EVERY bar where a rule fired in this period (SL 1 ATR, TP 1.5 ATR; win = TP first):')
def show(name, mL, mS):
    r = pd.concat([D.rL[mL], D.rS[mS]]).dropna(); 
    if len(r): print(f'  {name:44s} signals {len(r):5d}   win {np.mean(r > 0) * 100:5.1f}%   avg R {r.mean():+.3f}')
pL, pS = D.p3L, D.p3S; ok = ~D.hour.isin([20, 21, 22])
for q in (0.995, 0.98, 0.95, 0.90):
    th = allp.quantile(q); show(f'v3 top {100 - q * 100:.1f}% probability', ok & (pL >= th) & (pL >= pS), ok & (pS >= th) & (pS > pL))
show('v2 predicted R > +0.10', ok & (D.p2L > 0.10) & (D.p2L >= D.p2S), ok & (D.p2S > 0.10) & (D.p2S > D.p2L))
show('EMA 50/200 trend (trade with trend, every bar)', ok & D.trendL, ok & D.trendS)
show('24h breakout (new 24h high/low close)', ok & D.brkL, ok & D.brkS)
show('24h breakout + EMA trend', ok & D.brkL & D.trendL, ok & D.brkS & D.trendS)
show('RSI < 30 buy / > 70 sell (reversal)', ok & (D.rsi < 30), ok & (D.rsi > 70))
show('Random (every bar, both sides)', ok, ok)
