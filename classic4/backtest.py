import pandas as pd, numpy as np, glob, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from strategy import signals, simulate
H=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','deriv','history')
rng=np.random.default_rng(11)
allr=[]; rnd=[]
print(f"{'index':10s} {'trades':>6s} {'trend':>5s} {'range':>5s} {'win%':>5s} {'avgR':>7s} {'random avgR':>11s}")
for f in sorted(glob.glob(f'{H}/*_H1.csv.gz')):
    sym=os.path.basename(f).split('_H1')[0]
    if not sym.startswith(('BOOM','CRASH','stpRNG')): continue
    d=pd.read_csv(f); o,h,l,c=[d[k].values.astype(float) for k in ('open','high','low','close')]
    sig,a=signals(o,h,l,c); T=simulate(o,h,l,c,sig,a)
    if not T: print(sym,'no trades'); continue
    R=np.array([t[3] for t in T]); modes=[t[2] for t in T]
    # random baseline: same number of trades, random time & direction, same SL/TP distances in ATR as the real trades
    rs=[]
    for rep in range(200):
        sg=[None]*len(c)
        for (i,side,mode,r,dur) in T:
            j=rng.integers(80,len(c)-130); sd=rng.choice(['L','S'])
            s0=sig[i]; dist_sl=abs(o[i+1]-s0[1])/a[i]; dist_tp=abs(s0[2]-o[i+1])/a[i]
            e=o[j+1] if j+1<len(o) else c[j]
            sg[j]=(sd, e-dist_sl*a[j] if sd=='L' else e+dist_sl*a[j], e+dist_tp*a[j] if sd=='L' else e-dist_tp*a[j], s0[3], 'rand')
        rr=simulate(o,h,l,c,sg,a); rs.append(np.mean([t[3] for t in rr]) if rr else np.nan)
    rs=np.array(rs); p=(rs>=R.mean()).mean()
    allr+= [(sym,t[2],t[3]) for t in T]
    print(f"{sym:10s} {len(T):6d} {modes.count('trend'):5d} {modes.count('range'):5d} {100*(R>0).mean():5.1f} {R.mean():+7.3f} {np.nanmean(rs):+11.3f}   p(random>=strategy) {p:.2f}")
A=pd.DataFrame(allr,columns=['sym','mode','R'])
t=A.R.mean()/(A.R.std()/np.sqrt(len(A)))
print(f"\nALL: trades {len(A)}  avgR {A.R.mean():+.3f}  win {100*(A.R>0).mean():.1f}%  t {t:+.2f}")
print(A.groupby('mode').R.agg(['count','mean']).round(3).to_string())
print(A.groupby(A.sym.str[:4]).R.agg(['count','mean']).round(3).to_string())
