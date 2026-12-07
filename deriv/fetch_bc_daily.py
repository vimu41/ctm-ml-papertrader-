"""Boom/Crash daily candles as far back as Deriv serves (to test the D1 drift lead on more than 1 year)."""
import csv, json, os, time, websocket
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'history')
ws = None
for _ in range(3):
    for url in ('wss://ws.derivws.com/websockets/v3?app_id=1089', 'wss://api.derivws.com/trading/v1/options/ws/public'):
        try: ws = websocket.create_connection(url, timeout=60); break
        except Exception as e: print('fail', url, e)
    if ws: break
    time.sleep(20)
for s in ['BOOM1000', 'BOOM500', 'BOOM300N', 'CRASH1000', 'CRASH500', 'CRASH300N', 'BOOM600', 'CRASH600', 'BOOM900', 'CRASH900']:
    rows = {}; end = 'latest'
    for _ in range(5):
        ws.send(json.dumps({'ticks_history': s, 'style': 'candles', 'granularity': 86400, 'count': 5000, 'end': end}))
        m = json.loads(ws.recv())
        if m.get('error') or not m.get('candles'): print(s, m.get('error')); break
        new = 0
        for c in m['candles']:
            if c['epoch'] not in rows: rows[c['epoch']] = c; new += 1
        if new == 0 or len(m['candles']) < 50: break
        end = str(m['candles'][0]['epoch'] - 1); time.sleep(0.5)
    if not rows: continue
    with open(f'{OUT}/{s}_D1.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['time', 'open', 'high', 'low', 'close'])
        for k in sorted(rows): c = rows[k]; w.writerow([c['epoch'], c['open'], c['high'], c['low'], c['close']])
    print(s, len(rows), time.strftime('%Y-%m-%d', time.gmtime(min(rows))))
