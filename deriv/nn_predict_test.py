"""Neural network test the user asked for: learn from a long history of each volatility index and predict the next move.
Inputs: last 48 H1 returns (2 days) + hour/weekday. Target: direction of the next 1h and next 4h.
Train on the first 70% of the year, test on the last 30% (data the network never saw).
Also reports accuracy on the network's MOST CONFIDENT 5% and 1% of predictions (where a '75%' would have to appear)."""
import glob, os, numpy as np, pandas as pd
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
H = os.path.dirname(os.path.abspath(__file__)); X_all, Y1, Y4, split = [], [], [], []
for f in sorted(glob.glob(f'{H}/history/*_H1.csv.gz')):
    s = os.path.basename(f).split('_H1')[0]
    if not (s.startswith('R_') or s.startswith('1HZ')): continue
    d = pd.read_csv(f); c = d.close.values; r = np.diff(np.log(c)); t = pd.to_datetime(d.time.values[1:], unit='s')
    r = r / pd.Series(r).rolling(200, min_periods=50).std().bfill().values          # scale-free
    n = len(r)
    for i in range(48, n - 4):
        X_all.append(np.r_[r[i - 47:i + 1], np.sin(2 * np.pi * t[i].hour / 24), np.cos(2 * np.pi * t[i].hour / 24), t[i].dayofweek / 6])
        Y1.append(int(r[i + 1] > 0)); Y4.append(int(r[i + 1:i + 5].sum() > 0)); split.append(i < 0.7 * n)
X = np.array(X_all); split = np.array(split); sc = StandardScaler().fit(X[split]); X = sc.transform(X)
for name, Y in (('next 1 hour', np.array(Y1)), ('next 4 hours', np.array(Y4))):
    m = MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=60, early_stopping=True, random_state=1).fit(X[split], Y[split])
    p = m.predict_proba(X[~split])[:, 1]; y = Y[~split]; conf = np.abs(p - 0.5)
    acc = np.mean((p > 0.5) == y)
    line = f'{name}: train {split.sum():,} bars, test {len(y):,} bars  ->  accuracy {acc * 100:.1f}%'
    for q in (0.95, 0.99):
        k = conf >= np.quantile(conf, q); line += f' | most confident {100 - q * 100:.0f}%: {np.mean((p[k] > 0.5) == y[k]) * 100:.1f}% ({k.sum()} bars)'
    print(line)
print('Coin toss = 50%. A trackable pattern would show clearly above 50%, especially in the most confident predictions.')
