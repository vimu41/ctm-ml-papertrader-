"""Download the last ~45 days of H1 candles for the 15 forex/metal symbols the bots trade (runs on GitHub Actions)."""
import csv, json, os, sys, time, websocket
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bot import SYMBOLS
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'recent')
for url in ('wss://ws.derivws.com/websockets/v3?app_id=1089', 'wss://api.derivws.com/trading/v1/options/ws/public'):
    try: ws = websocket.create_connection(url, timeout=30); break
    except Exception as e: print('fail', url, e)
for s in SYMBOLS:
    ws.send(json.dumps({'ticks_history': 'frx' + s, 'style': 'candles', 'granularity': 3600, 'count': 1100, 'end': 'latest'}))
    m = json.loads(ws.recv())
    if m.get('error'): print(s, m['error']); continue
    with open(f'{OUT}/{s}_H1.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['time', 'open', 'high', 'low', 'close'])
        for c in m['candles']: w.writerow([c['epoch'], c['open'], c['high'], c['low'], c['close']])
    print(s, len(m['candles'])); time.sleep(1)
