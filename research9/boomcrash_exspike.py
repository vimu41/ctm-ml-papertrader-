"""Question (Chathuranga, 27 Dec): if we IGNORE the spikes, can the remaining Boom/Crash chart be analysed like a normal market?
Method (M1 data, 45 days, 6 indices):
 1. Detect spike minutes: return in the spike direction > 8 x robust sigma (MAD) of all M1 returns.
 2. Build an EX-SPIKE chart: the same price path with every spike minute's jump removed (glued together).
 3. Tests on the ex-spike chart:
    a) autocorrelation of returns (M1 lags 1-5, M15 lags 1-4)  -> trend (>0) or mean-reversion (<0) memory?
    b) variance ratio VR(q) = var(q-bar returns)/(q*var(1-bar))  -> 1.0 = pure random walk
    c) three classic chart rules on M15 ex-spike bars, held 4 bars (1h): MA20/50 trend, 20-bar z-score reversion, 60-bar breakout
       compared with the same rules on a SHUFFLED ex-spike chart (same moves, no memory) -> p-value
 4. For each rule also the REAL outcome on the real chart (spikes included), because the spikes still hit real trades."""
import pandas as pd, numpy as np, os
H=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','deriv','history')
rng=np.random.default_rng(5)
def rules(c):
    s=pd.Series(c); r=np.log(s).diff()
    ma20,ma50=s.rolling(20).mean(),s.rolling(50).mean()
    z=(s-ma20)/s.rolling(20).std()
    hh=s.rolling(60).max().shift(1); ll=s.rolling(60).min().shift(1)
    sig={'MA20/50 trend':np.sign(ma20-ma50),
         'z-score reversion':np.where(z>2,-1,np.where(z<-2,1,0)),
         '60-bar breakout':np.where(s>hh,1,np.where(s<ll,-1,0))}
    fwd=(np.log(s).shift(-4)-np.log(s))           # next 4 bars (1 hour on M15)
    return {k:(np.asarray(v,float),fwd.values) for k,v in sig.items()}
def score(sigfwd):
    sg,fw=sigfwd; m=(sg!=0)&~np.isnan(sg)&~np.isnan(fw)
    return (sg[m]*fw[m]).mean() if m.sum()>30 else np.nan, int(m.sum())
print(f"{'index':10s} {'spikes':>6s} | {'AC M1 l1':>8s} {'AC M15 l1':>9s} {'VR(15)':>7s} {'VR(60)':>7s} | rule: ex-spike avg bp (p vs shuffled) / real-chart avg bp")
for sym in ('BOOM300N','BOOM500','BOOM1000','CRASH300N','CRASH500','CRASH1000'):
    d=pd.read_csv(f'{H}/{sym}_M1.csv.gz'); c=d.close.values.astype(float)
    r=np.diff(np.log(c)); mad=np.median(np.abs(r-np.median(r)))*1.4826
    up=sym.startswith('BOOM'); spike=(r>8*mad) if up else (r<-8*mad)
    rx=np.where(spike,np.median(r[~spike]),r)                     # remove the jump (keep a normal drift minute)
    cx=np.exp(np.concatenate([[np.log(c[0])],np.log(c[0])+np.cumsum(rx)]))
    ac1=pd.Series(rx).autocorr(1)
    c15=cx[::15]; r15=np.diff(np.log(c15)); ac15=pd.Series(r15).autocorr(1)
    def vr(x,q):
        xq=pd.Series(x).rolling(q).sum().dropna().values[::q]; return xq.var()/(q*x.var())
    out=[]
    real15=c[::15]
    R=rules(c15); Rreal=rules(real15)
    for k in R:
        s_ex,n=score(R[k])
        # shuffled null: same ex-spike M15 moves in random order
        nulls=[]
        for _ in range(200):
            sh=np.exp(np.concatenate([[np.log(c15[0])],np.log(c15[0])+np.cumsum(rng.permutation(r15))]))
            nulls.append(score(rules(sh)[k])[0])
        nulls=np.array(nulls); p=(np.abs(nulls-np.nanmean(nulls))>=abs(s_ex-np.nanmean(nulls))).mean()
        # real outcome: SAME signals (from ex-spike chart) applied to the REAL price path
        sg=R[k][0]; fr=Rreal[k][1]; m=(sg!=0)&~np.isnan(sg)&~np.isnan(fr)
        real=(sg[m]*fr[m]).mean()
        out.append(f"{k.split()[0]} {s_ex*1e4:+5.2f}(p{p:.2f})/{real*1e4:+5.2f}")
    print(f"{sym:10s} {int(spike.sum()):6d} | {ac1:+8.3f} {ac15:+9.3f} {vr(rx,15):7.3f} {vr(rx,60):7.3f} | "+"  ".join(out))
