"""Gold + Crypto daily trend paper bot — v2 (separate copy, started Dec 7 2026; the original trend/ bot keeps running).
v2 fixes from the ChatGPT review: (1) one portfolio ledger processed day by day across all markets (not market by
market), (2) whole-portfolio volatility control with the 60-day covariance (gold+silver and BTC+ETH are correlated,
so the portfolio is scaled to 10% total vol instead of 10% per market), (3) correct annualisation: metals 252 days,
crypto 365 days, (4) financing charged per calendar day elapsed (/365), not /252 per bar.
Same signal as v1 otherwise.

Markets: gold, silver, BTC, ETH (Deriv feed). Once per new daily bar:
  signal  = average of sign(return over 21, 63, 126, 252 days)  -> between -1 (strong down) and +1 (strong up)
  weight  = signal x 10% / annualised 60-day volatility (capped at 10x metals, 3x crypto)
  each market gets 1/4 of the paper balance as its risk budget; positions are rebalanced daily
Costs: spread on every change of position + financing on the notional held (metals 3%/yr, crypto 10%/yr), as in the
backtest (research2/daily_strategies.py: 2016-2026 net Sharpe ~ +0.2 gold/silver, ~ +0.4 BTC/ETH; forex did NOT work).
Paper only; no orders are sent. Writes trend/data/state.json, equity.csv, positions.csv and trend/SUMMARY.md."""
import csv, datetime as dt, json, math, os, time

ROOT = os.path.dirname(os.path.abspath(__file__))
ANN = {'XAUUSD': 252, 'XAGUSD': 252, 'BTCUSD': 365, 'ETHUSD': 365}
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


def signal_vol(closes, ann):
    n = len(closes)
    if n < 253: return 0.0, 0.0
    c = closes[-1]
    sig = sum((1 if c > closes[-1 - k] else -1 if c < closes[-1 - k] else 0) for k in (21, 63, 126, 252)) / 4
    r = [closes[i] / closes[i - 1] - 1 for i in range(n - 60, n)]
    mu = sum(r) / 60; vol = math.sqrt(sum((x - mu) ** 2 for x in r) / 59) * math.sqrt(ann)
    return sig, vol


def port_vol(w, hist):
    """w: market -> weight (notional / balance); hist: market -> list of last 61 closes. Annualised portfolio vol."""
    ks = [k for k in w if w[k] and len(hist.get(k, [])) >= 61]
    if not ks: return 0.0
    R = {k: [hist[k][i] / hist[k][i - 1] - 1 for i in range(1, 61)] for k in ks}
    m = {k: sum(v) / 60 for k, v in R.items()}
    var = 0.0
    for a in ks:
        for b in ks:
            cov = sum((R[a][i] - m[a]) * (R[b][i] - m[b]) for i in range(60)) / 59 * 300   # ~ blend of 252/365
            var += w[a] * w[b] * cov
    return math.sqrt(max(var, 0))


def run(feed, now):
    os.makedirs(DATA, exist_ok=True)
    p = os.path.join(DATA, 'state.json')
    st = json.load(open(p)) if os.path.exists(p) else {'balance': START_BALANCE, 'w': {}, 'last_close': {}, 'last_day': 0, 'started': utc(now)}
    rows_eq, rows_pos = [], []
    closed = {k: [b for b in v if b[0] + 86400 <= now] for k, v in feed.items()}
    days = sorted({b[0] for v in closed.values() for b in v})
    days = [d for d in days if d > st['last_day']] or []
    if st['last_day'] == 0: days = days[-1:]                                   # first run: just set the positions
    for d in days:
        bal = st['balance']; pnl_tot = 0.0
        # 1) mark positions held since the previous close, financing per calendar day
        for k, bars in closed.items():
            px = dict(bars)
            if d not in px or k not in st['last_close']: continue
            prev_t, prev_c = st['last_close'][k]; w = st['w'].get(k, 0.0)
            ret = px[d] / prev_c - 1; dd = max(1, round((d - prev_t) / 86400))
            pnl = bal * w * ret - bal * abs(w) * FIN[k] / 365 * dd
            pnl_tot += pnl
            rows_eq.append([utc(d), k, px[d], round(ret * 100, 3), round(w, 4), round(pnl, 2)])
        st['balance'] = round(bal + pnl_tot, 2)
        # 2) new targets, scaled so the whole portfolio runs at 10% vol
        raw, hist = {}, {}
        for k, bars in closed.items():
            cl = [c for t, c in bars if t <= d]
            if not cl or [t for t, c in bars if t <= d][-1] != d and k in st['w']: 
                raw[k] = st['w'].get(k, 0.0); hist[k] = cl[-61:]; continue      # market closed that day (metals at weekends): keep
            sig, vol = signal_vol(cl, ANN[k]); hist[k] = cl[-61:]
            raw[k] = max(-CAP[k], min(CAP[k], sig * (VOL_T / vol if vol > 0 else 0) / len(MARKETS)))
        pv = port_vol(raw, hist); scale = min(1.0, VOL_T / pv) if pv > 0 else 1.0
        cost_tot = 0.0
        for k in raw:
            w_new = raw[k] * scale; w_old = st['w'].get(k, 0.0); px = dict(closed[k]).get(d)
            if px is None: continue
            cost = st['balance'] * abs(w_new - w_old) * SPREAD[k] / px / 2; cost_tot += cost
            st['w'][k] = round(w_new, 4); st['last_close'][k] = [d, px]
            rows_pos.append([utc(d), k, px, round(raw[k], 4), round(scale, 3), round(w_new, 4), round(st['balance'] * w_new, 2)])
        st['balance'] = round(st['balance'] - cost_tot, 2); st['last_day'] = d
        print(f'{utc(d)} pnl {pnl_tot:+.2f} cost {cost_tot:.2f} port-vol {pv * 100:.1f}% scale {scale:.2f} bal {st["balance"]}')
    for name, cols, rows in (('equity.csv', ['date', 'market', 'close', 'day_ret_pct', 'weight_held', 'pnl_usd'], rows_eq),
                             ('positions.csv', ['date', 'market', 'close', 'raw_weight', 'portfolio_scale', 'weight', 'notional_usd'], rows_pos)):
        f = os.path.join(DATA, name); new = not os.path.exists(f)
        with open(f, 'a', newline='') as fh:
            w = csv.writer(fh)
            if new: w.writerow(cols)
            w.writerows(rows)
    st['last_run'] = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime('%Y-%m-%d %H:%M')
    json.dump(st, open(p, 'w'), indent=1)
    L = ['# Gold + Crypto daily trend paper bot — v2 (portfolio-level risk, fixed accounting)', '',
         f'Started {st["started"]} · last run {st["last_run"]} UTC · paper balance **${st["balance"]:,.2f}** (start $10,000)', '',
         '| Market | Weight (x balance) | Direction |', '|---|---|---|']
    for k, v in st['w'].items(): L.append(f'| {k} | {v:+.3f} | {"LONG" if v > 0 else "SHORT" if v < 0 else "flat"} |')
    L += ['', 'Backtest 2016-2026 (net of spread + financing): Sharpe ~ +0.2 (gold/silver), ~ +0.4 (BTC/ETH), max drawdown about -20 to -30%. '
          'Trend following loses in choppy markets and wins in long trends; judge it over months, not days.']
    open(os.path.join(ROOT, 'SUMMARY.md'), 'w').write('\n'.join(L) + '\n')


if __name__ == '__main__':
    run(fetch(), time.time())
