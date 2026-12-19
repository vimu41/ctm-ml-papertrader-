//+------------------------------------------------------------------+
//| CTM_Classic4_EA.mq5  -  DEMO ONLY                                 |
//| Fibonacci + Ichimoku + Elliott + Wyckoff combined (CTM-CLASSIC-4) |
//| Same rules as classic4/strategy.py in the repo.                  |
//|                                                                  |
//| TREND MODE (60-bar range >= 8 ATR):                               |
//|  ZigZag(3 x ATR14) pivots A,B,C. C retraces 38.2-78.6% of A->B    |
//|  (Fibonacci), C does not pass A (Elliott rule), close above the   |
//|  Ichimoku cloud and Tenkan > Kijun (mirror for shorts), and the   |
//|  bar closes through B (wave-3 breakout).                          |
//|  SL = C -/+ 0.25 ATR, TP = Hosoda N target C + (B - A), 120 bars. |
//| RANGE MODE (60-bar range < 8 ATR): Wyckoff spring / upthrust,     |
//|  SL beyond the bar extreme, TP = other side of range, 60 bars.    |
//|                                                                  |
//| Backtest (H1, 1 year, 11 Deriv indices, 2,044 trades): +0.01R per |
//| trade = no edge. This EA is a LEARNING / WATCHING tool on demo.   |
//| Refuses to run on a real account.                                 |
//+------------------------------------------------------------------+
#property copyright "CTM paper research"
#property version   "1.00"
#property description "DEMO ONLY: Fib + Ichimoku + Elliott + Wyckoff rules (CTM-CLASSIC-4). Backtest showed no edge - learning tool."
#include <Trade/Trade.mqh>

input string          InpSymbols  = "Boom 300 Index,Boom 500 Index,Boom 1000 Index,Crash 300 Index,Crash 500 Index,Crash 1000 Index,Step Index,Step Index 200,Step Index 300,Step Index 400,Step Index 500";
input ENUM_TIMEFRAMES InpTF       = PERIOD_H1;
input double          InpRiskPct  = 0.25;   // % of balance risked per trade
input long            InpMagic    = 72001;
input bool            InpTrade    = true;   // false = signals on the panel only

CTrade trade;
string syms[]; int nS=0;
datetime lastBar[]; string info[];

double Mid(const double &h[],const double &l[],int i,int n)   // arrays are oldest->newest, window ends at i
{
   double hh=-DBL_MAX, ll=DBL_MAX;
   for(int k=i-n+1;k<=i;k++){ if(h[k]>hh) hh=h[k]; if(l[k]<ll) ll=l[k]; }
   return (hh+ll)/2.0;
}

// returns 0 none, 1 long, -1 short; fills sl,tp,bars,mode for the LAST CLOSED bar
int Evaluate(const string s,double &sl,double &tp,int &maxBars,string &mode,string &why)
{
   MqlRates r[]; ArraySetAsSeries(r,false);
   int n=CopyRates(s,InpTF,1,400,r);               // closed bars only, oldest first
   if(n<200){ why="not enough bars"; return 0; }
   double o[],h[],l[],c[],a[]; ArrayResize(o,n);ArrayResize(h,n);ArrayResize(l,n);ArrayResize(c,n);ArrayResize(a,n);
   for(int i=0;i<n;i++){ o[i]=r[i].open; h[i]=r[i].high; l[i]=r[i].low; c[i]=r[i].close; }
   // ATR14 (simple mean of true range)
   for(int i=0;i<n;i++){ a[i]=0; }
   for(int i=14;i<n;i++){ double sum=0; for(int k=i-13;k<=i;k++){ double pc=c[k-1]; sum+=MathMax(h[k]-l[k],MathMax(MathAbs(h[k]-pc),MathAbs(l[k]-pc))); } a[i]=sum/14.0; }
   // causal ZigZag 3 x ATR
   double pp[]; int pt[]; int np=0; int d=0; double ep=0;
   ArrayResize(pp,n); ArrayResize(pt,n);
   for(int i=14;i<n;i++)
   {
      if(d==0){ ep=h[i]; d=1; continue; }
      if(d==1){ if(h[i]>ep) ep=h[i]; else if(ep-l[i]>=3*a[i]){ pp[np]=ep; pt[np]=1; np++; d=-1; ep=l[i]; } }
      else    { if(l[i]<ep) ep=l[i]; else if(h[i]-ep>=3*a[i]){ pp[np]=ep; pt[np]=-1; np++; d=1; ep=h[i]; } }
   }
   int t=n-1;
   double ten=Mid(h,l,t,9), kij=Mid(h,l,t,26);
   double saP=(Mid(h,l,t-26,9)+Mid(h,l,t-26,26))/2.0, sbP=Mid(h,l,t-26,52);   // cloud for bar t = spans computed 26 bars ago
   double top=MathMax(saP,sbP), bot=MathMin(saP,sbP);
   double rh=-DBL_MAX, rl=DBL_MAX; for(int k=t-60;k<t;k++){ if(h[k]>rh) rh=h[k]; if(l[k]<rl) rl=l[k]; }
   double A=a[t]; if(A<=0){ why="ATR 0"; return 0; }
   double width=(rh-rl)/A;
   string cloud = c[t]>top ? "above cloud" : (c[t]<bot ? "below cloud" : "in cloud");
   why=StringFormat("%s, T%sK, range %.1f ATR",cloud, ten>kij?">":"<", width);
   if(width>=8 && np>=3)
   {
      double pa=pp[np-3], pb=pp[np-2], pc=pp[np-1]; int ta=pt[np-3], tb=pt[np-2], tc=pt[np-1];
      if(ta==-1 && tb==1 && tc==-1)
      {
         double H=pb-pa, rr= H>0 ? (pb-pc)/H : 0;
         why+=StringFormat(", up-swing fib %.0f%%",rr*100);
         if(rr>=0.382 && rr<=0.786 && pc>pa && c[t]>top && ten>kij && c[t]>pb && c[t-1]<=pb)
         { sl=pc-0.25*A; tp=pc+(pb-pa); maxBars=120; mode="trend"; return 1; }
      }
      if(ta==1 && tb==-1 && tc==1)
      {
         double H=pa-pb, rr= H>0 ? (pc-pb)/H : 0;
         why+=StringFormat(", down-swing fib %.0f%%",rr*100);
         if(rr>=0.382 && rr<=0.786 && pc<pa && c[t]<bot && ten<kij && c[t]<pb && c[t-1]>=pb)
         { sl=pc+0.25*A; tp=pc-(pa-pb); maxBars=120; mode="trend"; return -1; }
      }
   }
   else if(width<8)
   {
      if(l[t]<rl && c[t]>rl){ sl=l[t]-0.25*A; tp=rh; maxBars=60; mode="spring"; return 1; }
      if(h[t]>rh && c[t]<rh){ sl=h[t]+0.25*A; tp=rl; maxBars=60; mode="upthrust"; return -1; }
   }
   return 0;
}

bool HasPos(const string s,ulong &ticket)
{
   for(int j=PositionsTotal()-1;j>=0;j--){ ulong tk=PositionGetTicket(j); if(tk>0 && PositionGetInteger(POSITION_MAGIC)==InpMagic && PositionGetString(POSITION_SYMBOL)==s){ ticket=tk; return true; } }
   return false;
}

double LotsFor(const string s,double dist)
{
   double ts=SymbolInfoDouble(s,SYMBOL_TRADE_TICK_SIZE), tv=SymbolInfoDouble(s,SYMBOL_TRADE_TICK_VALUE);
   double step=SymbolInfoDouble(s,SYMBOL_VOLUME_STEP), mn=SymbolInfoDouble(s,SYMBOL_VOLUME_MIN), mx=SymbolInfoDouble(s,SYMBOL_VOLUME_MAX);
   if(ts<=0||tv<=0||step<=0||dist<=0) return 0;
   double risk=AccountInfoDouble(ACCOUNT_BALANCE)*InpRiskPct/100.0, mpl=dist/ts*tv;
   double lots=MathFloor(risk/mpl/step)*step;
   if(lots<mn) lots=(mn*mpl<=3*risk)?mn:0;
   return MathMin(lots,mx);
}

int OnInit()
{
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE)!=ACCOUNT_TRADE_MODE_DEMO)
   { Alert("CTM Classic4 EA is DEMO ONLY. This is not a demo account, so it stopped. Nothing was traded."); return INIT_FAILED; }
   nS=StringSplit(InpSymbols,',',syms); ArrayResize(lastBar,nS); ArrayResize(info,nS);
   for(int i=0;i<nS;i++){ StringTrimLeft(syms[i]); StringTrimRight(syms[i]); lastBar[i]=0;
      info[i]= SymbolSelect(syms[i],true) ? syms[i]+": waiting for bar close" : syms[i]+": SYMBOL NOT FOUND (edit the list)"; }
   trade.SetExpertMagicNumber(InpMagic); trade.SetDeviationInPoints(2000);
   EventSetTimer(15); return INIT_SUCCEEDED;
}
void OnDeinit(const int r){ EventKillTimer(); Comment(""); }
void OnTick(){}

void OnTimer()
{
   for(int i=0;i<nS;i++)
   {
      string s=syms[i]; if(!SymbolInfoInteger(s,SYMBOL_SELECT)) continue;
      // time exit
      ulong tk=0;
      if(HasPos(s,tk))
      {
         datetime ot=(datetime)PositionGetInteger(POSITION_TIME);
         int maxb=(int)StringToInteger(StringSubstr(PositionGetString(POSITION_COMMENT),StringFind(PositionGetString(POSITION_COMMENT),"T")+1));
         if(maxb<=0) maxb=120;
         if(iBarShift(s,InpTF,ot)>=maxb){ trade.PositionClose(tk); Print("Classic4: time exit ",s); }
      }
      datetime b=iTime(s,InpTF,0);
      if(b==lastBar[i]) continue; lastBar[i]=b;          // act once per new bar (signal = last CLOSED bar)
      double sl=0,tp=0; int mb=0; string mode="",why="";
      int sig=Evaluate(s,sl,tp,mb,mode,why);
      info[i]=StringFormat("%-18s %s",s,why);
      if(sig==0) continue;
      info[i]+=StringFormat("  >>> %s %s SL %.2f TP %.2f",sig>0?"BUY":"SELL",mode,sl,tp);
      if(!InpTrade || HasPos(s,tk)) continue;
      double px= sig>0 ? SymbolInfoDouble(s,SYMBOL_ASK) : SymbolInfoDouble(s,SYMBOL_BID);
      if((sig>0 && (tp<=px||sl>=px)) || (sig<0 && (tp>=px||sl<=px))) { info[i]+=" (price already past level - skipped)"; continue; }
      double lots=LotsFor(s,MathAbs(px-sl)); if(lots<=0){ info[i]+=" (min lot too big - skipped)"; continue; }
      int dg=(int)SymbolInfoInteger(s,SYMBOL_DIGITS);
      string cm=StringFormat("C4 %s T%d",mode,mb);
      bool ok= sig>0 ? trade.Buy(lots,s,0,NormalizeDouble(sl,dg),NormalizeDouble(tp,dg),cm)
                     : trade.Sell(lots,s,0,NormalizeDouble(sl,dg),NormalizeDouble(tp,dg),cm);
      Print("Classic4: ",ok?"opened ":"open failed ",s," ",sig>0?"BUY":"SELL"," ",lots," lots ",mode," retcode ",trade.ResultRetcode());
   }
   string p="CTM-CLASSIC-4 (DEMO ONLY) - Fib + Ichimoku + Elliott + Wyckoff | backtest: no edge, learning tool\n";
   for(int i=0;i<nS;i++) p+=info[i]+"\n";
   Comment(p);
}
//+------------------------------------------------------------------+
