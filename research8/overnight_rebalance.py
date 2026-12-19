"""A) Overnight vs intraday (Grok #2): overnight = open_t / close_{t-1}; intraday = close_t / open_t. Indices & ETFs (Yahoo).
   Tradable version: hold CFD from close to next open; cost 2 bp round trip + overnight financing 5%/yr (~1.4 bp/night).
B) Index rebalancing (my idea): S&P quarterly rebalance at close of 3rd Friday of Mar/Jun/Sep/Dec. Test SP500/NASDAQ returns
   on the rebalance day and the next 2 days (reversal), plus BTC around quarterly futures expiry (last Friday of Mar/Jun/Sep/Dec)."""
import pandas as pd, numpy as np, os
B=os.path.dirname(os.path.abspath(__file__))
def load(k):
    d=pd.read_csv(f'{B}/../research5/data/{k}_D1.csv.gz'); d.index=pd.DatetimeIndex(pd.to_datetime(d.time,unit='s')).normalize()
    return d[~d.index.duplicated()]
print("A) OVERNIGHT vs INTRADAY (avg bp per day; tradable overnight = gross - 2bp - 1.4bp)")
for k in ('SP500','NASDAQ','DOW','DAX','FTSE','NIKKEI','HSI','GLD','TLT','EEM','XLE'):
    d=load(k); d=d[(d.open>0)&(d.open!=d.close)]
    on=np.log(d.open/d.close.shift(1)); intra=np.log(d.close/d.open)
    ok=(on.abs()<0.15)&(intra.abs()<0.15); on,intra=on[ok],intra[ok]
    out=[]
    for a,b in ((2000,2009),(2010,2017),(2018,2026)):
        o=on[(on.index.year>=a)&(on.index.year<=b)]; i=intra[(intra.index.year>=a)&(intra.index.year<=b)]
        if len(o)<200: out.append('   n/a   '); continue
        net=o-0.00034
        out.append(f"ON {o.mean()*1e4:+5.1f} / ID {i.mean()*1e4:+5.1f} | net ON {net.mean()*1e4:+5.1f} t{net.mean()/(net.std()/np.sqrt(len(net))):+.1f}")
    print(f"  {k:7s} " + " || ".join(f"{p}: {s}" for p,s in zip(('00-09','10-17','18-26'),out)))
print("\nB) S&P QUARTERLY REBALANCE (3rd Friday Mar/Jun/Sep/Dec): avg return bp")
def third_fridays(y0,y1,months=(3,6,9,12)):
    out=[]
    for y in range(y0,y1+1):
        for m in months:
            d=pd.Timestamp(y,m,1); f=d+pd.Timedelta(days=(4-d.weekday())%7)+pd.Timedelta(weeks=2); out.append(f)
    return out
for k in ('SP500','NASDAQ'):
    d=load(k); r=np.log(d.close).diff()
    for lab,off in (('Thu before',-1),('rebalance Fri',0),('Mon after',1),('Tue after',2)):
        v=[]
        for f in third_fridays(2000,2026):
            idx=r.index.searchsorted(f)
            if idx>=len(r) or abs((r.index[min(idx,len(r)-1)]-f).days)>3: continue
            j=idx+off
            if 0<j<len(r): v.append(r.iloc[j])
        v=np.array(v); allr=r.dropna()
        print(f"  {k:6s} {lab:14s} n {len(v):3d} avg {v.mean()*1e4:+6.1f} bp (all days {allr.mean()*1e4:+.1f})  t {(v.mean()-allr.mean())/(v.std()/np.sqrt(len(v))):+.2f}")
print("\nB2) BTC around quarterly futures expiry (last Friday of quarter): avg 1-day return bp")
d=load('BTC'); r=np.log(d.close).diff()
def last_fridays(y0,y1):
    out=[]
    for y in range(y0,y1+1):
        for m in (3,6,9,12):
            e=(pd.Timestamp(y,m,1)+pd.offsets.MonthEnd(0)); out.append(e-pd.Timedelta(days=(e.weekday()-4)%7))
    return out
for lab,offs in (('week before (-5..-1)',range(-5,0)),('expiry day',[0]),('3 days after',range(1,4))):
    v=[]
    for f in last_fridays(2015,2026):
        idx=r.index.searchsorted(f)
        for o in offs:
            j=idx+o
            if 0<j<len(r): v.append(r.iloc[j])
    v=np.array(v); print(f"  BTC {lab:22s} n {len(v):3d} avg {v.mean()*1e4:+6.1f} bp vs all {r.mean()*1e4:+.1f}  t {(v.mean()-r.mean())/(v.std()/np.sqrt(len(v))):+.2f}")
