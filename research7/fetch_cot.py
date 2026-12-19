"""Download CFTC legacy futures-only COT history (2000-2026) and keep key markets. Runs on GitHub Actions."""
import io, zipfile, urllib.request, pandas as pd, os, time
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data'); os.makedirs(OUT,exist_ok=True)
frames=[]
for y in range(2000,2027):
    url=f'https://www.cftc.gov/files/dea/history/deacot{y}.zip'
    for k in range(3):
        try:
            b=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read()
            z=zipfile.ZipFile(io.BytesIO(b)); f=z.namelist()[0]
            frames.append(pd.read_csv(z.open(f),low_memory=False)); print(y,'ok',len(frames[-1])); break
        except Exception as e:
            print(y,'retry',e); time.sleep(5)
d=pd.concat(frames)
keep=['Market and Exchange Names','As of Date in Form YYYY-MM-DD','Open Interest (All)',
      'Noncommercial Positions-Long (All)','Noncommercial Positions-Short (All)',
      'Commercial Positions-Long (All)','Commercial Positions-Short (All)',
      'Nonreportable Positions-Long (All)','Nonreportable Positions-Short (All)']
d=d[keep]; d.columns=['market','date','oi','nc_long','nc_short','c_long','c_short','nr_long','nr_short']
pat='GOLD|SILVER|COPPER|CRUDE OIL, LIGHT|NATURAL GAS|PLATINUM|CORN|WHEAT|SOYBEANS|SUGAR|COFFEE|E-MINI S&P 500|NASDAQ|DOW JONES|10-YEAR|EURO FX|JAPANESE YEN|BRITISH POUND|SWISS FRANC|CANADIAN DOLLAR|AUSTRALIAN DOLLAR|NEW ZEALAND|BITCOIN'
d=d[d.market.str.contains(pat,case=False,na=False)]
d.to_csv(f'{OUT}/cot_legacy.csv.gz',index=False); print('rows',len(d)); print(d.market.value_counts().head(60).to_string())
