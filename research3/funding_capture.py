"""Dec 7 team review: CTM-FUND-01 (ChatGPT) / Gemini rank 1 — delta-neutral funding capture, PRE-SPECIFIED rules, no tuning.
Daily at 00:05 UTC: 7-day sum of settled funding * 365/7 >= 15% -> long spot + short perp, 25% of equity per leg per asset;
exit when < 5%, after 30 days, or if combined loss > 2% of position notional; after a timed exit stay flat >= 1 day.
Costs: spot taker 0.10% + perp taker 0.05% + 0.05% slippage per leg per side (=> 0.40% of one leg's notional round trip).
P&L = spot leg + perp leg (basis moves included, daily closes) + actual funding payments."""
import os, numpy as np, pandas as pd
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
def kl(f):
    d = pd.read_csv(f, header=None).iloc[:, :5]; d.columns = ['t', 'o', 'h', 'l', 'c']
    d['t'] = np.where(d.t > 1e14, d.t // 1000, d.t); d['date'] = pd.to_datetime(d.t, unit='ms').dt.normalize()
    return d.set_index('date').c
def fund(f):
    d = pd.read_csv(f, header=None); d = d[[0, d.columns[-1]]]; d.columns = ['t', 'r']
    d['t'] = pd.to_datetime(d.t, unit='ms'); return d
def run(sym, cost_mult=1.0, leg=0.25):
    S, P, F = kl(f'{D}/{sym}_spot1d.csv.gz'), kl(f'{D}/{sym}_perp1d.csv.gz'), fund(f'{D}/{sym}_funding.csv.gz')
    days = S.index.intersection(P.index); S, P = S[days], P[days]
    fday = F.groupby(F.t.dt.normalize()).r.sum().reindex(days).fillna(0)      # funding paid during each UTC day
    eq = 1.0; pos = None; flat_until = None; daily = []; trades = []
    for i, d in enumerate(days):
        if i < 8: daily.append(0.0); continue
        ann = fday.iloc[i - 7:i].sum() * 365 / 7                                 # only settled funding (previous 7 days)
        pnl = 0.0
        if pos:                                                                  # mark yesterday -> today
            q = pos['q']; pnl += q * (S.iloc[i] - S.iloc[i - 1]) - q * (P.iloc[i] - P.iloc[i - 1]) + q * P.iloc[i - 1] * fday.iloc[i]
            pos['pnl'] += pnl; pos['days'] += 1
            loss = -pos['pnl'] / (q * pos['px'])
            if ann < 0.05 or pos['days'] >= 30 or loss > 0.02:
                c = 2 * q * S.iloc[i] * 0.002 * cost_mult; pnl -= c; pos['pnl'] -= c
                trades.append(pos['pnl'] / (q * pos['px']))
                if pos['days'] >= 30: flat_until = i + 1
                pos = None
        elif ann >= 0.15 and (flat_until is None or i > flat_until):
            q = eq * leg / S.iloc[i]; c = 2 * q * S.iloc[i] * 0.002 * cost_mult
            pos = {'q': q, 'px': S.iloc[i], 'pnl': -c, 'days': 0}; pnl -= c
        r = pnl / eq; eq += pnl; daily.append(r)
    r = pd.Series(daily, index=days); return r, trades
rows = []
for cm in (1.0, 2.0):
    parts = []
    for sym in ('BTCUSDT', 'ETHUSDT'):
        r, tr = run(sym, cm); parts.append(r)
        if cm == 1.0: print(f'{sym}: {len(tr)} cycles, avg net per cycle {np.mean(tr) * 100:+.2f}% of notional, wins {np.mean(np.array(tr) > 0) * 100:.0f}%, days invested {(r != 0).mean() * 100:.0f}%')
    tot = pd.concat(parts, axis=1).fillna(0).sum(1)
    eq = (1 + tot).cumprod(); yrs = len(tot) / 365
    shp = lambda x: x.mean() / x.std() * np.sqrt(365) if x.std() > 0 else 0
    by = tot.groupby(tot.index.year).apply(lambda x: round(((1 + x).prod() - 1) * 100, 2))
    rows.append(dict(costs=f'x{cm:g}', start=str(tot.index[0].date()), CAGR_pct_on_account=round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 2),
                     Sharpe=round(shp(tot), 2), maxDD_pct=round((eq / eq.cummax() - 1).min() * 100, 2),
                     Sharpe_1st_half=round(shp(tot[:len(tot) // 2]), 2), Sharpe_2nd_half=round(shp(tot[len(tot) // 2:]), 2)))
    if cm == 1.0: print('Return by year % (account):', by.to_dict())
print(pd.DataFrame(rows).to_string(index=False))
print('Pass bar (ChatGPT, pre-registered): >= 3%/yr on account, Sharpe >= 0.5, survives 2x costs, no liquidation (not modelled: 1x short is far from liquidation with 25% legs).')
