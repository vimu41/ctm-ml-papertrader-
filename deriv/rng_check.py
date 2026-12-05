"""Can the Deriv volatility-index generator be 'tracked'? Statistical randomness checks on 1 year of H1 data per index:
  - autocorrelation of returns at lags 1-24 (any memory in direction?)
  - runs test on up/down signs (streaks longer/shorter than chance?)
  - hour-of-day and day-of-week mean returns (any time pattern?)
If the generator were trackable, these would show values clearly outside the random band."""
import glob, os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); rows = []
for f in sorted(glob.glob(f'{H}/history/*_H1.csv.gz')):
    s = os.path.basename(f).split('_H1')[0]
    if not (s.startswith('R_') or s.startswith('1HZ')): continue
    c = pd.read_csv(f).close.values; r = np.diff(np.log(c)); n = len(r); band = 2 / np.sqrt(n)
    ac = [np.corrcoef(r[:-k], r[k:])[0, 1] for k in range(1, 25)]
    sg = np.sign(r[r != 0]); runs = 1 + np.sum(sg[1:] != sg[:-1]); p = np.mean(sg > 0)
    exp = 1 + 2 * len(sg) * p * (1 - p); sd = np.sqrt(2 * len(sg) * p * (1 - p) * (2 * len(sg) * p * (1 - p) - 1) / (len(sg) - 1)) if len(sg) > 1 else 1
    t = pd.to_datetime(pd.read_csv(f).time.values[1:], unit='s')
    hr = pd.Series(r).groupby(t.hour).mean() / (r.std() / np.sqrt(n / 24))
    rows.append(dict(index=s, bars=n, up_pct=round(p * 100, 1), max_abs_autocorr=round(max(map(abs, ac)), 4), random_band=round(band, 4),
                     lags_outside_band=sum(abs(a) > band for a in ac), runs_z=round((runs - exp) / sd, 2), max_hour_z=round(hr.abs().max(), 2)))
T = pd.DataFrame(rows); print(T.to_string(index=False))
print(f'\nWith pure randomness we expect: ~1 of 24 lags outside the band by chance, |runs z| < 2, max hour |z| around 2-3 (24 hours tested).')
print(f'Total lags outside band: {T.lags_outside_band.sum()} of {24 * len(T)} (expected about {0.05 * 24 * len(T):.0f} by chance)')
