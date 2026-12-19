"""IDEA 1 - crypto positioning signals on BTC/ETH (Binance, 2020-2026), daily decisions at 00:00 UTC using data up to then.
Signals (causal percentile vs trailing 365 days): funding (3-day avg), perp-spot basis, taker-buy ratio (3-day).
Rule: percentile >= 90 -> SHORT 7 days; <= 10 -> LONG 7 days (contrarian) and also the momentum (opposite) version.
Short leg earns/pays funding. Cost 0.10% round trip per trade. Benchmarks: random-day trades with same count, buy&hold.
Non-overlapping: after a trade, wait until it ends."""
import pandas as pd, numpy as np, os
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','research3','data')
def load(sym):
    f=pd.read_csv(f'{D}/{sym}_funding.csv.gz',header=None,names=['t','h','rate'])
    f['d']=pd.to_datetime(f.t,unit='ms').dt.floor('D'); fd=f.groupby('d').rate.sum()       # daily funding (3 settlements)
    cols=['t','o','h','l','c','v','ct','qv','n','tbv','tbq','x']
    p=pd.read_csv(f'{D}/{sym}_perp1d.csv.gz',header=None,names=cols); s=pd.read_csv(f'{D}/{sym}_spot1d.csv.gz',header=None,names=cols)
    p.index=pd.to_datetime(p.t,unit='ms'); s.index=pd.to_datetime(s.t,unit='ms')
    df=pd.DataFrame({'spot':s.c,'perp':p.c,'tbr':p.tbv/p.v}).join(fd.rename('fund')).dropna()
    df['basis']=df.perp/df.spot-1
    df['fund3']=df.fund.rolling(3).mean(); df['tbr3']=df.tbr.rolling(3).mean()
    return df
def pct(x,win=365): return x.rolling(win,min_periods=180).apply(lambda a:(a[:-1]<a[-1]).mean(),raw=True)
H=7; COST=0.001
def backtest(df,sig,mode):
    # sig known at close of day t (bar t covers day t); trade from close t to close t+H
    sp=df.spot.values; fu=df.fund.values; P=sig.values; yrs=df.index.year; trades=[]
    i=0
    while i<len(df)-H:
        p=P[i]
        if np.isnan(p): i+=1; continue
        side=0
        if p>=0.9: side=-1 if mode=='contra' else 1
        elif p<=0.1: side=1 if mode=='contra' else -1
        if side==0: i+=1; continue
        r=np.log(sp[i+H]/sp[i])*side
        if side==-1: r+=fu[i+1:i+H+1].sum()          # short perp receives positive funding
        else: r-=0                                     # long spot: no funding
        trades.append((yrs[i],r-COST,side)); i+=H
    return pd.DataFrame(trades,columns=['yr','r','side'])
def randbench(df,n,reps=500,seed=0):
    rng=np.random.default_rng(seed); sp=np.log(df.spot.values); out=[]
    for _ in range(reps):
        idx=rng.integers(200,len(sp)-H,n); side=rng.choice([-1,1],n)
        out.append(((sp[idx+H]-sp[idx])*side-COST).mean())
    return np.array(out)
for sym in ('BTCUSDT','ETHUSDT'):
    df=load(sym); print(f"\n===== {sym}  {df.index[0].date()} -> {df.index[-1].date()}  days {len(df)}  avg daily funding {df.fund.mean()*100:.4f}%")
    bh=np.log(df.spot).diff(H).shift(-H).dropna()
    print(f"  buy&hold avg 7-day log return {bh.mean()*100:+.2f}%")
    for name,col in (('funding 3d','fund3'),('basis','basis'),('taker-buy ratio 3d','tbr3')):
        pc=pct(df[col])
        for mode in ('contra','momo'):
            T=backtest(df,pc,mode)
            if len(T)<5: print(f"  {name:20s} {mode:6s} too few trades"); continue
            rb=randbench(df,len(T)); pv=(rb>=T.r.mean()).mean()
            a=T[T.yr<=2022].r; b=T[T.yr>=2023].r
            print(f"  {name:20s} {mode:6s} trades {len(T):3d} avg {T.r.mean()*100:+.2f}%/trade  win {100*(T.r>0).mean():4.1f}%  p(random>=) {pv:.3f}  | 2020-22 {a.mean()*100:+.2f}% (n{len(a)})  2023-26 {b.mean()*100:+.2f}% (n{len(b)})")

print("\n===== Funding-gated trend (AI consensus idea): long spot when 60d return > 0; variant: flat when 3d-funding percentile >= 90")
for sym in ('BTCUSDT','ETHUSDT'):
    df=load(sym); r=np.log(df.spot).diff().shift(-1)          # next-day return
    mom=(np.log(df.spot).diff(60)>0).astype(float); pc=pct(df.fund3)
    gate=mom*(pc<0.9).astype(float)
    for name,pos in (('buy&hold',pd.Series(1.0,index=df.index)),('trend 60d',mom),('trend + funding gate',gate)):
        tc=pos.diff().abs().fillna(0)*0.0005; pnl=(pos*r-tc).dropna()
        def sh(x): return x.mean()/x.std()*np.sqrt(365) if x.std()>0 else np.nan
        a=pnl[pnl.index.year<=2022]; b=pnl[pnl.index.year>=2023]
        dd=(pnl.cumsum()-pnl.cumsum().cummax()).min()
        print(f"  {sym} {name:22s} Sharpe all {sh(pnl):+.2f} | 2020-22 {sh(a):+.2f} | 2023-24 {sh(b):+.2f} | maxDD {dd*100:5.1f}% (log)")
