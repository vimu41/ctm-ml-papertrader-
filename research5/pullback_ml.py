"""Which pullbacks resume the trend? One event per confirmed 3xATR swing: first touch of the 50% retracement
after the swing is confirmed (pre-registered level). Trade: entry at the 50% level, stop = swing origin A,
target = old extreme B (1:1 in price), cost 0.05 ATR. Features known at the touch bar. Walk-forward LightGBM by year."""
import pandas as pd, numpy as np, glob, os, sys, lightgbm as lgb, warnings
warnings.filterwarnings('ignore')
sys.argv=[sys.argv[0]]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'hybrid_ml.py')).read().split('rows=[]')[0])
LV=0.5
def events(d,mkt):
    o,h,l,c=d.open.values,d.high.values,d.low.values,d.close.values; n=len(c)
    a=atr(h,l,c); X=features(d); yrs=pd.to_datetime(d.time,unit='s').dt.year.values
    # confirmed pivots list with confirm index
    piv=[]; dd=0; ei=0; ep=None
    for i in range(n):
        if np.isnan(a[i]): continue
        if dd==0: ei,ep,dd=i,h[i],1
        elif dd==1:
            if h[i]>ep: ei,ep=i,h[i]
            elif ep-l[i]>=3*a[i]: piv.append((ei,ep,1,i)); dd=-1; ei,ep=i,l[i]
        else:
            if l[i]<ep: ei,ep=i,l[i]
            elif h[i]-ep>=3*a[i]: piv.append((ei,ep,-1,i)); dd=1; ei,ep=i,h[i]
    out=[]
    for j in range(len(piv)-1):
        A,B=piv[j],piv[j+1]; up=B[2]==1; H=abs(B[1]-A[1]); s=B[3]
        if s<260 or H<=0: continue
        p=B[1]-LV*H if up else B[1]+LV*H
        if (up and l[s]<=p) or ((not up) and h[s]>=p): continue
        ent=None
        for i in range(s+1,min(n,s+200)):
            if (up and h[i]>=B[1]) or ((not up) and l[i]<=B[1]): break
            if (up and l[i]<=p) or ((not up) and h[i]>=p): ent=i; break
        if ent is None: continue
        risk=abs(p-A[1]); cost=0.05*a[s]/risk
        if (up and l[ent]<=A[1]) or ((not up) and h[ent]>=A[1]): r=-1.0
        else:
            r=None
            for m in range(ent+1,min(n,ent+400)):
                ha=(l[m]<=A[1]) if up else (h[m]>=A[1]); hb=(h[m]>=B[1]) if up else (l[m]<=B[1])
                if ha: r=-1.0; break
                if hb: r=abs(B[1]-p)/risk; break
            if r is None: continue
        sg=1 if up else -1
        f=X.iloc[ent-1].drop(['y','Rl','Rs','year','t']).to_dict()          # features at close BEFORE touch bar
        for k in list(f):
            if k.startswith(('mom_','ich_','nwave','swing','fib')): f[k]=f[k]*sg   # orient features to trade direction
        f.update(dict(imp_size=H/a[s], imp_bars=B[0]-A[0], pb_bars=ent-B[0], conf_lag=s-B[0]))
        out.append(dict(f,R=r-cost,win=int(r>0),year=yrs[ent],mkt=mkt))
    return out
D2=os.environ.get('DATA')
rows=[]
for f in sorted(glob.glob(os.path.join(D2,'*_D1.csv.gz'))):
    d0=pd.read_csv(f)
    if len(d0)<int(os.environ.get('MINROWS','1500')): continue
    rows+=events(d0,os.path.basename(f).split('_D1')[0])
E=pd.DataFrame(rows); FE=[c for c in E.columns if c not in ('R','win','year','mkt')]
print(f"events {len(E):,} markets {E.mkt.nunique()}  years {E.year.min()}-{E.year.max()}  all-events avgR {E.R.mean():+.3f} win {E.win.mean()*100:.1f}%")
prm=dict(objective='binary',learning_rate=0.03,num_leaves=7,min_data_in_leaf=60,feature_fraction=0.7,bagging_fraction=0.8,bagging_freq=1,lambda_l2=5,verbose=-1,num_threads=2,seed=2)
P=[]
for Y in range(2010,int(E.year.max())+1):
    tr=E[E.year<Y]; te=E[E.year==Y]
    if len(te)==0 or len(tr)<300: continue
    m=lgb.train(prm,lgb.Dataset(tr[FE],tr.win),200); P.append(te.assign(p=m.predict(te[FE])))
P=pd.concat(P)
from sklearn.metrics import roc_auc_score
print(f"OOS {P.year.min()}-{P.year.max()}: events {len(P)}  AUC {roc_auc_score(P.win,P.p):.3f}")
def rep(mask,name):
    s=P[mask]; yr=s.groupby('year').R.mean(); t=yr.mean()/(yr.std(ddof=1)/np.sqrt(len(yr))) if len(yr)>2 else np.nan
    print(f"  {name:34s} n {len(s):5d} avgR {s.R.mean():+.3f} win {s.win.mean()*100:5.1f}% t(yr) {t:+.2f} years+ {(yr>0).sum()}/{len(yr)}")
rep(P.R==P.R,'ALL pullbacks (no filter)')
rep(P.mom_126>0,'simple filter: 126d momentum agrees')
for q in (0.5,0.7,0.8):
    rep(P.p>=P.p.quantile(q),f'ML top {round((1-q)*100)}%')
print("by market type (ML top 30%):")
top=P[P.p>=P.p.quantile(0.7)]
print(top.groupby('mkt').R.agg(['count','mean']).round(3).sort_values('mean').to_string())
