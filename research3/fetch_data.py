"""Dec 7 research data (runs on GitHub Actions; the dev sandbox cannot reach these sites).
 1) BIS central-bank policy rates (daily, bulk CSV)  -> FX carry research (ChatGPT CTM-CARRY-01 / Gemini rank 3)
 2) Deriv daily FX candles, as far back as Deriv serves -> carry + cross-sectional FX momentum/value
 3) Deriv H1 FX candles, paged back as far as possible -> causal re-test of v3-50 Meta
 4) Binance public archive: BTC/ETH perpetual funding rates + daily spot and perp klines -> funding capture (CTM-FUND-01)"""
import csv, io, json, os, time, zipfile, urllib.request, websocket
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'); os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0'}
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()

# 1) BIS policy rates
try:
    z = zipfile.ZipFile(io.BytesIO(get('https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip')))
    name = z.namelist()[0]; keep = {'US', 'XM', 'GB', 'JP', 'AU', 'CA', 'CH', 'NZ', 'NO', 'SE'}
    rd = csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8'))
    with open(f'{OUT}/bis_policy_rates.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['date', 'area', 'rate']); n = 0
        for r in rd:
            if r.get('FREQ') == 'D' and r.get('REF_AREA') in keep and r.get('OBS_VALUE') not in ('', 'NaN', None):
                w.writerow([r['TIME_PERIOD'], r['REF_AREA'], r['OBS_VALUE']]); n += 1
    print('BIS rows', n)
except Exception as e:
    print('BIS fail', e)

# 2+3) Deriv FX history
PAIRS = ['EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'EURJPY', 'GBPJPY', 'AUDJPY', 'NZDJPY',
         'CADJPY', 'CHFJPY', 'EURGBP', 'EURCHF', 'EURAUD', 'GBPAUD', 'AUDCHF', 'NZDCHF', 'EURCAD', 'USDNOK', 'USDSEK',
         'XAUUSD', 'XAGUSD']
ws = None
for url in ('wss://ws.derivws.com/websockets/v3?app_id=1089', 'wss://api.derivws.com/trading/v1/options/ws/public'):
    try: ws = websocket.create_connection(url, timeout=60); break
    except Exception as e: print('fail', url, e)
def candles(sym, gran, max_pages):
    rows = {}; end = 'latest'
    for _ in range(max_pages):
        ws.send(json.dumps({'ticks_history': sym, 'style': 'candles', 'granularity': gran, 'count': 5000, 'end': end}))
        m = json.loads(ws.recv())
        if m.get('error') or not m.get('candles'): break
        cs = m['candles']; new = 0
        for c in cs:
            if c['epoch'] not in rows: rows[c['epoch']] = c; new += 1
        if new == 0 or len(cs) < 100: break
        end = str(cs[0]['epoch'] - 1); time.sleep(0.5)
    return [rows[k] for k in sorted(rows)]
for s in PAIRS:
    for gran, tag, pages in ((86400, 'D1', 3), (3600, 'H1', 20)):
        try:
            cs = candles('frx' + s, gran, pages)
        except Exception as e:
            print(s, tag, 'fail', e); continue
        if not cs: print(s, tag, 'none'); continue
        with open(f'{OUT}/{s}_{tag}.csv', 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['time', 'open', 'high', 'low', 'close'])
            for c in cs: w.writerow([c['epoch'], c['open'], c['high'], c['low'], c['close']])
        print(s, tag, len(cs), time.strftime('%Y-%m-%d', time.gmtime(cs[0]['epoch'])))

# 4) Binance public archive
B = 'https://data.binance.vision/data'
for sym in ('BTCUSDT', 'ETHUSDT'):
    for kind, path, fn in (('funding', f'futures/um/monthly/fundingRate/{sym}', f'{sym}-fundingRate'),
                           ('perp1d', f'futures/um/monthly/klines/{sym}/1d', f'{sym}-1d'),
                           ('spot1d', f'spot/monthly/klines/{sym}/1d', f'{sym}-1d')):
        lines = []
        for y in range(2019, 2027):
            for mth in range(1, 13):
                try:
                    z = zipfile.ZipFile(io.BytesIO(get(f'{B}/{path}/{fn}-{y}-{mth:02d}.zip')))
                    txt = z.read(z.namelist()[0]).decode().strip().splitlines()
                    lines += [l for l in txt if l and l[0].isdigit()]
                except Exception:
                    pass
        with open(f'{OUT}/{sym}_{kind}.csv', 'w') as f: f.write('\n'.join(lines) + '\n')
        print(sym, kind, len(lines))
