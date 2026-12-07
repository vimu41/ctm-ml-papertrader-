"""Boom/Crash D1 drift paper bot (separate experiment, started Dec 7 2026 at the owner's request).

Rule (pre-registered, tested in deriv/boomcrash_d1.py as R1): always hold each index in its DRIFT direction
(SELL Boom, BUY Crash), 1/10 of the paper balance as unleveraged notional per index, re-sized once per new daily bar.
Costs: swap 7.5%/yr on notional (per calendar day) + 0.02% of price on every change of notional.
10 indices: Boom/Crash 300N, 500, 600, 900, 1000.

HONEST STATUS: in 1 year of history the drift profit came only from the 300N indices; on 600/900 (out-of-sample)
combined t = -0.37 -> no edge found. This bot exists to check that forward. Checkpoint: after 90 days the combined
t-stat of daily drift returns must be > +2, otherwise the experiment is closed. Paper only."""
import csv, datetime as dt, json, math, os, time
ROOT = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(ROOT, 'data')
SYMS = ['BOOM300N', 'CRASH300N', 'BOOM500', 'CRASH500', 'BOOM600', 'CRASH600', 'BOOM900', 'CRASH900', 'BOOM1000', 'CRASH1000']
SWAP, COST, START = 0.075, 0.0002, 10000.0
WS_URLS = ['wss://ws.derivws.com/websockets/v3?app_id=1089', 'wss://api.derivws.com/trading/v1/options/ws/public']
utc = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%d')

def fetch():
    import websocket
    for url in WS_URLS:
        try:
            ws = websocket.create_connection(url, timeout=30); out = {}
            for s in SYMS:
                ws.send(json.dumps({'ticks_history': s, 'style': 'candles', 'granularity': 86400, 'count': 10, 'end': 'latest'}))
                m = json.loads(ws.recv())
                if not m.get('error'): out[s] = [(int(c['epoch']), float(c['close'])) for c in m.get('candles', [])]
                time.sleep(0.3)
            ws.close()
            if out: return out
        except Exception as e: print('feed error', url, e)
    raise SystemExit('no data feed')

def run(feed, now):
    os.makedirs(DATA, exist_ok=True); p = os.path.join(DATA, 'state.json')
    st = json.load(open(p)) if os.path.exists(p) else {'balance': START, 'notional': {}, 'last_day': {}, 'last_close': {}, 'started': utc(now)}
    rows = []
    days = sorted({t for s in feed for t, _ in feed[s] if t + 86400 <= now})      # closed daily bars, all indices, in time order
    if not st['last_day']: days = days[-1:]                                          # first run: only open the positions
    for t in days:
        bal0 = st['balance']
        for s in SYMS:
            bars = dict(feed.get(s, []))
            if t not in bars or st['last_day'].get(s, 0) >= t: continue
            c = bars[t]; d = -1 if s.startswith('BOOM') else 1; n_old = st['notional'].get(s, 0.0); pc = st['last_close'].get(s)
            pnl = n_old * d * (c / pc - 1) - n_old * SWAP / 365 if pc else 0.0
            n_new = bal0 / len(SYMS); cost = abs(n_new - n_old) * COST
            st['balance'] = round(st['balance'] + pnl - cost, 2); st['notional'][s] = round(n_new, 2)
            st['last_day'][s] = t; st['last_close'][s] = c
            r = d * (c / pc - 1) if pc else 0.0
            rows.append([utc(t), s, c, round(r * 100, 3), round(n_old, 2), round(pnl, 2), round(cost, 2), st['balance']])
            print(f'{utc(t)} {s} close {c} drift-ret {r * 100:+.2f}% pnl {pnl:+.2f} bal {st["balance"]}')
    f = os.path.join(DATA, 'equity.csv'); new = not os.path.exists(f)
    with open(f, 'a', newline='') as fh:
        w = csv.writer(fh)
        if new: w.writerow(['date', 'index', 'close', 'drift_ret_pct', 'notional_held', 'pnl_usd', 'cost_usd', 'balance_after'])
        w.writerows(rows)
    st['last_run'] = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime('%Y-%m-%d %H:%M')
    json.dump(st, open(p, 'w'), indent=1); summary(st, f)

def summary(st, f):
    R = {}
    for r in csv.DictReader(open(f)):
        if float(r['notional_held']) > 0: R.setdefault(r['index'], []).append(float(r['drift_ret_pct']) / 100 - SWAP / 365)
    L = ['# Boom/Crash D1 drift paper bot (separate experiment)', '',
         f'Started {st["started"]} · last run {st.get("last_run")} UTC · paper balance **${st["balance"]:,.2f}** (start $10,000)', '',
         '| Index | Days | Drift return (net of swap) | t-stat |', '|---|---|---|---|']
    ts = []
    for s in SYMS:
        x = R.get(s, [])
        if len(x) > 2:
            m = sum(x) / len(x); sd = math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)) or 1e-9; t = m / sd * math.sqrt(len(x)); ts.append(t)
            L.append(f'| {s} | {len(x)} | {sum(x) * 100:+.1f}% | {t:+.2f} |')
        else: L.append(f'| {s} | {len(x)} | – | – |')
    tc = sum(ts) / math.sqrt(len(ts)) if ts else 0
    days = max((len(v) for v in R.values()), default=0)
    L += ['', f'**Combined t-stat: {tc:+.2f}** after {days} days. Checkpoint at 90 days: keep only if combined t > +2.',
          '', 'History check before start: 1 year of data showed no edge on the 600/900 indices (t = -0.37); 300N profits looked like luck. '
          'Deriv states Boom/Crash are random with zero expected value. Paper only.']
    open(os.path.join(ROOT, 'SUMMARY.md'), 'w').write('\n'.join(L) + '\n')

if __name__ == '__main__':
    run(fetch(), time.time())
