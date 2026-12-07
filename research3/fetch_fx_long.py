"""Long daily FX history (Yahoo Finance, 2003+) and BIS policy rates (robust parse). Runs on GitHub Actions."""
import csv, io, os, zipfile, urllib.request
import yfinance as yf
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
PAIRS = ['EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'NZDUSD', 'USDCAD', 'USDCHF', 'AUDJPY', 'NZDJPY', 'CADJPY', 'GBPJPY',
         'AUDCHF', 'NZDCHF', 'EURCHF', 'USDNOK', 'USDSEK', 'EURJPY', 'EURGBP']
for s in PAIRS:
    try:
        d = yf.download(s + '=X', start='2003-01-01', interval='1d', auto_adjust=False, progress=False)
        d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]
        d = d.dropna(subset=['Close'])
        with open(f'{OUT}/{s}_D1.csv', 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['time', 'open', 'high', 'low', 'close'])
            for t, r in d.iterrows(): w.writerow([int(t.timestamp()), r.Open, r.High, r.Low, r.Close])
        print(s, len(d), d.index[0].date())
    except Exception as e:
        print(s, 'fail', e)
raw = urllib.request.urlopen(urllib.request.Request('https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip', headers={'User-Agent': 'Mozilla/5.0'}), timeout=120).read()
z = zipfile.ZipFile(io.BytesIO(raw)); rd = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding='utf-8-sig'))
hdr = next(rd); print('BIS header', hdr[:20])
low = [h.lower() for h in hdr]
fi = next(i for i, h in enumerate(low) if h.startswith('freq')); ai = next(i for i, h in enumerate(low) if h.startswith('ref_area'))
ti = next(i for i, h in enumerate(low) if h.startswith('time_period')); vi = next(i for i, h in enumerate(low) if h.startswith('obs_value'))
keep = {'US', 'XM', 'GB', 'JP', 'AU', 'CA', 'CH', 'NZ', 'NO', 'SE'}; n = 0
with open(f'{OUT}/bis_policy_rates.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['date', 'area', 'rate'])
    for r in rd:
        fq = r[fi].split(':')[0].strip(); ar = r[ai].split(':')[0].strip()
        if fq == 'D' and ar in keep and r[vi] not in ('', 'NaN'):
            w.writerow([r[ti], ar, r[vi]]); n += 1
print('BIS rows', n)
