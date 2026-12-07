"""Collect both paper bots' journals into site/data.json for the Netlify dashboard."""
import csv, json, os, time, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rows(p):
    return list(csv.DictReader(open(p, newline=''))) if os.path.exists(p) else []


def bot(name, folder, backtest_r, threshold, two_sided, prob=False):
    st = json.load(open(os.path.join(folder, 'state.json'))) if os.path.exists(os.path.join(folder, 'state.json')) else {}
    trades = rows(os.path.join(folder, 'trades.csv')); sig = rows(os.path.join(folder, 'signals.csv'))
    latest = {}
    for r in sig: latest[r['symbol']] = r                      # last evaluated bar per symbol
    lat = []
    for s, r in sorted(latest.items()):
        pl = float(r['pred_long']); ps = float(r['pred_short']) if two_sided and r.get('pred_short') not in (None, '') else None
        lat.append({'sym': s, 'bar': r['bar_utc'], 'long': pl, 'short': ps, 'action': r['action']})
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime('%Y-%m-%d %H:%M')
    week = [r for r in sig if r['bar_utc'] >= since]
    top = []
    for r in week:
        v = max(float(r['pred_long']), float(r['pred_short']) if two_sided and r.get('pred_short') else -9)
        top.append((v, r['symbol'], r['bar_utc'], r['action']))
    top = sorted(top, reverse=True)[:8]
    eq = []; c = 0.0
    for t in trades:
        c += float(t['R_net']); eq.append({'t': t['exit_time_utc'], 'r': round(c, 3), 'bal': float(t['balance_after'])})
    return {'name': name, 'balance': st.get('balance', 10000), 'started': st.get('started'), 'last_run': st.get('last_run'),
            'open': [dict(sym=k, **v) for k, v in st.get('open', {}).items()], 'trades': trades[-50:][::-1], 'n_trades': len(trades),
            'equity': eq, 'latest': lat, 'top_week': [{'pred': round(a, 3), 'sym': b, 'bar': c_, 'action': d} for a, b, c_, d in top],
            'bars_week': len(week), 'backtest_r': backtest_r, 'threshold': st.get('thr', threshold), 'prob': prob,
            'week_count': st.get('week_count', {})}


whales = rows(os.path.join(ROOT, 'crypto', 'data', 'whales.csv'))
lw = {}
for w in whales: lw[w['symbol']] = w
def trend():
    f = os.path.join(ROOT, 'trend', 'data'); st = json.load(open(os.path.join(f, 'state.json'))) if os.path.exists(os.path.join(f, 'state.json')) else {}
    eq = rows(os.path.join(f, 'equity.csv')); pos = rows(os.path.join(f, 'positions.csv'))
    last = {}
    for r in pos: last[r['market']] = r
    daily = {}
    for r in eq: daily[r['date']] = float(r['balance_after'])
    return {'name': 'Gold + Crypto daily trend (XAU, XAG, BTC, ETH)', 'balance': st.get('balance', 10000), 'started': st.get('started'),
            'last_run': st.get('last_run'), 'positions': list(last.values()), 'equity': [{'t': k, 'bal': v} for k, v in sorted(daily.items())]}


def trend_v2():
    f = os.path.join(ROOT, 'trend_v2', 'data'); st = json.load(open(os.path.join(f, 'state.json'))) if os.path.exists(os.path.join(f, 'state.json')) else {}
    pos = rows(os.path.join(f, 'positions.csv')); last = {}
    for r in pos: last[r['market']] = r
    daily = {}
    for r in pos: daily[r['date']] = None
    eq = rows(os.path.join(f, 'equity.csv')); bal = 10000.0; curve = {}
    for r in eq: bal += float(r['pnl_usd']); curve[r['date']] = round(bal, 2)
    return {'balance': st.get('balance', 10000), 'started': st.get('started'), 'last_run': st.get('last_run'),
            'positions': list(last.values()), 'equity': [{'t': k, 'bal': v} for k, v in sorted(curve.items())]}


def bc_d1():
    import math
    f = os.path.join(ROOT, 'bc_d1', 'data'); st = json.load(open(os.path.join(f, 'state.json'))) if os.path.exists(os.path.join(f, 'state.json')) else {}
    eq = rows(os.path.join(f, 'equity.csv')); R, last, daily = {}, {}, {}
    for r in eq:
        last[r['index']] = r; daily[r['date']] = float(r['balance_after'])
        if float(r['notional_held']) > 0: R.setdefault(r['index'], []).append(float(r['drift_ret_pct']) / 100 - 0.075 / 365)
    idx, ts = [], []
    for s in ['BOOM300N', 'CRASH300N', 'BOOM500', 'CRASH500', 'BOOM600', 'CRASH600', 'BOOM900', 'CRASH900', 'BOOM1000', 'CRASH1000']:
        x = R.get(s, []); t = None
        if len(x) > 2:
            m = sum(x) / len(x); sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)) or 1e-9; t = m / sd * math.sqrt(len(x)); ts.append(t)
        idx.append({'index': s, 'side': 'SELL' if s.startswith('BOOM') else 'BUY', 'days': len(x), 'ret_pct': round(sum(x) * 100, 2),
                    't': None if t is None else round(t, 2), 'close': (last.get(s) or {}).get('close'), 'notional': st.get('notional', {}).get(s)})
    return {'balance': st.get('balance', 10000), 'started': st.get('started'), 'last_run': st.get('last_run'), 'indices': idx,
            'combined_t': round(sum(ts) / math.sqrt(len(ts)), 2) if ts else None, 'days': max((len(v) for v in R.values()), default=0),
            'equity': [{'t': k, 'bal': v} for k, v in sorted(daily.items())]}


out = {'built_utc': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M'),
       'forex': bot('Forex ML v3 (H1, 15 pairs, $2 risk : $3 target)', os.path.join(ROOT, 'data'), 0.03, 0.48, True, prob=True),
       'forex_v2': bot('Forex ML v2 (H1, 15 pairs, 2:1, original model)', os.path.join(ROOT, 'fx_v2', 'data'), 0.12, 0.10, True),
       'forex_v3_50': bot('Forex ML v3-50 (v3 rule, targets of 50+ pips only)', os.path.join(ROOT, 'fx_v3_50', 'data'), 0.19, 0.46, True, prob=True),
       'forex_v3_50_meta': bot('Forex ML v3-50 Meta (v3-50 + meta filter, weaker half skipped)', os.path.join(ROOT, 'fx_v3_50_meta', 'data'), 0.37, 0.46, True, prob=True),
       'trend': trend(), 'trend_v2': trend_v2(), 'bc_d1': bc_d1(),
       'deriv': bot('Deriv CV 01 (ICT OTE, 10 volatility indices)', os.path.join(ROOT, 'deriv', 'data'), 0.14, 0.62, True, prob=True),
       'crypto': bot('Crypto ML (1h, 10 coins, long only)', os.path.join(ROOT, 'crypto', 'data'), 0.07, 0.20, False),
       'whales': list(lw.values()), 'whale_history': whales[-240:]}
os.makedirs(os.path.join(ROOT, 'site'), exist_ok=True)
json.dump(out, open(os.path.join(ROOT, 'site', 'data.json'), 'w'), separators=(',', ':'))
print('site/data.json written')
