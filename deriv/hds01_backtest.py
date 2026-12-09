"""CTM-HDS-01 (Hybrid Drift-Spike) — owner's Boom/Crash method as specified by ChatGPT + Gemini (round 3, 9 Dec).
Pre-registered rules, no tuning. 45 days of M1, 6 indices. Units: % of price for the SAME lot on both legs.
Job A drift (Boom SELL; Crash mirror): H4 EMA20<EMA50 and EMA50 falling; H1 lower high + lower low (last two
  confirmed swings); M15 pullback (prev high > EMA20) then close < EMA20 and < prev low. SL 1.5xATR14(H1),
  TP 3xATR14(H1), max 24h, one basket at a time, 4h cooldown after a basket.
Job B spike legs (BUY Boom / SELL Crash), only while drift is in profit: same lot, max 3 per basket, one at a time.
  TP +3xATR14(M1), SL -1xATR14(M1), max 15 min. Triggers:
   V1 level: M1 low within 0.5xATR(M1) of a causal H1/H4 swing low (owner's rule)
   V2 level + compression: V1 and mean TR(last 5) / median TR(previous 60) <= 0.65 (ChatGPT)
   V3 level + impulse: V1 and the last M1 candle moved in the spike direction > 2xATR(M1) (Gemini, clustering)
   V0 drift only (no spike legs)
Breakeven shield: after a losing spike leg, tighten the drift SL so drift profit at the SL >= accumulated spike
  losses + costs; if price is already past it, close everything.
Costs: 0.01% of price per leg round trip; stops on a spike candle fill at the candle extreme.
Null: for each variant, the same machinery with the spike trigger replaced by a random draw at the variant's own
  trigger rate (200 runs) -> does the trigger beat random timing?"""
import os, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); COST = 0.0001; RNG = np.random.default_rng(5)

def ema(x, n): return x.ewm(span=n, adjust=False).mean()
def atr(df, n):
    pc = df.close.shift(1); tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()
def rs(m, rule):
    g = m.resample(rule, label='right', closed='left').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    return g                                                     # labelled at bar END = time it is known

def prep(s):
    m = pd.read_csv(f'{H}/history/{s}_M1.csv.gz'); m.index = pd.to_datetime(m.time, unit='s') + pd.Timedelta('1min'); m = m[['open', 'high', 'low', 'close']]
    boom = s.startswith('BOOM'); d = -1 if boom else 1          # drift direction
    h4, h1, m15 = rs(m, '4h'), rs(m, '1h'), rs(m, '15min')
    e20, e50 = ema(h4.close, 20), ema(h4.close, 50)
    h4ok = ((e20 < e50) & (e50 < e50.shift(1))) if boom else ((e20 > e50) & (e50 > e50.shift(1)))
    # H1 structure: last two confirmed swing highs/lows (k=3, known 3 bars later)
    def sw(x, low):
        v = x.values; o = np.full(len(v), np.nan)
        for i in range(3, len(v) - 3):
            w = v[i - 3:i + 4]
            if (low and v[i] == w.min()) or (not low and v[i] == w.max()): o[i + 3] = v[i]
        return pd.Series(o, index=x.index)
    shi, slo = sw(h1.high, False), sw(h1.low, True)
    def last2(sr):
        a = sr.dropna(); p = a.shift(1); return a, p
    a_h, p_h = last2(shi); a_l, p_l = last2(slo)
    lh = (a_h < p_h).reindex(h1.index).ffill().fillna(False); ll = (a_l < p_l).reindex(h1.index).ffill().fillna(False)
    hh = (a_h > p_h).reindex(h1.index).ffill().fillna(False); hl = (a_l > p_l).reindex(h1.index).ffill().fillna(False)
    h1ok = (lh & ll) if boom else (hh & hl)
    a1 = atr(h1, 14)
    e15 = ema(m15.close, 20)
    if boom: sig = (m15.high.shift(1) > e15.shift(1)) & (m15.close < e15) & (m15.close < m15.low.shift(1))
    else: sig = (m15.low.shift(1) < e15.shift(1)) & (m15.close > e15) & (m15.close > m15.high.shift(1))
    S = pd.DataFrame({'sig': sig})
    S['h4'] = h4ok.reindex(S.index, method='ffill'); S['h1'] = h1ok.reindex(S.index, method='ffill'); S['a1'] = a1.reindex(S.index, method='ffill')
    S = S[S.sig & S.h4.fillna(False).astype(bool) & S.h1.fillna(False).astype(bool) & S.a1.notna()]
    # M1 features
    a_m = atr(m, 14); pc = m.close.shift(1)
    tr = pd.concat([m.high - m.low, (m.high - pc).abs(), (m.low - pc).abs()], axis=1).max(axis=1)
    comp = tr.rolling(5).mean() / tr.shift(5).rolling(60).median()
    body = (m.close - m.open) * (-d); med = (m.close - m.open).abs().rolling(1440, min_periods=200).median()
    spike = (body > 8 * med).values
    impulse = (body > 2 * a_m).values
    # causal support (Boom) / resistance (Crash) lines from H1 and H4 swings
    lines = pd.concat([sw(h1.low if boom else h1.high, boom).dropna(), sw(h4.low if boom else h4.high, boom).dropna()]).sort_index()
    near = np.zeros(len(m), bool); li = 0; known = []; lt = lines.index.values; lv = lines.values
    px = (m.low if boom else m.high).values; cl = m.close.values; am = a_m.values
    for i, t in enumerate(m.index.values):
        while li < len(lt) and lt[li] <= t: known.append(lv[li]); li += 1
        if known and not np.isnan(am[i]):
            k = np.array(known[-40:])
            ok = (np.abs(px[i] - k) <= 0.5 * am[i]) & ((cl[i] > k) if boom else (cl[i] < k))
            near[i] = ok.any()
    return dict(m=m, d=d, sig=S, am=am, comp=comp.values, spike=spike, impulse=impulse, near=near)

def run(P, variant, rand_rate=None):
    m, d = P['m'], P['d']; o, hi, lo, cl = m.open.values, m.high.values, m.low.values, m.close.values
    t_idx = m.index; am = P['am']; n = len(m)
    trig = {'V1': P['near'], 'V2': P['near'] & (np.nan_to_num(P['comp'], nan=9) <= 0.65), 'V3': P['near'] & P['impulse']}.get(variant)
    sig_pos = t_idx.searchsorted(P['sig'].index)
    baskets, legs, elig = [], [], 0
    free_from = 0
    for k, i0 in enumerate(sig_pos):
        if i0 >= n - 2 or i0 < free_from: continue
        a1 = P['sig'].a1.iloc[k] / cl[i0]                       # H1 ATR as % of price
        e = cl[i0]; sl = e * (1 - d * 1.5 * a1); tp = e * (1 + d * 3 * a1)
        spk_pnl = 0.0; nlegs = 0; leg = None; tot = -COST; end = min(n - 1, i0 + 24 * 60)
        i = i0 + 1; exit_px = None
        while i <= end:
            # spike leg management
            if leg is not None:
                le, lsl, ltp, li0 = leg
                if (d < 0 and hi[i] >= ltp) or (d > 0 and lo[i] <= ltp): r = abs(ltp / le - 1); leg = None
                elif (d < 0 and lo[i] <= lsl) or (d > 0 and hi[i] >= lsl): r = -abs(lsl / le - 1); leg = None
                elif i - li0 >= 15: r = -d * (cl[i] / le - 1); leg = None
                else: r = None
                if r is not None:
                    r -= COST; spk_pnl += r; legs.append(r)
                    if spk_pnl < 0:                                 # breakeven shield
                        need = -spk_pnl + 2 * COST; shield = e * (1 + d * need)   # drift price that pays the losses
                        if d < 0: sl = min(sl, shield)
                        else: sl = max(sl, shield)
                        if (d < 0 and cl[i] >= sl) or (d > 0 and cl[i] <= sl): exit_px = cl[i]; break
            # drift exits
            if d < 0:
                if hi[i] >= sl: exit_px = hi[i] if P['spike'][i] else max(sl, o[i]); break
                if lo[i] <= tp: exit_px = tp; break
            else:
                if lo[i] <= sl: exit_px = lo[i] if P['spike'][i] else min(sl, o[i]); break
                if hi[i] >= tp: exit_px = tp; break
            # new spike leg?
            if variant != 'V0' and leg is None and nlegs < 3 and d * (cl[i] / e - 1) > 0 and not np.isnan(am[i]):
                elig += 1
                go = (RNG.random() < rand_rate) if rand_rate is not None else trig[i]
                if go:
                    le = cl[i]; ad = am[i]
                    leg = (le, le + d * ad, le - d * 3 * ad, i); nlegs += 1     # spike dir = -d
            i += 1
        if exit_px is None: exit_px = cl[min(i, n - 1)]
        if leg is not None:                                        # close an open leg with the basket
            r = -d * (exit_px / leg[0] - 1) - COST; spk_pnl += r; legs.append(r)
        drift = d * (exit_px / e - 1)
        baskets.append(drift - COST + spk_pnl)
        free_from = i + 4 * 60
    return np.array(baskets) * 100, np.array(legs) * 100, elig

def tstat(x): return x.mean() / x.std(ddof=1) * np.sqrt(len(x)) if len(x) > 2 and x.std() > 0 else np.nan
rows = []; nulls = []
for s in ['BOOM300N', 'BOOM500', 'BOOM1000', 'CRASH300N', 'CRASH500', 'CRASH1000']:
    P = prep(s)
    for v in ['V0', 'V1', 'V2', 'V3']:
        b, l, el = run(P, v)
        row = dict(index=s, variant=v, baskets=len(b), basket_total_pct=round(b.sum(), 2), basket_t=round(tstat(b), 2),
                   legs=len(l), leg_avg_pct=round(l.mean(), 4) if len(l) else None)
        if v != 'V0' and len(l):
            rate = len(l) / max(el, 1); ms = []
            for _ in range(200):
                _, lr, _ = run(P, v, rand_rate=rate); ms.append(lr.mean() if len(lr) else 0)
            ms = np.array(ms); row['null_leg_avg_pct'] = round(ms.mean(), 4); row['p_vs_random'] = round(np.mean(ms >= l.mean()), 3)
        rows.append(row); print(row, flush=True)
T = pd.DataFrame(rows)
print('\n' + T.to_string(index=False))
print('\nPortfolio of 6 indices by variant (sum of basket results, % of one lot notional):')
print(T.groupby('variant')[['baskets', 'basket_total_pct', 'legs']].sum().to_string())
print('\nPass bar (pre-registered with ChatGPT/Gemini): spike legs beat random timing (p < 0.05 on most indices) AND the full system beats V0 drift-only.')
