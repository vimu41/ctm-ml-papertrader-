"""Dec 7 team review: test the FX ideas from ChatGPT and Gemini with their PRE-SPECIFIED rules (no tuning).
 A) CTM-CARRY-01 (ChatGPT): weekly; carry = policy-rate diff (BIS, 1-day lag) >= 1.5pp with 126d momentum agreeing;
    top 3 by |carry|; inverse-vol weights scaled to 8% portfolio vol (60d covariance); pair cap 25%, gross cap 100%.
 B) Momentum-only twin of A (same pairs, same sizing, direction = sign of 126d return, top 3 by |126d return / vol|)
    -> ChatGPT's rule: carry must beat momentum-only, risk-adjusted.
 C) Cross-sectional FX momentum (Gemini #2): 8 USD pairs as currencies vs USD, weekly, 63d return skipping last day,
    long top 2 / short bottom 2 currencies, inverse-vol, 10% vol target.
 D) Value + momentum 50/50 (Gemini #4): monthly; momentum = 12m return skipping 1m, value = minus 5y return; z-scores.
Costs: spread on every weight change (retail spreads below) + financing: positions earn/pay the rate differential
MINUS a broker markup on both sides (scenarios 0%, 2%, 4% per year). Results reported for markup 2% as base."""
import os, numpy as np, pandas as pd
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
AREA = {'USD': 'US', 'EUR': 'XM', 'GBP': 'GB', 'JPY': 'JP', 'AUD': 'AU', 'CAD': 'CA', 'CHF': 'CH', 'NZD': 'NZ', 'NOK': 'NO', 'SEK': 'SE'}
SPREAD_PIPS = {'EURUSD': 1.2, 'GBPUSD': 1.5, 'USDJPY': 1.5, 'AUDUSD': 1.5, 'NZDUSD': 2.0, 'USDCAD': 2.0, 'USDCHF': 2.0,
               'AUDJPY': 2.5, 'NZDJPY': 3.0, 'CADJPY': 3.0, 'GBPJPY': 3.5, 'AUDCHF': 3.0, 'NZDCHF': 3.5, 'EURCHF': 2.5,
               'USDNOK': 30, 'USDSEK': 30}
pip = lambda s: 0.01 if s.endswith('JPY') else (0.0001 if not s.endswith(('NOK', 'SEK')) else 0.0001)

def load(s):
    f = f'{D}/{s}_D1.csv.gz'
    if not os.path.exists(f): return None
    d = pd.read_csv(f); d['date'] = pd.to_datetime(d.time, unit='s').dt.normalize()
    d = d.groupby('date').last()[['open', 'close']]
    c = d.close.copy()                                   # Yahoo FX has bad prints: one-day spikes that fully revert
    for _ in range(3):
        r = np.log(c).diff(); bad = (r.abs() > 0.03) & ((r + r.shift(-1)).abs() < 0.5 * r.abs())
        c[bad] = np.nan; c = c.ffill()
    d['close'] = c; return d

R = pd.read_csv(f'{D}/bis_policy_rates.csv.gz'); R['date'] = pd.to_datetime(R.date, errors='coerce')
RATES = R.dropna().pivot_table(index='date', columns='area', values='rate').sort_index().ffill() / 100

def panel(pairs):
    P = {s: load(s) for s in pairs}; P = {s: v for s, v in P.items() if v is not None}
    C = pd.DataFrame({s: v.close for s, v in P.items()}).sort_index()
    C = C[C.index.dayofweek < 5].ffill(limit=3)
    return C

def diff_rate(C):
    rr = RATES.reindex(C.index, method='ffill').shift(1)        # 1 business day lag
    return pd.DataFrame({s: rr[AREA[s[:3]]] - rr[AREA[s[3:]]] for s in C.columns}, index=C.index)

def simulate(C, W, markup, cost_mult=1.0):
    """W = target weights (fraction of equity), decided at close t, executed at close t+1 (next tradable close)."""
    ret = C.pct_change().fillna(0); Wx = W.shift(1).fillna(0)          # held during t -> t+1 after a one-day delay
    held = Wx.shift(1).fillna(0)
    rd = diff_rate(C).fillna(0)
    fin = (held * rd - held.abs() * markup) / 365 * C.index.to_series().diff().dt.days.fillna(1).values[:, None]
    spr = pd.Series({s: SPREAD_PIPS.get(s, 3) * pip(s) for s in C.columns}) / C       # spread as fraction of price
    cost = (Wx - held).abs() * spr / 2 * 2 * cost_mult                                  # half-spread in + out ~ full spread per turnover
    pnl = (held * ret).sum(1) + fin.sum(1) - cost.sum(1)
    return pnl

def stats(pnl, name):
    pnl = pnl[pnl.index >= pnl.ne(0).idxmax()]
    eq = (1 + pnl).cumprod(); yrs = len(pnl) / 260
    cagr = eq.iloc[-1] ** (1 / yrs) - 1; sh = pnl.mean() / pnl.std() * np.sqrt(260) if pnl.std() > 0 else 0
    dd = (eq / eq.cummax() - 1).min()
    half = pnl.index[len(pnl) // 2]
    s1 = pnl[:half]; s2 = pnl[half:]
    shp = lambda x: x.mean() / x.std() * np.sqrt(260) if x.std() > 0 else 0
    return dict(strategy=name, start=str(pnl.index[0].date()), years=round(yrs, 1), CAGR_pct=round(cagr * 100, 2), Sharpe=round(sh, 2),
                maxDD_pct=round(dd * 100, 1), Sharpe_1st_half=round(shp(s1), 2), Sharpe_2nd_half=round(shp(s2), 2))

def vol_scale(C, raw, target, gross_cap=1.0, pair_cap=0.25):
    ret = C.pct_change()
    W = raw.copy() * 0.0
    for t in raw.index[raw.abs().sum(1) > 0]:
        w = raw.loc[t]; w = w / w.abs().sum()
        cov = ret.loc[:t].tail(60).cov() * 260; v = np.sqrt(max(w @ cov.fillna(0) @ w, 1e-12))
        w = w * target / v; w = w.clip(-pair_cap, pair_cap)
        if w.abs().sum() > gross_cap: w = w / w.abs().sum() * gross_cap
        W.loc[t] = w
    return W

def expand(Wd, idx):
    W = Wd.reindex(idx); W.loc[~idx.isin(Wd.index)] = np.nan; return W.ffill().fillna(0)

def weekly_dates(C):
    return C.index[(C.index.dayofweek == 4)]

# ---------------- A and B
PA = ['AUDJPY', 'NZDJPY', 'CADJPY', 'GBPJPY', 'AUDCHF', 'NZDCHF', 'EURCHF', 'EURUSD', 'GBPUSD', 'USDJPY']
C = panel(PA); rd = diff_rate(C); mom = C / C.shift(126) - 1; vol = C.pct_change().rolling(60).std() * np.sqrt(260)
rawA = pd.DataFrame(0.0, index=C.index, columns=C.columns); rawB = rawA.copy()
for t in weekly_dates(C):
    if t < C.index[260]: continue
    cr, m, v = rd.loc[t], mom.loc[t], vol.loc[t]
    d = pd.Series(0, index=C.columns); d[(cr >= 0.015) & (m > 0)] = 1; d[(cr <= -0.015) & (m < 0)] = -1
    el = d[d != 0].index
    pick = cr[el].abs().sort_values(ascending=False, kind='stable').head(3).index if len(el) else []
    for s in pick: rawA.loc[t, s] = d[s] / v[s]
    sc = (m / v).dropna(); pickB = sc.abs().sort_values(ascending=False).head(3).index
    for s in pickB: rawB.loc[t, s] = np.sign(m[s]) / v[s]
def hold_weekly(raw):     # keep weekly targets until the next Friday
    W = raw.copy(); W[(raw.abs().sum(1) == 0) & ~raw.index.isin(weekly_dates(C))] = np.nan; return W.ffill().fillna(0)
wdA = weekly_dates(C)[weekly_dates(C) >= C.index[260]]
WA = expand(vol_scale(C, rawA.loc[wdA], 0.08), C.index)
WB = expand(vol_scale(C, rawB.loc[wdA], 0.08), C.index)
out = []
for mk in (0.0, 0.02, 0.04):
    out.append(stats(simulate(C, WA, mk), f'A carry+trend, markup {mk:.0%}'))
out.append(stats(simulate(C, WA, 0.02, 1.5), 'A carry+trend, markup 2%, costs x1.5'))
out.append(stats(simulate(C, WB, 0.02), 'B momentum-only twin, markup 2%'))
avg_carry = (WA.shift(2) * rd).sum(1)[WA.abs().sum(1) > 0].mean() * 100
# ---------------- C cross-sectional momentum (currencies vs USD)
PC = ['EURUSD', 'GBPUSD', 'AUDUSD', 'NZDUSD', 'USDJPY', 'USDCAD', 'USDCHF', 'USDNOK', 'USDSEK']
CC = panel(PC)
sign = pd.Series({s: (1 if s.startswith('USD') is False else -1) for s in CC.columns})    # +1 = pair up means currency up
lr = (CC / CC.shift(1)).apply(np.log)
m63 = (np.log(CC.shift(1) / CC.shift(64))).mul(sign); vC = CC.pct_change().rolling(60).std() * np.sqrt(260)
rawC = pd.DataFrame(0.0, index=CC.index, columns=CC.columns)
wd = CC.index[CC.index.dayofweek == 4]
for t in wd:
    if t < CC.index[100]: continue
    m = m63.loc[t].dropna()
    if len(m) < 6: continue
    srt = m.sort_values(); 
    for s in srt.index[-2:]: rawC.loc[t, s] = sign[s] / vC.loc[t, s]
    for s in srt.index[:2]: rawC.loc[t, s] = -sign[s] / vC.loc[t, s]
wd = wd[wd >= CC.index[100]]
WC = expand(vol_scale(CC, rawC.loc[wd], 0.10, gross_cap=2.0, pair_cap=0.5), CC.index)
out.append(stats(simulate(CC, WC, 0.02), 'C XS FX momentum 63d weekly, markup 2%'))
# ---------------- D value + momentum monthly
me = CC.groupby(CC.index.to_period('M')).apply(lambda x: x.index[-1]).values
M12 = np.log(CC.shift(21) / CC.shift(252)).mul(sign); V5 = -np.log(CC / CC.shift(1260)).mul(sign)
rawD = pd.DataFrame(0.0, index=CC.index, columns=CC.columns)
for t in me:
    a, b = M12.loc[t].dropna(), V5.loc[t].dropna(); k = a.index.intersection(b.index)
    if len(k) < 6: continue
    z = lambda x: (x - x.mean()) / x.std()
    S = 0.5 * z(a[k]) + 0.5 * z(b[k])
    for s in k: rawD.loc[t, s] = S[s] * sign[s] / vC.loc[t, s]
me = pd.DatetimeIndex(me); me = me[me >= CC.index[1300]]
WD = expand(vol_scale(CC, rawD.loc[me], 0.10, gross_cap=2.0, pair_cap=0.5), CC.index)
out.append(stats(simulate(CC, WD, 0.02), 'D value+momentum 50/50 monthly, markup 2%'))
T = pd.DataFrame(out); print(T.to_string(index=False))
print(f'\nData: {", ".join(f"{s} from {C[s].first_valid_index().date()}" for s in C.columns)}')
print(f'Average carry earned by strategy A while invested (before markup): {avg_carry:.2f}% per year of position')
print('Pass bar (ChatGPT, pre-registered): net Sharpe >= 0.30 at realistic swap, still positive at costs x1.5, beats momentum-only twin, maxDD < 20%.')
