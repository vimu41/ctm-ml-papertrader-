"""COT test (votes: Grok #1, Gemini #3, Chathuranga idea 2). CFTC legacy futures-only, 2000-2026.
Positioning measured as of Tuesday, published Friday 15:30 ET -> we use it from the FRIDAY CLOSE (next trading day after release
would be even safer; we test both). Weekly returns Friday->Friday, vol-normalised (risk-equal) per market.
Signals (causal, percentile vs trailing 156 weeks):
  A) contrarian extremes: spec net% >= 90th pct -> short, <= 10th -> long
  B) forced-unwind (Gemini twist): spec extreme AND price already turning against them (price < 13w mean for crowded longs)
  C) spec FLOW: 4-week change in spec net% (momentum: follow the specs)"""
import pandas as pd, numpy as np, os
B=os.path.dirname(os.path.abspath(__file__))
cot=pd.read_csv(f'{B}/data/cot_legacy.csv.gz'); cot['date']=pd.to_datetime(cot.date)
MAP=[('GOLD - COMMODITY','GOLD',5,1),('SILVER - COMMODITY','SILVER',5,1),('COPPER','COPPER',5,1),('CRUDE OIL, LIGHT SWEET - NEW YORK','OIL',5,1),
     ('NATURAL GAS - NEW YORK','NATGAS',5,1),('PLATINUM','PLAT',5,1),('CORN - CHICAGO','CORN',5,1),('SOYBEANS - CHICAGO','SOY',5,1),
     ('WHEAT - CHICAGO|WHEAT-SRW','WHEAT',5,1),('SUGAR NO. 11','SUGAR',5,1),('COFFEE C','COFFEE',5,1),('E-MINI S&P 500 STOCK','SP500',5,1),
     ('NASDAQ-100','NASDAQ',5,1),('10-YEAR U.S. TREASURY','UST10',5,1),('EURO FX - CHICAGO','EURUSD',3,1),('JAPANESE YEN','USDJPY',3,-1),
     ('BRITISH POUND','GBPUSD',3,1),('SWISS FRANC','USDCHF',3,-1),('CANADIAN DOLLAR','USDCAD',3,-1),('AUSTRALIAN DOLLAR','AUDUSD',3,1),
     ('NEW ZEALAND DOLLAR','NZDUSD',3,1),('BITCOIN - CHICAGO','BTC',5,1)]
def px(name,src):
    f=f'{B}/../research5/data/{name}_D1.csv.gz' if src==5 else f'{B}/../research3/data/{name}_D1.csv.gz'
    d=pd.read_csv(f); s=pd.Series(d.close.values,index=pd.DatetimeIndex(pd.to_datetime(d.time,unit='s')).normalize()); return s[~s.index.duplicated()]
rows=[]
for pat,name,src,inv in MAP:
    c=cot[cot.market.str.contains(pat,case=False,regex=True)].groupby('date').sum(numeric_only=True).sort_index()
    if len(c)<300: print('skip',name,len(c)); continue
    spec=((c.nc_long-c.nc_short)/c.oi)*inv                       # specs long the FUTURE; inv converts to our price quote
    p=px(name,src)
    wk=p.resample('W-FRI').last().dropna()
    lr=np.log(wk).diff(); vol=lr.rolling(26).std()
    # map Tuesday report to the Friday it is published
    sp=spec.copy(); sp.index=sp.index+pd.Timedelta(days=3); sp=sp.resample('W-FRI').last()
    df=pd.DataFrame({'spec':sp,'r':lr,'vol':vol,'px':wk}).dropna(subset=['px'])
    df['spec']=df.spec.ffill(limit=2)
    df['pct']=df.spec.rolling(156,min_periods=104).apply(lambda a:(a[:-1]<a[-1]).mean(),raw=True)
    df['flow']=df.spec.diff(4)
    df['flow_pct']=df.flow.rolling(156,min_periods=104).apply(lambda a:(a[:-1]<a[-1]).mean(),raw=True)
    df['ma13']=df.px.rolling(13).mean()
    for lag in (1,2):                                             # 1 = trade from the publication Friday close; 2 = one week later (safer)
        fr=df.r.shift(-lag)/df.vol                                # next week's vol-normalised return
        A=np.where(df.pct>=0.9,-1,np.where(df.pct<=0.1,1,0))
        Bf=np.where((df.pct>=0.9)&(df.px<df.ma13),-1,np.where((df.pct<=0.1)&(df.px>df.ma13),1,0))
        C=np.where(df.flow_pct>=0.8,1,np.where(df.flow_pct<=0.2,-1,0))
        for sname,sig in (('A contrarian extremes',A),('B forced-unwind',Bf),('C follow spec flow',C)):
            x=pd.DataFrame({'r':sig*fr,'s':sig},index=df.index); x=x[(x.s!=0)].dropna()
            for t,v in x.r.items(): rows.append((sname,lag,name,t.year,t,v))
R=pd.DataFrame(rows,columns=['sig','lag','mkt','yr','date','r'])
cost=0.02   # ~2% of weekly vol per trade-week, conservative-ish
print("Avg vol-normalised weekly return per active market-week (0.10 = 10% of a weekly sd), cost-adjusted, t by week-cluster")
for (s,lag),g in R.groupby(['sig','lag']):
    out=[]
    for a,b in ((2003,2012),(2013,2019),(2020,2026)):
        x=g[(g.yr>=a)&(g.yr<=b)]; wkm=x.groupby('date').r.mean()-cost
        out.append(f"{a}-{str(b)[2:]}: {wkm.mean():+.3f} t{wkm.mean()/(wkm.std()/np.sqrt(len(wkm))):+.2f}")
    print(f"  {s:24s} lag{lag}: n {len(g):5d} | "+" | ".join(out))
g=R[(R.sig=='A contrarian extremes')&(R.lag==2)]
print("\nContrarian lag2 by market (avg, n):"); print(g.groupby('mkt').r.agg(['mean','count']).round(3).sort_values('mean').T.to_string())
