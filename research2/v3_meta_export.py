"""Train the final v3-50 meta model on all 2021-2026 walk-forward candidates and export it as JSON trees for the bot."""
import json, math, numpy as np, pandas as pd, lightgbm as lgb
P = pd.read_pickle('v3_smc_oos_base_v3.pkl'); D = pd.read_pickle('v3_data.pkl')
feats = [c for c in D.columns if c not in ('wL', 'wS', 'rL', 'rS', 'sym', 'time', 'bar', 'year', 'hour')]
P = P.join(D[feats]); c = P[P.tp_pips >= 50].copy(); c['pct'] = c.groupby('year').p.rank(pct=True); c = c[c.pct >= 0.98]
params = dict(objective='binary', learning_rate=0.03, num_leaves=7, min_data_in_leaf=100, feature_fraction=0.7, verbose=-1, seed=1)
# threshold = median of the walk-forward (out-of-sample) meta scores on real v3-50 trades, as in the test
oos = []
for Y in range(2022, 2027):
    tr = c[c.year < Y]; te = c[c.year == Y]
    m = lgb.train(params, lgb.Dataset(tr[feats + ['p']], tr.w), 200); oos += list(m.predict(te[feats + ['p']]))
m = lgb.train(params, lgb.Dataset(c[feats + ['p']], c.w), 200); j = m.dump_model()
F = []; T = []; Lc = []; Rc = []; G = []; leaves = []; roots = []
def enc(n):
    if 'leaf_value' in n: leaves.append(n['leaf_value']); return -len(leaves)
    i = len(F); F.append(n['split_feature']); T.append(n['threshold']); G.append(0 if n['missing_type'] == 'None' else (1 if n['default_left'] else 2)); Lc.append(0); Rc.append(0)
    Lc[i] = enc(n['left_child']); Rc[i] = enc(n['right_child']); return i
for t in j['tree_info']: roots.append(enc(t['tree_structure']))
M = dict(f=F, t=T, l=Lc, r=Rc, m=G, v=leaves, root=roots)
def walk(M, x):
    s = 0.0
    for nd in M['root']:
        while nd >= 0:
            v = x[M['f'][nd]]; left = ((0 <= M['t'][nd]) if M['m'][nd] == 0 else M['m'][nd] == 1) if v != v else v <= M['t'][nd]
            nd = M['l'][nd] if left else M['r'][nd]
        s += M['v'][-nd - 1]
    return 1 / (1 + math.exp(-s))
X = c[feats + ['p']].values[:2000]
print('parity max diff', max(abs(walk(M, x) - p) for x, p in zip(X, m.predict(X))))
thr = float(np.median(oos))
out = {'feats': feats + ['p'], 'M': M, 'threshold': round(thr, 4), 'trained_rows': int(len(c)),
       'note': 'meta model for v3-50: trade only if meta prob >= threshold (walk-forward 2022-26: 91 trades, win 57.1%, +0.37R vs v3-50 +0.18R)'}
json.dump(out, open('/home/claude/ctm-ml-papertrader-/model_v3_meta.json', 'w'), separators=(',', ':'))
print('rows', len(c), 'threshold', round(thr, 4))
