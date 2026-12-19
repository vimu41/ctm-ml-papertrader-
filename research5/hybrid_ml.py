"""Hybrid ML research: classic TA theories (Ichimoku + Hosoda time/N-wave, Fibonacci depth, Wyckoff range/spring)
plus momentum/volatility as FEATURES for a walk-forward LightGBM model on 23 daily markets (2003-2026).
Label: symmetric triple barrier, +2 ATR vs -2 ATR within 20 bars (long view); short = mirror.
Walk-forward: train on all years < Y (20-bar embargo), test year Y, Y = 2010..2026. Costs 0.05 ATR per trade."""
import pandas as pd, numpy as np, glob, os, lightgbm as lgb, warnings
warnings.filterwarnings('ignore')
D=os.environ.get('DATA',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','research3','data'))
MINROWS=int(os.environ.get('MINROWS','1500'))
import sys
TPm,SLm,HOR,COST=(float(sys.argv[1]),float(sys.argv[1]),int(sys.argv[2]),0.05) if len(sys.argv)>2 else (2.0,2.0,20,0.05)
def atr(h,l,c,n=14):
    pc=np.roll(c,1); tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))); tr[0]=h[0]-l[0]
    return pd.Series(tr).rolling(n).mean().values
def mid(h,l,n): return (pd.Series(h).rolling(n).max()+pd.Series(l).rolling(n).min()).values/2
def zigzag_state(h,l,a,k=3.0):
    """causal: for each bar t, info about last CONFIRMED pivots known at t"""
    n=len(h); piv=[]; d=0; ei=0; ep=None
    last=[None]*n
    for i in range(n):
        if not np.isnan(a[i]):
            if d==0: ei,ep,d=i,h[i],1
            elif d==1:
                if h[i]>ep: ei,ep=i,h[i]
                elif ep-l[i]>=k*a[i]: piv.append((ei,ep,1)); d=-1; ei,ep=i,l[i]
            else:
                if l[i]<ep: ei,ep=i,l[i]
                elif h[i]-ep>=k*a[i]: piv.append((ei,ep,-1)); d=1; ei,ep=i,h[i]
        last[i]=piv[-3:] if len(piv)>=3 else None
    return last
def features(d):
    o,h,l,c=d.open.values,d.high.values,d.low.values,d.close.values; n=len(c)
    a=atr(h,l,c); F={}
    ten,kij=mid(h,l,9),mid(h,l,26); sa=(ten+kij)/2; sb=mid(h,l,52)
    top=np.roll(np.fmax(sa,sb),26); bot=np.roll(np.fmin(sa,sb),26); top[:26]=np.nan; bot[:26]=np.nan
    F['ich_above_top']=(c-top)/a; F['ich_below_bot']=(c-bot)/a
    F['ich_tk']=(ten-kij)/a; F['ich_kij_slope']=(kij-np.roll(kij,5))/a
    F['ich_chikou']=(c-np.roll(c,26))/a
    F['ich_future_twist']=(sa-sb)/a          # cloud being built now (known at t)
    last=zigzag_state(h,l,a,3.0)
    bars_since=np.full(n,np.nan); kihon=np.full(n,np.nan); ntgt=np.full(n,np.nan); fib=np.full(n,np.nan)
    taito=np.full(n,np.nan); lastdir=np.full(n,np.nan)
    KS=np.array([9,17,26,33,42,52,65,76])
    for t in range(n):
        P=last[t]
        if P is None or np.isnan(a[t]): continue
        (ia,pa,_),(ib,pb,db),(ic,pc,dc)=P
        bs=t-ic; bars_since[t]=bs
        kihon[t]=np.min(np.abs(KS-bs))                       # distance to nearest Hosoda basic number
        taito[t]=bs/max(ic-ib,1)                              # current leg length vs previous leg (equal-span idea)
        # last pivot C type dc: 1=high,-1=low. N target for the move after C
        if dc==-1: ntgt[t]=(pc+(pb-pa)-c[t])/a[t]                   # A low, B high, C low -> upside N target
        else: ntgt[t]=(pc-(pa-pb)-c[t])/a[t]
        lastdir[t]=-dc
        H=abs(pc-pb); fib[t]=(pc-c[t])/H*(1 if dc==1 else -1) if H>0 else np.nan   # retracement of leg B->C
    F['hos_bars_since_pivot']=bars_since; F['hos_kihon_dist']=kihon; F['hos_taito_ratio']=taito
    F['nwave_target_dist']=ntgt; F['swing_dir']=lastdir; F['fib_depth']=fib
    hh=pd.Series(h).rolling(60).max().shift(1).values; ll=pd.Series(l).rolling(60).min().shift(1).values
    F['wy_range_width']=(hh-ll)/a; F['wy_pos_in_range']=(c-ll)/(hh-ll)
    spring=(l<ll)&(c>ll); upth=(h>hh)&(c<hh)
    F['wy_spring3']=pd.Series(spring.astype(float)).rolling(3).max().values-pd.Series(upth.astype(float)).rolling(3).max().values
    lr=np.log(c); vol=pd.Series(np.diff(lr,prepend=lr[0])).rolling(60).std().values
    for k in (5,21,63,126,252): F[f'mom_{k}']=(lr-np.roll(lr,k))/(vol*np.sqrt(k))
    F['vol_regime']=a/pd.Series(a).rolling(252).median().values
    F['range_bar']=(h-l)/a
    if 'volume' in d.columns and (d.volume>0).mean()>0.9:
        v=d.volume.values.astype(float); vr=v/pd.Series(v).rolling(20).mean().values
        F['wy_vol_ratio']=vr; F['wy_effort_result']=vr/np.maximum(F['range_bar'],0.1)
    else:
        F['wy_vol_ratio']=np.nan; F['wy_effort_result']=np.nan
    X=pd.DataFrame(F); X.iloc[:260]=np.nan
    # label + realised R for long (short R = mirror) with entry at next open
    yl=np.full(n,np.nan); Rl=np.full(n,np.nan); Rs=np.full(n,np.nan)
    for t in range(260,n-1):
        e=o[t+1]; A=a[t]
        if np.isnan(A): continue
        up,dn=e+TPm*A,e-SLm*A; upS,dnS=e+SLm*A,e-TPm*A
        rl=rs=None
        for m in range(t+1,min(n,t+1+HOR)):
            if rl is None:
                if l[m]<=dn: rl=-1.0
                elif h[m]>=up: rl=TPm/SLm
            if rs is None:
                if h[m]>=upS: rs=-1.0
                elif l[m]<=dnS: rs=TPm/SLm
            if rl is not None and rs is not None: break
        end=min(n-1,t+HOR)
        if t+HOR>=n: continue
        if rl is None: rl=(c[end]-e)/(SLm*A)
        if rs is None: rs=(e-c[end])/(SLm*A)
        Rl[t]=rl-COST/SLm; Rs[t]=rs-COST/SLm; yl[t]=1.0 if rl>0 else 0.0
    X['y']=yl; X['Rl']=Rl; X['Rs']=Rs
    X['year']=pd.to_datetime(d.time,unit='s').dt.year.values
    X['t']=np.arange(n)
    return X
rows=[]
for f in sorted(glob.glob(os.path.join(D,'*_D1.csv.gz'))):
    d0=pd.read_csv(f)
    if len(d0)<MINROWS: continue
    X=features(d0); X['mkt']=os.path.basename(f).split('_D1')[0]; rows.append(X)
ALL=pd.concat(rows).dropna(subset=['y']).reset_index(drop=True)
FEATS=[c for c in ALL.columns if c not in ('y','Rl','Rs','year','t','mkt')]
print(f"samples {len(ALL):,}  markets {ALL.mkt.nunique()}  features {len(FEATS)}")
params=dict(objective='binary',learning_rate=0.03,num_leaves=15,min_data_in_leaf=400,feature_fraction=0.7,
            bagging_fraction=0.7,bagging_freq=1,lambda_l2=5.0,verbose=-1,num_threads=2,seed=1)
preds=[]; imp=np.zeros(len(FEATS))
for Y in range(2010,2027):
    tr=ALL[ALL.year<Y]; te=ALL[ALL.year==Y]
    # embargo: drop last HOR bars of training per market
    tr=tr[~((tr.year==Y-1)&(tr.groupby('mkt').t.transform('max')-tr.t<HOR))]
    m=lgb.train(params,lgb.Dataset(tr[FEATS],tr.y),num_boost_round=300)
    p=m.predict(te[FEATS]); imp+=m.feature_importance('gain')
    preds.append(te.assign(p=p))
P=pd.concat(preds)
from sklearn.metrics import roc_auc_score
print(f"\nOut-of-sample 2010-2026: AUC {roc_auc_score(P.y,P.p):.4f}  (0.500 = no skill)   base rate up-first {P.y.mean():.3f}")
def evaluate(sig,name):
    r=np.where(sig>0,P.Rl,np.where(sig<0,P.Rs,np.nan)); s=pd.Series(r,index=P.index).dropna()
    yr=s.groupby(P.loc[s.index,'year']).mean(); t=yr.mean()/(yr.std(ddof=1)/np.sqrt(len(yr)))
    print(f"  {name:42s} trades {len(s):6d}  avgR {s.mean():+.4f}  win {100*(s>0).mean():4.1f}%  t(by year) {t:+.2f}  years+ {int((yr>0).sum())}/{len(yr)}")
    return yr
print("\nAll trades are daily signals (overlapping), R net of cost. Compare:")
rng=np.random.default_rng(3)
evaluate(rng.choice([-1,1],len(P)),'RANDOM direction every day')
evaluate(np.sign(P.mom_126.values),'TREND baseline: sign of 126d momentum')
ich=np.where((P.ich_above_top>0)&(P.ich_tk>0),1,np.where((P.ich_below_bot<0)&(P.ich_tk<0),-1,0))
evaluate(ich,'ICHIMOKU rule: above cloud & T>K (mirror)')
for q in (0.5,0.8,0.9,0.95):
    hi=P.p.quantile(q); lo=P.p.quantile(1-q)
    evaluate(np.where(P.p>=hi,1,np.where(P.p<=lo,-1,0)),f'ML model: top/bottom {round((1-q)*100)}% confidence')
# does ML add beyond trend? only trades where ML agrees vs disagrees with trend
s_ml=np.sign(P.p-0.5); tr_=np.sign(P.mom_126)
hi=P.p.quantile(0.8); lo=P.p.quantile(0.2); conf=(P.p>=hi)|(P.p<=lo)
evaluate(np.where(conf&(s_ml==tr_),s_ml,0),'ML conf 20% AND agrees with trend')
evaluate(np.where(conf&(s_ml!=tr_),s_ml,0),'ML conf 20% AND disagrees with trend')
print("\nSplit check (ML top/bottom 20%): ")
for a_,b_ in ((2010,2017),(2018,2026)):
    sub=(P.year>=a_)&(P.year<=b_); r=np.where(P.p>=hi,P.Rl,np.where(P.p<=lo,P.Rs,np.nan))[sub.values]
    r=r[~np.isnan(r)]; print(f"  {a_}-{b_}: trades {len(r)}  avgR {r.mean():+.4f}")
print("\nFeature importance (gain, share):")
for f_,v in sorted(zip(FEATS,imp/imp.sum()),key=lambda x:-x[1]): print(f"  {f_:22s} {v*100:5.1f}%")
