"""Grok idea #3: commodity shock -> commodity currency with lagged adjustment.
Signal at close t: commodity daily log return (oil for CAD & NOK-less; copper & gold for AUD; dairy n/a -> NZD uses copper).
Trade the currency at close t for 1 day (and 5 days) in the direction implied (oil up -> CAD up -> USDCAD down).
Note: Yahoo futures settle ~ 18:30-19:30 UTC; FX close ~ 21:00-22:00 UTC, so part of the 'lag' may be timing. We therefore
also test a 1-day-delayed entry (signal t, trade from close t+1)."""
import pandas as pd, numpy as np, os
B=os.path.dirname(os.path.abspath(__file__))
def s(p):
    d=pd.read_csv(p); x=pd.Series(d.close.values,index=pd.DatetimeIndex(pd.to_datetime(d.time,unit='s')).normalize()); return x[~x.index.duplicated()]
C={k:s(f'{B}/../research5/data/{k}_D1.csv.gz') for k in ('OIL','COPPER','GOLD')}
F={k:s(f'{B}/../research3/data/{k}_D1.csv.gz') for k in ('USDCAD','AUDUSD','NZDUSD')}
pairs=[('OIL','USDCAD',-1),('COPPER','AUDUSD',1),('GOLD','AUDUSD',1),('COPPER','NZDUSD',1)]
for com,fx,sg in pairs:
    df=pd.DataFrame({'c':np.log(C[com]).diff(),'f':np.log(F[fx]).diff()}).dropna()
    df=df[(df.c.abs()<0.2)]
    z=df.c/df.c.rolling(60).std()
    for delay in (0,1):
        for H in (1,5):
            fwd=df.f.rolling(H).sum().shift(-H-delay)*sg
            big=z.abs()>1.5
            pos=np.sign(z)
            r=(pos*fwd)[big].dropna()-0.00006*1
            out=[]
            for a,b in ((2003,2012),(2013,2019),(2020,2026)):
                x=r[(r.index.year>=a)&(r.index.year<=b)]
                out.append(f"{a}-{str(b)[2:]}: {x.mean()*1e4:+5.1f}bp t{x.mean()/(x.std()/np.sqrt(len(x))):+.1f} n{len(x)}")
            print(f"{com:6s}->{fx} delay{delay} hold{H}d |z|>1.5: "+" | ".join(out))
