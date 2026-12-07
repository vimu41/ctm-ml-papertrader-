"""ChatGPT's round-2 point: random-direction is a weak null for a skewed spike process. Better null: each index's own
daily returns, de-meaned (true EV = 0) and resampled in 5-day blocks, keeping the spike/drift shape. How often does
'trade with the drift every day' (1/6 equity per index, costs incl.) make >= the real +31% in one year by luck?"""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); rng = np.random.default_rng(11)
SYMS = ['BOOM1000', 'BOOM500', 'BOOM300N', 'CRASH1000', 'CRASH500', 'CRASH300N']; COST = 0.075 / 365
R = {}
for s in SYMS:
    d = pd.read_csv(f'{H}/history/{s}_H1.csv.gz').iloc[3:]; d['day'] = pd.to_datetime(d.time, unit='s').dt.normalize()
    c = d.groupby('day').close.last().iloc[1:-1]; r = c.pct_change().dropna().values
    R[s] = (-r if s.startswith('BOOM') else r)                     # drift-direction daily return
n = min(len(v) for v in R.values()); real = np.mean([R[s][:n] - COST for s in SYMS], axis=0)
real_tot = (np.prod(1 + real) - 1) * 100
sims = []
for _ in range(5000):
    port = np.zeros(n)
    for s in SYMS:
        x = R[s] - R[s].mean(); starts = rng.integers(0, len(x) - 5, n // 5 + 1)
        port += np.concatenate([x[a:a + 5] for a in starts])[:n] - COST
    sims.append((np.prod(1 + port / 6) - 1) * 100)
sims = np.array(sims)
print(f'Real drift portfolio, 1 year: {real_tot:+.1f}%')
print(f'Zero-EV null (5,000 simulated years): median {np.median(sims):+.1f}%, 5%-95% range {np.percentile(sims, 5):+.1f}% .. {np.percentile(sims, 95):+.1f}%')
print(f'Share of zero-EV years that did as well as the real year: {np.mean(sims >= real_tot) * 100:.1f}%  (below 5% would hint at a real drift edge)')
