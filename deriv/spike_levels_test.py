"""Owner's Boom/Crash idea (9 Dec): drift trade + catch spikes on M1 at strong support/resistance lines
(from D1/4H/1H). The whole idea works only if spikes come MORE OFTEN when price touches a strong line than at a
random moment. Test that directly on 45 days of M1 data (6 indices), all levels causal (known at that time).

Boom: spike = up move; 'line' = support below price (swing lows of 1H/4H, previous day's low).
Crash: mirror (spike down, resistance above).
Touch = the M1 candle reaches within 0.05% of a line, coming from the drift side.
For each touch: open a spike trade (BUY Boom / SELL Crash) at that candle's close, hold up to N minutes,
close at the first spike (take the spike candle's close) or at N minutes. Compare with the same trade opened at
EVERY minute (the base rate). Also: spike chance vs minutes since the last spike (does 'a spike is due' exist?).
Costs not included here (they only make it worse)."""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))

def swings(x, k, low=True):
    """causal swing points: bar i is a swing low if lowest of i-k..i+k; known only at i+k."""
    v = x.values; out = np.full(len(v), np.nan)
    for i in range(k, len(v) - k):
        w = v[i - k:i + k + 1]
        if (low and v[i] == w.min()) or (not low and v[i] == w.max()): out[i + k] = v[i]
    return pd.Series(out, index=x.index)

rows, due = [], []
for s in ['BOOM300N', 'BOOM500', 'BOOM1000', 'CRASH300N', 'CRASH500', 'CRASH1000']:
    boom = s.startswith('BOOM'); sg = 1 if boom else -1
    m = pd.read_csv(f'{H}/history/{s}_M1.csv.gz'); m['t'] = pd.to_datetime(m.time, unit='s'); m = m.set_index('t')
    # spike candle: move in the spike direction larger than 8x the median candle body
    mv = (m.close - m.open) * sg; med = (m.close - m.open).abs().rolling(1440, min_periods=200).median()
    spike = (mv > 8 * med).values
    # lines from higher timeframes (causal)
    lines = []
    for rule, k in (('1h', 5), ('4h', 3)):
        g = m.resample(rule).agg({'high': 'max', 'low': 'min'}).dropna()
        sw = swings(g.low if boom else g.high, k, low=boom).dropna()
        sw.index = sw.index + pd.Timedelta(rule)          # known only after the confirming bar closes
        lines.append(sw)
    d = m.resample('1D').agg({'high': 'max', 'low': 'min'}).dropna()
    prev = (d.low if boom else d.high).shift(1).dropna(); prev.index = prev.index + pd.Timedelta('1D'); lines.append(prev)
    L = pd.concat(lines).sort_index()
    known = []; li = 0; times = L.index.values; vals = L.values
    c = m.close.values; lo = m.low.values; hi = m.high.values; n = len(m)
    touch = np.zeros(n, bool)
    for i, t in enumerate(m.index.values):
        while li < len(times) and times[li] <= t: known.append(vals[li]); li += 1
        if not known: continue
        kk = np.array(known[-60:])                          # the most recent 60 lines
        px = lo[i] if boom else hi[i]
        near = np.abs(px - kk) / kk < 0.0005
        side = (c[i] > kk) if boom else (c[i] < kk)         # still on the drift side (has not broken through)
        touch[i] = bool((near & side).any())
    sp_idx = np.where(spike)[0]
    for N in (15, 60):
        res = np.full(n, np.nan)
        for i in range(n - N - 1):
            j = sp_idx[np.searchsorted(sp_idx, i + 1)] if np.searchsorted(sp_idx, i + 1) < len(sp_idx) else n
            e = min(j, i + N)
            res[i] = (c[e] - c[i]) / c[i] * sg * 100      # % return of the spike trade
        base = res[~np.isnan(res)]; tt = res[touch & ~np.isnan(res)]
        hit_b = np.mean([np.searchsorted(sp_idx, i + 1) < len(sp_idx) and sp_idx[np.searchsorted(sp_idx, i + 1)] <= i + N for i in range(0, n - N - 1, 7)])
        hit_t = np.mean([np.searchsorted(sp_idx, i + 1) < len(sp_idx) and sp_idx[np.searchsorted(sp_idx, i + 1)] <= i + N for i in np.where(touch[:n - N - 1])[0]])
        se = tt.std() / np.sqrt(len(tt)) if len(tt) > 1 else np.nan
        rows.append(dict(index=s, hold_min=N, touches=len(tt), spike_chance_at_line=round(hit_t * 100, 1), spike_chance_any_minute=round(hit_b * 100, 1),
                         avg_trade_at_line_pct=round(tt.mean(), 4), avg_trade_any_minute_pct=round(base.mean(), 4), t_stat=round((tt.mean() - base.mean()) / se, 2) if se else None))
    # 'spike is due'? chance of a spike in the next 15 min by minutes since the last spike
    last = -10 ** 9; since = np.zeros(n)
    for i in range(n):
        since[i] = i - last
        if spike[i]: last = i
    nxt = np.array([np.searchsorted(sp_idx, i + 1) < len(sp_idx) and sp_idx[np.searchsorted(sp_idx, i + 1)] <= i + 15 for i in range(n)])
    for a, b in ((0, 15), (15, 60), (60, 180), (180, 10 ** 9)):
        k = (since >= a) & (since < b)
        if k.sum() > 50: due.append(dict(index=s, minutes_since_last_spike=f'{a}-{b if b < 10**9 else "+"}', cases=int(k.sum()), spike_in_next_15min_pct=round(nxt[k].mean() * 100, 1)))
T = pd.DataFrame(rows); print(T.to_string(index=False))
print('\nIs a spike "due" after a long drift? (spike chance in the next 15 min, by time since the last spike)')
print(pd.DataFrame(due).to_string(index=False))
print('\nRead: an edge needs spike_chance_at_line clearly above spike_chance_any_minute AND avg_trade_at_line > 0 with t_stat > 2 on most indices.')
