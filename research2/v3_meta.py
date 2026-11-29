"""Idea 3: can a second step improve v3-50? Uses the same walk-forward predictions (2021-2026).
(a) Does a HIGHER win probability mean a better trade? (bins of p among 50+ pip candidates)
(b) Meta-model: LightGBM trained only on PAST years' candidate trades (top 2% p, 50+ pips) to predict win/loss,
    then applied to the next year's v3-50 trades: skip when meta says 'weak'.
(c) Confidence sizing: risk 1.5x on the most confident half, 0.5x on the rest."""
import numpy as np, pandas as pd, lightgbm as lgb
from v3_smc import select_causal
P = pd.read_pickle('v3_smc_oos_base_v3.pkl'); D = pd.read_pickle('v3_data.pkl')
feats = [c for c in D.columns if c not in ('wL', 'wS', 'rL', 'rS', 'sym', 'time', 'bar', 'year', 'hour')]
P = P.join(D[feats])
cand = P[(P.tp_pips >= 50)].copy()
cand['pct'] = cand.groupby('year').p.rank(pct=True)
print('(a) Average R by win-probability bin (50+ pip candidates, all years):')
for lo, hi in ((0.9, 0.98), (0.98, 0.995), (0.995, 0.999), (0.999, 1.0)):
    g = cand[(cand.pct >= lo) & (cand.pct < hi)]; print(f'   top {100 - lo * 100:5.1f}% .. {100 - hi * 100:4.1f}%: n {len(g):6d}  win {g.w.mean() * 100:5.1f}%  avgR {g.r.mean():+.3f}')
# (b) meta model on candidates with pct >= 0.98, trained on past years only
cand2 = cand[cand.pct >= 0.98].copy(); cand2['meta'] = np.nan
for Y in range(2022, 2027):
    tr = cand2[cand2.year < Y]; te = cand2.year == Y
    m = lgb.train(dict(objective='binary', learning_rate=0.03, num_leaves=7, min_data_in_leaf=100, feature_fraction=0.7, verbose=-1, seed=1),
                  lgb.Dataset(tr[feats + ['p']], tr.w), 200)
    cand2.loc[te, 'meta'] = m.predict(cand2.loc[te, feats + ['p']])
base = select_causal(P, 50)           # the real v3-50 rule
T = select_causal(P.assign(meta=cand2.meta).loc[lambda x: x.index.isin(cand2.index)], 50)
# rebuild trades with meta score: run selection, then attach meta via (year, r, w) is ambiguous -> redo selection keeping index
def select_keep(P, minp, q=0.995, cap=10):
    from collections import deque
    S = P.sort_values('time'); win = deque(); out = []; busy = {}; wk = {}; thr = None
    for t, g in S.groupby('time', sort=True):
        while win and win[0][0] < t - 14 * 86400: win.popleft()
        if len(win) > 50: thr = np.quantile(np.concatenate([a for _, a in win]), q)
        win.append((t, g.p.values))
        if thr is None: continue
        for r in g[(g.p >= thr) & (g.tp_pips >= minp)].itertuples():
            if busy.get(r.sym, -1) >= r.bar or wk.get(r.week, 0) >= cap: continue
            out.append(r.Index); busy[r.sym] = r.bar + 48; wk[r.week] = wk.get(r.week, 0) + 1
    return out
idx = select_keep(P, 50); B = P.loc[idx, ['year', 'r', 'w', 'p']].copy(); B['meta'] = cand2.meta.reindex(idx)
B = B[B.year >= 2022]
def st(r, w=None):
    r = np.asarray(r); w = np.ones(len(r)) if w is None else np.asarray(w); x = r * w
    return f'trades {len(r):4d}  win {np.mean(r > 0) * 100:5.1f}%  avg R/trade {x.mean():+.3f}  total {x.sum():+6.1f}R  t {x.mean() / x.std() * np.sqrt(len(x)):+.2f}'
print('\n(b)/(c) v3-50 trades 2022-2026 (meta model trained only on earlier years):')
print('   v3-50 as is            ', st(B.r))
med = B.meta.median()
print('   meta filter (skip weak)', st(B.r[B.meta >= med]))
print('   meta filter (only weak)', st(B.r[B.meta < med]))
print('   confidence sizing 1.5/0.5', st(B.r, np.where(B.meta >= med, 1.5, 0.5)))
pm = B.p.median()
print('   size by v3 p 1.5/0.5   ', st(B.r, np.where(B.p >= pm, 1.5, 0.5)))
