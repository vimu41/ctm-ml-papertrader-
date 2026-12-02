"""Does the RSI reversal that worked in the last 2 weeks (RSI<30 buy / >70 sell, SL 1 ATR, TP 1.5 ATR) hold over 2015-2026?"""
import sys, glob, os, numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/ml'); import ctm_ml_v2 as M
out = []
for p in sorted(glob.glob(f'{M.DATA}/*_H1.csv')):
    s = os.path.basename(p)[:6]
    if s in ('BTCUSD', 'ETHUSD'): continue
    h = pd.read_csv(p); h = h[h.time >= 1420070400].reset_index(drop=True)
    o, hi, lo, c = (h[k].values for k in ('open', 'high', 'low', 'close')); n = len(c)
    tr = np.maximum(hi - lo, np.maximum(abs(hi - np.r_[c[0], c[:-1]]), abs(lo - np.r_[c[0], c[:-1]]))); atr = pd.Series(tr).rolling(14).mean().values
    d = pd.Series(c).diff(); rsi = (100 - 100 / (1 + d.clip(lower=0).rolling(14).mean() / (-d.clip(upper=0)).rolling(14).mean())).values
    hour = pd.to_datetime(h.time, unit='s').dt.hour.values; cost = M.REAL.get(s, 0); busy = -1
    for i in range(20, n - 2):
        if i <= busy or hour[i] in (20, 21, 22) or not atr[i] > 0: continue
        sd = 1 if rsi[i] < 30 else -1 if rsi[i] > 70 else 0
        if not sd: continue
        e = o[i + 1]; sl, tp = e - sd * atr[i], e + sd * 1.5 * atr[i]; r = None
        for j in range(i + 1, min(n, i + 49)):
            if (lo[j] <= sl) if sd > 0 else (hi[j] >= sl): r = -1.0; break
            if (hi[j] >= tp) if sd > 0 else (lo[j] <= tp): r = 1.5; break
        if r is None: j = min(n - 1, i + 48); r = sd * (c[j] - e) / atr[i]
        out.append((s, pd.to_datetime(h.time[i], unit='s').year, r - cost / atr[i], r)); busy = j
T = pd.DataFrame(out, columns=['sym', 'year', 'net', 'gross'])
print(f'RSI reversal, 15 forex/metal symbols, H1, 2015-2026, one trade per pair at a time: {len(T)} trades')
print(f'win {np.mean(T.gross > 0) * 100:.1f}%  gross avgR {T.gross.mean():+.3f}  net (spread) {T.net.mean():+.3f}  t {T.net.mean() / T.net.std() * np.sqrt(len(T)):+.1f}')
print('per year net avgR:', T.groupby('year').net.mean().round(3).to_dict())
