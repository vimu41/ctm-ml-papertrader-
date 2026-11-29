"""Gold + Crypto daily trend paper bot (time-series momentum).

Markets: gold, silver, BTC, ETH (Deriv feed). Once per new daily bar:
  signal  = average of sign(return over 21, 63, 126, 252 days)  -> between -1 (strong down) and +1 (strong up)
  weight  = signal x 10% / annualised 60-day volatility (capped at 10x metals, 3x crypto)
  each market gets 1/4 of the paper balance as its risk budget; positions are rebalanced daily
Costs: spread on every change of position + financing on the notional held (metals 3%/yr, crypto 10%/yr), as in the
backtest (research2/daily_strategies.py: 2016-2026 net Sharpe ~ +0.2 gold/silver, ~ +0.4 BTC/ETH; forex did NOT work).
Paper only; no orders are sent. Writes trend/data/state.json, equity.csv, positions.csv and trend/SUMMARY.md."""
import csv, datetime as dt, json, math, os, time

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, 'data')
MARKETS = {'XAUUSD': 'frxXAUUSD', 'XAGUSD': 'frxXAGUSD', 'BTCUSD': 'cryBTCUSD', 'ETHUSD': 'cryETHUSD'}
SPREAD = {'XAUUSD': 0.35, 'XAGUSD': 0.035, 'BTCUSD': 30.0, 'ETHUSD': 2.5}            # absolute, Deriv typical
FIN = {'XAUUSD': 0.03, 'XAGUSD': 0.03, 'BTCUSD': 0.10, 'ETHUSD': 0.10}               # financing per year on notional
CAP = {'XAUUSD': 10, 'XAGUSD': 10, 'BTCUSD': 3, 'ETHUSD': 3}
VOL_T, START_BALANCE = 0.10, 10000.0
WS_URLS = ['wss://ws.derivws.com/websockets/v3?app_id=1089', 'wss://api.derivws.com/trading/v1/options/ws/public']


def utc(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%d')


def fetch():
    import websocket
    last = None
    for url in WS_URLS:
        try:
            ws = websocket.create_connection(url, timeout=30); out = {}
            for k, s in MARKETS.items():
                ws.send(json.dumps({'ticks_history': s, 'style': 'candles', 'granularity': 86400, 'count': 400, 'end': 'latest'}))
                m = json.loads(ws.recv())
                if m.get('error'): print(k, m['error'].get('message')); continue
                out[k] = [(int(c['epoch']), float(c['close'])) for c in m.get('candles', [])]
                time.sleep(0.5)
            ws.close()
            if out: return out
        except Exception as e:
            last = e; print('feed error', url, e)
    raise SystemExit(f'no data feed: {last}')


def target_weight(closes):
    """closes: list of daily closes up to and including the day the decision is made."""
    n = len(closes)
    if n < 253: return 0.0, 0.0, 0.0
    c = closes[-1]
    sig = sum((1 if c > closes[-1 - k] else -1 if c < closes[-1 - k] else 0) for k in (21, 63, 126, 252)) / 4
    r = [closes[i] / closes[i - 1] - 1 for i in range(n - 60, n)]
    mu = sum(r) / 60; vol = math.sqrt(sum((x - mu) ** 2 for x in r) / 59) * math.sqrt(252)
    return sig, vol, sig * (min(VOL_T / vol, 99) if vol > 0 else 0)


def run(feed, now):
    os.makedirs(DATA, exist_ok=True)
    p = os.path.join(DATA, 'state.json')
    st = json.load(open(p)) if os.path.exists(p) else {'balance': START_BALANCE, 'w': {}, 'last_day': {}, 'started': utc(now)}
    rows_eq, rows_pos = [], []
    for sym, bars in feed.items():
        closed = [b for b in bars if b[0] + 86400 <= now]                 # finished daily bars only
        if len(closed) < 254: print(sym, 'not enough daily bars', len(closed)); continue
        ts = [b[0] for b in closed]; cl = [b[1] for b in closed]
        last = st['last_day'].get(sym)
        start = ts.index(last) + 1 if last in ts else len(ts) - 1             # first run: just set the position
        for i in range(start, len(ts)):
            w_old = st['w'].get(sym, 0.0); budget = st['balance'] / len(MARKETS)
            ret = cl[i] / cl[i - 1] - 1
            pnl = budget * w_old * ret - budget * abs(w_old) * FIN[sym] / 252 if last in ts or i > start else 0.0
            sig, vol, w_new = target_weight(cl[:i + 1]); w_new = max(-CAP[sym], min(CAP[sym], w_new))
            cost = budget * abs(w_new - w_old) * SPREAD[sym] / cl[i] / 2
            st['balance'] = round(st['balance'] + pnl - cost, 2); st['w'][sym] = round(w_new, 4); st['last_day'][sym] = ts[i]
            rows_eq.append([utc(ts[i]), sym, cl[i], round(ret * 100, 3), round(w_old, 4), round(pnl, 2), round(cost, 2), st['balance']])
            rows_pos.append([utc(ts[i]), sym, cl[i], round(sig, 2), round(vol * 100, 1), round(w_new, 4), round(budget * w_new, 2)])
            print(f'{utc(ts[i])} {sym} close {cl[i]} signal {sig:+.2f} vol {vol * 100:.0f}% weight {w_new:+.3f} pnl {pnl:+.2f} cost {cost:.2f}')
    for name, cols, rows in (('equity.csv', ['date', 'market', 'close', 'day_ret_pct', 'weight_held', 'pnl_usd', 'cost_usd', 'balance_after'], rows_eq),
                             ('positions.csv', ['date', 'market', 'close', 'signal', 'vol_pct', 'weight', 'notional_usd'], rows_pos)):
        f = os.path.join(DATA, name); new = not os.path.exists(f)
        with open(f, 'a', newline='') as fh:
            w = csv.writer(fh)
            if new: w.writerow(cols)
            w.writerows(rows)
    st['last_run'] = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime('%Y-%m-%d %H:%M')
    json.dump(st, open(p, 'w'), indent=1)
    L = ['# Gold + Crypto daily trend paper bot (time-series momentum)', '',
         f'Started {st["started"]} · last run {st["last_run"]} UTC · paper balance **${st["balance"]:,.2f}** (start $10,000)', '',
         '| Market | Weight (x budget) | Direction |', '|---|---|---|']
    for k, v in st['w'].items(): L.append(f'| {k} | {v:+.3f} | {"LONG" if v > 0 else "SHORT" if v < 0 else "flat"} |')
    L += ['', 'Backtest 2016-2026 (net of spread + financing): Sharpe ~ +0.2 (gold/silver), ~ +0.4 (BTC/ETH), max drawdown about -20 to -30%. '
          'Trend following loses in choppy markets and wins in long trends; judge it over months, not days.']
    open(os.path.join(ROOT, 'SUMMARY.md'), 'w').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    run(fetch(), time.time())
