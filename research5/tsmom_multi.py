"""Benchmark: classic time-series momentum (Moskowitz-Ooi-Pedersen 2012 style) on the 25 multi-asset + 18 FX daily markets.
Monthly rebalance; position = sign(12m return) (also 3m and blend); each asset scaled to 10% annual vol (60d EWMA, lagged);
equal risk across assets; cost 0.05% of traded notional (2bp FX). Reports by period."""
import pandas as pd, numpy as np, glob, os
def load(pat,cost):
    out={}
    for f in sorted(glob.glob(pat)):
        d=pd.read_csv(f)
        if len(d)<1500: continue
        s=pd.Series(d.close.values,index=pd.DatetimeIndex(pd.to_datetime(d.time,unit='s')).normalize()); s=s[~s.index.duplicated()]
        out[os.path.basename(f).split('_D1')[0]]=(s,cost)
    return out
M={**load('research5/data/*_D1.csv.gz',0.0005),**load('research3/data/*_D1.csv.gz',0.0002)}
M.pop('GLD',None)   # duplicate of GOLD
px=pd.DataFrame({k:v[0] for k,v in M.items()}).sort_index().ffill(limit=5)
cost=pd.Series({k:v[1] for k,v in M.items()})
r=np.log(px).diff()
vol=r.ewm(span=60).std()*np.sqrt(252)
me=px.resample('ME').last().index
def run(lb_days):
    sig=np.sign(np.log(px).diff(lb_days)) if isinstance(lb_days,int) else sum(np.sign(np.log(px).diff(k)) for k in lb_days)/len(lb_days)
    w=(sig*(0.10/vol)).clip(-3,3)
    W=w.reindex(me,method='ffill').reindex(px.index,method='ffill').shift(1)   # decided at month end, held next month
    n_act=W.notna().sum(axis=1).replace(0,np.nan)
    W=W.div(n_act,axis=0).mul(n_act**0.5,axis=0)     # ~portfolio vol stays near 10% if uncorrelated
    gross=(W*r).sum(axis=1)
    tc=(W.diff().abs()*cost).sum(axis=1)
    return gross-tc
for name,lb in (('12m',252),('3m',63),('blend 1/3/12m',(21,63,252))):
    p=run(lb).loc['2002':]
    def st(x): return f"ann {x.mean()*252*100:+5.1f}%  vol {x.std()*np.sqrt(252)*100:4.1f}%  Sharpe {x.mean()/x.std()*np.sqrt(252):+.2f}"
    print(f"TSMOM {name:14s} 2002-2009: {st(p.loc[:'2009'])} | 2010-2017: {st(p.loc['2010':'2017'])} | 2018-2026: {st(p.loc['2018':])}")
