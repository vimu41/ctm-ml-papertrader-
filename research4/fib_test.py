import pandas as pd, numpy as np, glob, os, sys
FIB=[0.236,0.382,0.5,0.618,0.786]
CTRL=[0.30,0.44,0.56,0.70]
GRID=np.round(np.arange(0.20,0.83,0.02),2)   # all levels for the bounce test
def atr(h,l,c,n=14):
    tr=np.maximum(h-l,np.maximum(abs(h-np.roll(c,1)),abs(l-np.roll(c,1)))); tr[0]=h[0]-l[0]
    return pd.Series(tr).rolling(n).mean().values
def zigzag(h,l,a,k):
    # returns pivots: list of (idx, price, type, confirm_idx); causal confirmation
    piv=[]; d=0; ext_i=0; ext_p=None
    for i in range(20,len(h)):
        if np.isnan(a[i]): continue
        if d==0:
            ext_i,ext_p,d=i,h[i],1; continue
        if d==1:
            if h[i]>ext_p: ext_i,ext_p=i,h[i]
            elif ext_p-l[i]>=k*a[i]:
                piv.append((ext_i,ext_p,'H',i)); d=-1; ext_i,ext_p=i,l[i]
        else:
            if l[i]<ext_p: ext_i,ext_p=i,l[i]
            elif h[i]-ext_p>=k*a[i]:
                piv.append((ext_i,ext_p,'L',i)); d=1; ext_i,ext_p=i,h[i]
    return piv
ratios=[]; touches=[]
files=sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','research3','data','*_D1.csv.gz')))
K=float(sys.argv[1]) if len(sys.argv)>1 else 3.0
for f in files:
    d=pd.read_csv(f); h,l,c=d.high.values,d.low.values,d.close.values
    a=atr(h,l,c); P=zigzag(h,l,a,K)
    for j in range(len(P)-2):
        A,B,C=P[j],P[j+1],P[j+2]
        H=abs(B[1]-A[1])
        if H<=0: continue
        r=abs(C[1]-B[1])/H
        if r<1: ratios.append(r)
        # bounce test: after B confirmed (B[3]), first touch of each level, then B-first vs A-first
        up = B[2]=='H'   # impulse up A(L)->B(H), retrace down
        start=B[3]
        lv_price={L:(B[1]-L*H if up else B[1]+L*H) for L in GRID}
        # levels already passed at confirmation bar are not tradable (avoid look-ahead)
        done=set()
        for L,p in lv_price.items():
            if (up and l[start]<=p) or ((not up) and h[start]>=p): done.add(L)
        for i in range(start+1,min(len(h),start+400)):
            # stop if B exceeded (trend resumed) or A broken
            for L,p in lv_price.items():
                if L in done: continue
                hit = (l[i]<=p) if up else (h[i]>=p)
                if hit:
                    done.add(L)
                    # outcome from next bar: reach B first (win) or A first (loss)
                    res=None
                    for m in range(i+1,min(len(h),i+600)):
                        hb = (h[m]>=B[1]) if up else (l[m]<=B[1])
                        ha = (l[m]<=A[1]) if up else (h[m]>=A[1])
                        if hb and ha: res=None; break
                        if hb: res=1; break
                        if ha: res=0; break
                    if res is not None: touches.append((L,res,os.path.basename(f)[:6]))
            if len(done)==len(GRID): break
            if (up and h[i]>=B[1]) or ((not up) and l[i]<=B[1]): break
            if (up and l[i]<=A[1]) or ((not up) and h[i]>=A[1]): break
r=np.array(ratios)
print(f"ZigZag {K}xATR(14) on {len(files)} daily markets (2003-2026): {len(r)} completed pullbacks (retracement <100%)")
print("\nTEST 1 - where do pullbacks END? (density in +-2% band vs the two neighbouring bands)")
def band(x,lo,hi): return ((r>=lo)&(r<hi)).sum()
for L in FIB+CTRL:
    inn=band(r,L-0.02,L+0.02); nb=(band(r,L-0.06,L-0.02)+band(r,L+0.02,L+0.06))/2
    tag='FIB ' if L in FIB else 'ctrl'
    z=(inn-nb)/np.sqrt(max(nb,1)*1.5)
    print(f"  {tag} {L:5.3f}: in band {inn:5d}  neighbours avg {nb:7.1f}  ratio {inn/max(nb,1):5.2f}  z {z:+5.2f}")
print("  median retracement:",round(float(np.median(r)),3))
T=pd.DataFrame(touches,columns=['L','win','m'])
print(f"\nTEST 2 - after price TOUCHES a level, does the trend resume (reach old high B) before full reversal (reach A)?")
print("  random-walk expectation from a retrace r = 1 - r.  'edge' = actual - expected.")
rows=[]
for L,g in T.groupby('L'):
    n=len(g); w=g.win.mean(); e=1-L; se=np.sqrt(e*(1-e)/n)
    rows.append((L,n,w,e,w-e,(w-e)/se))
R=pd.DataFrame(rows,columns=['L','n','win','exp','edge','z'])
for _,x in R.iterrows():
    near=min(abs(x.L-f) for f in FIB)<0.011
    print(f"  {'FIB*' if near else '    '} level {x.L:4.2f}: n {int(x.n):5d}  resumes {x.win*100:5.1f}%  random {x.exp*100:5.1f}%  edge {x.edge*100:+5.1f}%  z {x.z:+5.2f}")
fibmask=R.L.apply(lambda v: min(abs(v-f) for f in FIB)<0.011)
print(f"\n  average edge at Fibonacci-nearest levels: {R[fibmask].edge.mean()*100:+.2f}%   at all other levels: {R[~fibmask].edge.mean()*100:+.2f}%")
