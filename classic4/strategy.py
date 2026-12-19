"""CTM-CLASSIC-4: Fibonacci + Ichimoku + Elliott + Wyckoff combined, H1, for Deriv Boom/Crash and Step indices.
All rules fixed in advance (no tuning on results).
TREND MODE (60-bar range wider than 8 ATR):
  Elliott wave-3 entry: last confirmed causal ZigZag(3xATR14) pivots A,B,C (A low, B high, C low for longs).
  Fibonacci: C retraces 38.2%..78.6% of A->B.  Elliott rule: C stays above A.
  Ichimoku: close above the cloud (spans computed 26 bars ago) and Tenkan > Kijun.
  Trigger: close breaks above B -> enter next bar open.  SL = C - 0.25 ATR.  TP = Hosoda N target C + (B - A).  Time exit 120 bars.
  Shorts = mirror.
RANGE MODE (60-bar range narrower than 8 ATR) - Wyckoff:
  Spring: low pierces the 60-bar range low and the bar closes back inside -> long next open, SL = bar low - 0.25 ATR, TP = range high, 60 bars.
  Upthrust = mirror.
One position per symbol. Cost = 0.05 ATR round trip (spread) charged in R."""
import numpy as np, pandas as pd
def atr(h,l,c,n=14):
    pc=np.roll(c,1); tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc))); tr[0]=h[0]-l[0]
    return pd.Series(tr).rolling(n).mean().values
def mid(h,l,n): return (pd.Series(h).rolling(n).max()+pd.Series(l).rolling(n).min()).values/2
def signals(o,h,l,c):
    n=len(c); a=atr(h,l,c)
    ten,kij=mid(h,l,9),mid(h,l,26); sa=(ten+kij)/2; sb=mid(h,l,52)
    top=np.roll(np.fmax(sa,sb),26); bot=np.roll(np.fmin(sa,sb),26); top[:78]=np.nan; bot[:78]=np.nan
    rh=pd.Series(h).rolling(60).max().shift(1).values; rl=pd.Series(l).rolling(60).min().shift(1).values
    piv=[]; d=0; ei=0; ep=None; sig=[None]*n
    for i in range(n):
        if np.isnan(a[i]): continue
        if d==0: ei,ep,d=i,h[i],1
        elif d==1:
            if h[i]>ep: ei,ep=i,h[i]
            elif ep-l[i]>=3*a[i]: piv.append((ei,ep,1)); d=-1; ei,ep=i,l[i]
        else:
            if l[i]<ep: ei,ep=i,l[i]
            elif h[i]-ep>=3*a[i]: piv.append((ei,ep,-1)); d=1; ei,ep=i,h[i]
        if i<80 or np.isnan(top[i]) or np.isnan(rh[i]): continue
        width=(rh[i]-rl[i])/a[i]
        if width>=8 and len(piv)>=3:
            (ia,pa,ta),(ib,pb,tb),(ic,pc,tc)=piv[-3:]
            if ta==-1 and tb==1 and tc==-1:                       # long setup A low, B high, C low
                H=pb-pa; r=(pb-pc)/H if H>0 else 0
                if 0.382<=r<=0.786 and pc>pa and c[i]>top[i] and ten[i]>kij[i] and c[i]>pb and c[i-1]<=pb:
                    sig[i]=('L',pc-0.25*a[i],pc+(pb-pa),120,'trend')
            if ta==1 and tb==-1 and tc==1:                        # short setup
                H=pa-pb; r=(pc-pb)/H if H>0 else 0
                if 0.382<=r<=0.786 and pc<pa and c[i]<bot[i] and ten[i]<kij[i] and c[i]<pb and c[i-1]>=pb:
                    sig[i]=('S',pc+0.25*a[i],pc-(pa-pb),120,'trend')
        elif width<8:
            if l[i]<rl[i] and c[i]>rl[i]: sig[i]=('L',l[i]-0.25*a[i],rh[i],60,'range')
            elif h[i]>rh[i] and c[i]<rh[i]: sig[i]=('S',h[i]+0.25*a[i],rl[i],60,'range')
    return sig,a
def simulate(o,h,l,c,sig,a,cost_atr=0.05):
    n=len(c); out=[]; i=0
    while i<n-1:
        s=sig[i]
        if s is None: i+=1; continue
        side,sl,tp,T,mode=s; e=o[i+1]; risk=abs(e-sl)
        if risk<=0 or (side=='L' and (tp<=e or sl>=e)) or (side=='S' and (tp>=e or sl<=e)): i+=1; continue
        res=None
        for m in range(i+1,min(n,i+1+T)):
            if side=='L':
                if l[m]<=sl: res=-1.0; break
                if h[m]>=tp: res=(tp-e)/risk; break
            else:
                if h[m]>=sl: res=-1.0; break
                if l[m]<=tp: res=(e-tp)/risk; break
        if res is None: m=min(n-1,i+T); res=((c[m]-e) if side=='L' else (e-c[m]))/risk
        out.append((i,side,mode,res-cost_atr*a[i]/risk,m-i)); i=m+1
    return out
