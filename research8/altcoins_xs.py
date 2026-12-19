"""My idea: small altcoins cross-sectional (Binance USDT spot, 2018-2026), weekly rebalance (Monday 00:00 UTC close).
Universe each week: coins with >= 120 days history and 30d avg quote volume rank 11..100 (skip the 10 biggest -> 'small alts' big funds avoid),
and 30d avg volume >= $1m. Signals: (1) 1-week reversal, (2) 4-week momentum, (3) 12-week momentum.
Long top quintile vs short bottom quintile (equal weight), and LONG-ONLY top quintile minus BTC. Cost 0.30% per side per rebalance turnover.
CAVEAT: only coins still listed today are in the data (delisted coins missing) -> survivorship bias flatters long legs and losers' shorts."""
import pandas as pd, numpy as np, os
B=os.path.dirname(os.path.abspath(__file__))
d=pd.read_csv(f'{B}/data/binance_usdt_daily.csv.gz'); d['date']=pd.to_datetime(d.t,unit='ms')
px=d.pivot_table(index='date',columns='sym',values='c'); qv=d.pivot_table(index='date',columns='sym',values='qv')
wk=px.resample('W-MON').last(); vw=qv.rolling(30,min_periods=20).mean().resample('W-MON').last()
age=px.notna().cumsum().resample('W-MON').last()
r1=np.log(wk).diff()
fwd=r1.shift(-1)
res={}
for name,sig in (('1w reversal',-r1),('4w momentum',np.log(wk).diff(4)),('12w momentum',np.log(wk).diff(12))):
    ls=[];lo=[];prev_l=set();prev_s=set();turn=[]
    for t in wk.index[20:-1]:
        v=vw.loc[t].dropna(); v=v[(age.loc[t].reindex(v.index)>=120)&(v>=1e6)]
        rank=v.rank(ascending=False); uni=rank[(rank>10)&(rank<=100)].index
        s=sig.loc[t].reindex(uni).dropna(); f=fwd.loc[t].reindex(s.index)
        s=s[f.notna()]; f=f[s.index]
        if len(s)<25: continue
        q=pd.qcut(s.rank(method='first'),5,labels=False)
        L=set(s.index[q==4]); S=set(s.index[q==0])
        tl=1-len(L&prev_l)/max(len(L),1); ts=1-len(S&prev_s)/max(len(S),1); prev_l,prev_s=L,S
        cl=2*0.003*tl; cs=2*0.003*ts
        fl=f[list(L)].clip(-1.5,1.5).mean(); fs=f[list(S)].clip(-1.5,1.5).mean()
        btc=fwd.loc[t].get('BTCUSDT',np.nan)
        ls.append((t,fl-fs-cl-cs)); lo.append((t,fl-cl-btc))
    for lab,arr in (('long-short',ls),('long-only minus BTC',lo)):
        x=pd.Series(dict(arr)).dropna()
        out=[]
        for a,b in ((2018,2021),(2022,2023),(2024,2026)):
            y=x[(x.index.year>=a)&(x.index.year<=b)]
            out.append(f"{a}-{str(b)[2:]}: {y.mean()*100:+.2f}%/wk t{y.mean()/(y.std()/np.sqrt(len(y))):+.2f} (n{len(y)})")
        print(f"{name:13s} {lab:20s} | "+" | ".join(out))
