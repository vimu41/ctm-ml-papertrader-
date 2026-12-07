"""User question (Dec 7): can we find a pattern on Deriv synthetics (Step Index, Volatility, Jump, Boom/Crash) that
predicts the next H1 candle direction 75% of the time?
Test per index, 1 year H1: first 70% = search period, last 30% = unseen check.
 (1) Pattern hunt: every combination of the last 4 candle colours x hour of day (16 x 24 = 384 patterns).
     Keep patterns with >= 75% hit rate and >= 15 cases in the search period, then check them on unseen data.
 (2) LightGBM on 24 lagged returns + hour/day: direction accuracy on unseen data.
 (3) Same pattern hunt on a pure random walk of the same length -> how many 75% 'patterns' pure noise produces."""
import glob, os, numpy as np, pandas as pd, lightgbm as lgb
H = os.path.dirname(os.path.abspath(__file__)); rng = np.random.default_rng(7)

def hunt(r, hours):
    up = (r > 0).astype(int); n = len(r); cut = int(n * 0.7); found = []
    code = up[3:-1] * 8 + up[2:-2] * 4 + up[1:-3] * 2 + up[:-4]          # colours of the 4 candles before candle i
    nxt = up[4:]; hr = hours[4:]; idx = np.arange(4, n)
    for c in range(16):
        for h in range(24):
            m = (code == c) & (hr == h); tr = m & (idx < cut); te = m & (idx >= cut)
            if tr.sum() < 15: continue
            for d in (1, 0):
                hit = np.mean(nxt[tr] == d)
                if hit >= 0.75:
                    found.append((c, h, d, tr.sum(), hit, te.sum(), np.mean(nxt[te] == d) if te.sum() else np.nan))
    return found

def ml_acc(r, t):
    X = pd.DataFrame({f'l{k}': pd.Series(r).shift(k) for k in range(24)}); X['h'] = t.hour; X['d'] = t.dayofweek
    y = (pd.Series(r).shift(-1) > 0).astype(int); X = X.iloc[24:-1]; y = y.iloc[24:-1]; cut = int(len(X) * 0.7)
    m = lgb.train(dict(objective='binary', learning_rate=0.03, num_leaves=15, min_data_in_leaf=50, verbose=-1, seed=1),
                  lgb.Dataset(X.iloc[:cut], y.iloc[:cut]), 300)
    return np.mean((m.predict(X.iloc[cut:]) > 0.5) == y.iloc[cut:].values), len(X) - cut

rows = []
for f in sorted(glob.glob(f'{H}/history/*_H1.csv.gz')):
    s = os.path.basename(f).split('_H1')[0]; d = pd.read_csv(f).iloc[3:]
    t = pd.to_datetime(d.time.values[1:], unit='s'); r = np.diff(np.log(d.close.values))
    F = hunt(r, t.hour.values); acc, nte = ml_acc(r, t)
    held = [x for x in F if x[5] >= 5 and x[6] >= 0.75]
    rows.append(dict(index=s, bars=len(r), patterns_75pct_in_search=len(F),
                     their_avg_hit_unseen=round(np.nanmean([x[6] for x in F]) * 100, 1) if F else None,
                     still_75pct_unseen=len(held), ml_accuracy_unseen=round(acc * 100, 1), unseen_bars=nte))
T = pd.DataFrame(rows); print(T.to_string(index=False))
noise = [len(hunt(rng.standard_normal(8780), (np.arange(8780) % 24))) for _ in range(20)]
print(f'\nPure random walk (20 runs, same length): {np.mean(noise):.1f} "75% patterns" found on average in the search period.')
print('A real edge would show: many more 75% patterns than noise, and those patterns still near 75% on unseen data, ML accuracy well above 50%.')
