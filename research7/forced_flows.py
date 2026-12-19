"""My own idea: FORCED FLOWS (calendar flows that must happen regardless of opinion).
Test A - Turn-of-month (TOM): pension/salary inflows. Return on last trading day + first 3 trading days vs all other days,
         per market and pooled, split 2000-09 / 2010-17 / 2018-26 to check decay.
Test B - Month-end FX rebalancing: foreign holders of US equities sell USD near month end after US stocks outperformed.
         Signal = S&P500 month-to-date return (known at close of day -2 before month end). Trade USD pairs on the last 2 trading days.
         Prediction: SP500 MTD up -> USD weakens (EURUSD up, USDJPY down) into month end."""
import pandas as pd, numpy as np, glob, os
B=os.path.dirname(os.path.abspath(__file__))
def series(path):
    d=pd.read_csv(path); s=pd.Series(d.close.values,index=pd.DatetimeIndex(pd.to_datetime(d.time,unit='s')).normalize())
    return s[~s.index.duplicated()]
M={os.path.basename(f).split('_D1')[0]:series(f) for f in glob.glob(f'{B}/../research5/data/*_D1.csv.gz')}
M.pop('GLD',None)
print("TEST A - Turn-of-month: avg daily return on TOM days (last day + first 3) minus other days, in basis points")
rows=[]
for k,s in sorted(M.items()):
    r=np.log(s).diff().dropna(); df=pd.DataFrame({'r':r}); df['ym']=df.index.to_period('M')
    df['rk']=df.groupby('ym').cumcount(); df['rk_end']=df.groupby('ym').r.transform('count')-1-df.rk
    df['tom']=(df.rk<=2)|(df.rk_end==0)
    for a,b in ((2000,2009),(2010,2017),(2018,2026)):
        x=df[(df.index.year>=a)&(df.index.year<=b)]
        if len(x)<500: continue
        diff=(x[x.tom].r.mean()-x[~x.tom].r.mean())*1e4
        se=np.sqrt(x[x.tom].r.var()/x.tom.sum()+x[~x.tom].r.var()/(~x.tom).sum())*1e4
        rows.append((k,f'{a}-{b}',diff,diff/se))
R=pd.DataFrame(rows,columns=['mkt','period','tom_minus_other_bp','t'])
piv=R.pivot(index='mkt',columns='period',values='tom_minus_other_bp').round(1)
tp=R.pivot(index='mkt',columns='period',values='t').round(1)
print(piv.astype(str).add('  (t ').add(tp.astype(str)).add(')').to_string())
eq=['SP500','NASDAQ','DOW','DAX','FTSE','NIKKEI','HSI','EEM','XLE']
print("\nEquity indices pooled (bp/day TOM minus other):"); print(R[R.mkt.isin(eq)].groupby('period').tom_minus_other_bp.mean().round(2).to_string())
print("All 24 markets pooled:"); print(R.groupby('period').tom_minus_other_bp.mean().round(2).to_string())

print("\nTEST B - Month-end USD rebalancing (trade last 2 trading days of month)")
sp=M['SP500']
fx={}
for f in glob.glob(f'{B}/../research3/data/*_D1.csv.gz'):
    k=os.path.basename(f)[:6]
    if k in ('EURUSD','GBPUSD','AUDUSD','NZDUSD','USDJPY','USDCHF','USDCAD'): fx[k]=series(f)
res=[]
for k,s in fx.items():
    usd_base=k.startswith('USD')
    df=pd.DataFrame({'fx':s,'sp':sp}).dropna(); df['ym']=df.index.to_period('M')
    for ym,g in df.groupby('ym'):
        if len(g)<10: continue
        prev_end=df[df.ym<ym].sp
        if len(prev_end)==0: continue
        sig_day=g.index[-3]; entry=g.fx.iloc[-3]; exitp=g.fx.iloc[-1]
        mtd=g.sp.loc[sig_day]/prev_end.iloc[-1]-1
        usd_ret=np.log(exitp/entry)*(1 if usd_base else -1)       # + = USD strengthened over last 2 days
        pos=-np.sign(mtd)                                          # SP up -> sell USD
        res.append((k,ym.year,pos*usd_ret-0.00004))                # 0.4 pip-ish cost
T=pd.DataFrame(res,columns=['pair','yr','r'])
for a,b in ((2003,2009),(2010,2017),(2018,2026)):
    x=T[(T.yr>=a)&(T.yr<=b)]; m=x.groupby(['yr']).r.mean()
    print(f"  {a}-{b}: trades {len(x):4d}  avg {x.r.mean()*1e4:+.1f} bp/trade  win {100*(x.r>0).mean():.1f}%  t(by year) {m.mean()/(m.std(ddof=1)/np.sqrt(len(m))):+.2f}")
print("  by pair (all years, bp):", T.groupby('pair').r.mean().mul(1e4).round(1).to_dict())

# Robustness: the 7 pairs are one USD bet -> evaluate the BASKET once per month (honest sample size)
T['ym']=T.yr.astype(str)
res2=[]
for k,s in fx.items():
    pass
bm=[]
for k,s in fx.items():
    usd_base=k.startswith('USD'); df=pd.DataFrame({'fx':s,'sp':sp}).dropna(); df['ym']=df.index.to_period('M')
    for ym,g in df.groupby('ym'):
        if len(g)<10: continue
        prev=df[df.ym<ym].sp
        if len(prev)==0: continue
        mtd=g.sp.iloc[-3]/prev.iloc[-1]-1
        bm.append((str(ym),ym.year,abs(mtd),-np.sign(mtd)*np.log(g.fx.iloc[-1]/g.fx.iloc[-3])*(1 if usd_base else -1)-0.00004))
Bk=pd.DataFrame(bm,columns=['ym','yr','absmtd','r']).groupby(['ym','yr']).agg(r=('r','mean'),absmtd=('absmtd','first')).reset_index()
print("\nBASKET (one trade per month, avg of 7 pairs):")
for a,b in ((2003,2009),(2010,2017),(2018,2026),(2023,2026)):
    x=Bk[(Bk.yr>=a)&(Bk.yr<=b)].r
    print(f"  {a}-{b}: months {len(x):3d}  avg {x.mean()*1e4:+.1f} bp  win {100*(x>0).mean():.1f}%  t(by month) {x.mean()/(x.std(ddof=1)/np.sqrt(len(x))):+.2f}")
q=Bk.absmtd.median()
print(f"  big S&P moves (|MTD| > median {q*100:.1f}%): avg {Bk[Bk.absmtd>q].r.mean()*1e4:+.1f} bp | small moves: {Bk[Bk.absmtd<=q].r.mean()*1e4:+.1f} bp")
