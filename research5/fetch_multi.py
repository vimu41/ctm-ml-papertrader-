"""Long daily OHLCV history for non-FX markets (Yahoo Finance). Runs on GitHub Actions."""
import csv, os
import yfinance as yf
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data'); os.makedirs(OUT, exist_ok=True)
SYMS = {'GOLD':'GC=F','SILVER':'SI=F','COPPER':'HG=F','OIL':'CL=F','NATGAS':'NG=F','PLAT':'PL=F',
        'SP500':'^GSPC','NASDAQ':'^NDX','DOW':'^DJI','DAX':'^GDAXI','NIKKEI':'^N225','FTSE':'^FTSE','HSI':'^HSI',
        'BTC':'BTC-USD','ETH':'ETH-USD','UST10':'ZN=F','CORN':'ZC=F','WHEAT':'ZW=F','SOY':'ZS=F','SUGAR':'SB=F',
        'COFFEE':'KC=F','GLD':'GLD','TLT':'TLT','EEM':'EEM','XLE':'XLE'}
for name, s in SYMS.items():
    try:
        d = yf.download(s, start='2000-01-01', interval='1d', auto_adjust=False, progress=False)
        d.columns = [c[0] if isinstance(c, tuple) else c for c in d.columns]
        d = d.dropna(subset=['Close']); d = d[(d.High >= d.Low) & (d.Close > 0)]
        with open(f'{OUT}/{name}_D1.csv', 'w', newline='') as f:
            w = csv.writer(f); w.writerow(['time', 'open', 'high', 'low', 'close', 'volume'])
            for t, r in d.iterrows(): w.writerow([int(t.timestamp()), r.Open, r.High, r.Low, r.Close, r.get('Volume', 0)])
        print(name, s, len(d), d.index[0].date())
    except Exception as e:
        print(name, 'fail', e)
