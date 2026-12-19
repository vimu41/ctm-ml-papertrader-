import pandas as pd, numpy as np, glob, os, sys
sys.path.insert(0,'/home/claude/fibtest')
import importlib.util as _u
exec(open("research4/fib_test.py").read().split("ratios=[]")[0])
FIB=[0.382,0.5,0.618]; CTRL=[0.30,0.44,0.56,0.70]
LEVELS=FIB+CTRL
def run(h,l,c,K=3.0,spread_atr=0.05):
    a=atr(h,l,c); P=zigzag(h,l,a,K); out=[]
    for j in range(len(P)-1):
        A,B=P[j],P[j+1]; H=abs(B[1]-A[1]); up=B[2]=='H'; start=B[3]
        if H<=0 or np.isnan(a[start]): continue
        for L in LEVELS:
            p=B[1]-L*H if up else B[1]+L*H
            if (up and l[start]<=p) or ((not up) and h[start]>=p): continue   # already passed at confirmation
            ent=None
            for i in range(start+1,min(len(h),start+300)):
                if (up and h[i]>=B[1]) or ((not up) and l[i]<=B[1]): break      # trend resumed before touch: no trade
                if (up and l[i]<=p) or ((not up) and h[i]>=p): ent=i; break
            if ent is None: continue
            risk=abs(p-A[1]); cost=spread_atr*a[start]/risk                       # round-trip cost in R
            res=None
            # same-bar: entry bar may also hit A -> count loss (conservative)
            if (up and l[ent]<=A[1]) or ((not up) and h[ent]>=A[1]): res=-1.0
            else:
                for m in range(ent+1,min(len(h),ent+400)):
                    hb=(h[m]>=B[1]) if up else (l[m]<=B[1]); ha=(l[m]<=A[1]) if up else (h[m]>=A[1])
                    if ha: res=-1.0; break
                    if hb: res=abs(B[1]-p)/risk; break
            if res is None: continue
            out.append((L,res-cost,ent))
    return out
files=sorted(glob.glob('/home/claude/ctm-ml-papertrader-/research3/data/*_D1.csv.gz'))
rng=np.random.default_rng(7)
real=[];null=[]
for f in files:
    d=pd.read_csv(f); h,l,c,o=d.high.values,d.low.values,d.close.values,d.open.values
    yrs=pd.to_datetime(d.time,unit='s').dt.year.values
    for L,r,e in run(h,l,c): real.append((L,r,yrs[e],os.path.basename(f)[:6]))
    # NULL: shuffle daily bars (log-return of close, and high/low offsets) -> same vol, no trend memory
    for rep in range(3):
        lr=np.diff(np.log(c)); idx=rng.permutation(len(lr))
        hi_off=np.log(h[1:]/c[1:])[idx]; lo_off=np.log(l[1:]/c[1:])[idx]
        cc=np.exp(np.concatenate([[np.log(c[0])],np.log(c[0])+np.cumsum(lr[idx])]))
        hh=np.concatenate([[h[0]],cc[1:]*np.exp(hi_off)]); ll=np.concatenate([[l[0]],cc[1:]*np.exp(lo_off)])
        for L,r,e in run(hh,ll,cc): null.append((L,r))
R=pd.DataFrame(real,columns=['L','R','yr','m']); N=pd.DataFrame(null,columns=['L','R'])
print("Tradable test: limit entry at level after swing confirmed, stop = swing origin A, target = old extreme B, cost 0.05 ATR round trip")
print(f"{'level':>6} {'n':>5} {'avgR real':>9} {'t(yr-cluster)':>13} {'win%':>5} | {'avgR shuffled-null':>18}")
for L in LEVELS:
    g=R[R.L==L]; yr=g.groupby('yr').R.mean(); t=yr.mean()/(yr.std(ddof=1)/np.sqrt(len(yr)))
    gn=N[N.L==L]
    print(f"{('FIB ' if L in FIB else 'ctl ')+str(L):>9} {len(g):5d} {g.R.mean():+9.3f} {t:+13.2f} {100*(g.R>0).mean():5.1f} | {gn.R.mean():+18.3f} (n {len(gn)})")
print("\nSplit 2003-2014 vs 2015-2026 (avg R, all levels pooled):", round(R[R.yr<=2014].R.mean(),3), round(R[R.yr>=2015].R.mean(),3))
print("Fib levels pooled avg R:", round(R[R.L.isin(FIB)].R.mean(),3), " control levels pooled:", round(R[R.L.isin(CTRL)].R.mean(),3))
print("Gold/silver only avg R:", round(R[R.m.str.startswith('XA')].R.mean(),3), " FX only:", round(R[~R.m.str.startswith('XA')].R.mean(),3))
