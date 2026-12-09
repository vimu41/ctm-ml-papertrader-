//+------------------------------------------------------------------+
//| BC_HDS01_EA.mq5  —  DEMO ONLY                                     |
//| CTM-HDS-01 Hybrid Drift-Spike (owner's Boom/Crash method,         |
//| specified with ChatGPT + Gemini, 9 Dec 2026).                    |
//|                                                                  |
//| Job A  DRIFT (Boom SELL / Crash BUY):                            |
//|   H4 EMA20<EMA50 and EMA50 falling (Crash: mirror)               |
//|   H1 lower swing high + lower swing low (Crash: higher/higher)   |
//|   M15 pullback above EMA20, then close below EMA20 and prev low  |
//|   SL 1.5 x ATR14(H1), TP 3 x ATR14(H1), max 24 h, 4 h cooldown   |
//|   Lot from risk: InpRiskPct of equity at the SL                  |
//| Job B  SPIKE legs (Boom BUY / Crash SELL), only while drift is   |
//|   in profit: M1 candle touches a causal H1/H4 swing line         |
//|   (within 0.5 x ATR14(M1)) and closes on the drift side.         |
//|   Same lot (NO martingale), max 3 legs per basket, one at a time |
//|   TP +3 x ATR(M1), SL -1 x ATR(M1), max 15 min.                  |
//| Breakeven shield: after spike losses, drift SL is tightened so   |
//|   the drift profit at the SL covers them; if not possible, close |
//|   the whole basket.                                              |
//| Guards on this EA's OWN P&L: daily loss stop, drawdown stop.     |
//| Refuses to run on a REAL account.                                |
//| Research status: the backtest of this exact rule set (45 days of |
//| M1) did NOT beat random spike timing. This EA is a forward demo  |
//| test only.                                                       |
//+------------------------------------------------------------------+
#property copyright "CTM paper research"
#property version   "1.00"
#property description "DEMO ONLY: CTM-HDS-01 hybrid drift + spike experiment for Boom/Crash."
#include <Trade/Trade.mqh>

input string InpSymbols      = "Boom 500 Index,Crash 500 Index,Boom 1000 Index,Crash 1000 Index"; // symbols (exact Market Watch names)
input double InpRiskPct      = 0.25;   // drift trade risk at SL, % of equity
input double InpMinLotMaxRiskMult = 3.0; // if the broker minimum lot risks more than this x target, skip the trade
input int    InpMaxBaskets   = 2;      // max baskets open at the same time (account)
input int    InpMaxLegs      = 3;      // max spike legs per basket
input double InpDailyLossPct = 0.5;    // stop for the day if equity falls this % below the day's start
input double InpMaxDDPct     = 2.0;    // stop the EA if equity falls this % below its peak
input long   InpMagic        = 70801;  // magic number (different from the drift-only EA)

CTrade trade;
string syms[];
int    nS = 0;
int    hE20[], hE50[], hE15[], hA1[], hAm[];
bool   active[];
ulong  driftT[], legT[];
double driftE[], driftLots[], spikePnl[];
int    legs[];
datetime driftOpen[], legOpen[], coolUntil[], lastM1[], lastM15[];
double dayStartEq = 0, peakEq = 0;
int    dayOfYear = -1;
bool   halted = false;
string LOGFILE = "bc_hds01_log.csv";

//------------------------------------------------------------------
int Dir(const string s)
{
   string u = s; StringToUpper(u);
   if(StringFind(u, "BOOM") >= 0)  return(-1);   // drift down -> SELL
   if(StringFind(u, "CRASH") >= 0) return(+1);   // drift up   -> BUY
   return(0);
}

void Log(const string s, const string action, const double lots, const double price, const double pnl)
{
   int h = FileOpen(LOGFILE, FILE_READ | FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
   if(h == INVALID_HANDLE) return;
   if(FileSize(h) == 0) FileWrite(h, "time", "symbol", "action", "lots", "price", "pnl", "balance", "equity");
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent(), TIME_DATE | TIME_SECONDS), s, action, DoubleToString(lots, 2),
             DoubleToString(price, 3), DoubleToString(pnl, 2),
             DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2), DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2));
   FileClose(h);
}

double Buf(const int handle, const int shift)
{
   double b[];
   if(CopyBuffer(handle, 0, shift, 1, b) != 1) return(EMPTY_VALUE);
   return(b[0]);
}

bool PosOpen(const ulong ticket)
{
   if(ticket == 0) return(false);
   return(PositionSelectByTicket(ticket));
}

double ClosedProfit(const ulong posId)
{
   double p = 0;
   if(!HistorySelectByPosition(posId)) return(0);
   for(int k = 0; k < HistoryDealsTotal(); k++)
   {
      ulong dl = HistoryDealGetTicket(k);
      p += HistoryDealGetDouble(dl, DEAL_PROFIT) + HistoryDealGetDouble(dl, DEAL_SWAP) + HistoryDealGetDouble(dl, DEAL_COMMISSION);
   }
   return(p);
}

ulong LastPositionTicket(const string s, const string comment)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == s && PositionGetInteger(POSITION_MAGIC) == InpMagic &&
         PositionGetString(POSITION_COMMENT) == comment) return(t);
   }
   return(0);
}

double NormLots(const string s, double lots)
{
   double step = SymbolInfoDouble(s, SYMBOL_VOLUME_STEP), mn = SymbolInfoDouble(s, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(s, SYMBOL_VOLUME_MAX);
   if(step <= 0) return(0);
   lots = MathFloor(lots / step) * step;
   if(lots > mx) lots = mx;
   if(lots < mn) return(-mn);            // negative = below minimum (caller decides)
   return(NormalizeDouble(lots, 2));
}

double MoneyPerLot(const string s, const double dist)
{
   double ts = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_SIZE), tv = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_VALUE);
   if(ts <= 0) return(0);
   return(dist / ts * tv);
}

// last two confirmed swing highs / lows (k = 3) on closed bars of tf; returns false if not found
bool Swings(const string s, ENUM_TIMEFRAMES tf, const bool lows, double &last, double &prev)
{
   double v[];
   ArraySetAsSeries(v, true);
   int got = lows ? CopyLow(s, tf, 1, 150, v) : CopyHigh(s, tf, 1, 150, v);
   if(got < 20) return(false);
   int found = 0;
   for(int i = 3; i < got - 3 && found < 2; i++)
   {
      bool ok = true;
      for(int j = i - 3; j <= i + 3; j++)
      {
         if(j == i) continue;
         if(lows && v[j] < v[i]) { ok = false; break; }
         if(!lows && v[j] > v[i]) { ok = false; break; }
      }
      if(ok) { if(found == 0) last = v[i]; else prev = v[i]; found++; }
   }
   return(found == 2);
}

// is the last closed M1 candle touching a causal H1/H4 swing line (support for Boom, resistance for Crash)?
bool NearLine(const string s, const int d, const double atrM1)
{
   double px = (d < 0) ? iLow(s, PERIOD_M1, 1) : iHigh(s, PERIOD_M1, 1);
   double cl = iClose(s, PERIOD_M1, 1);
   ENUM_TIMEFRAMES tfs[2] = {PERIOD_H1, PERIOD_H4};
   for(int t = 0; t < 2; t++)
   {
      double v[];
      ArraySetAsSeries(v, true);
      int got = (d < 0) ? CopyLow(s, tfs[t], 1, 120, v) : CopyHigh(s, tfs[t], 1, 120, v);
      for(int i = 3; i < got - 3; i++)
      {
         bool ok = true;
         for(int j = i - 3; j <= i + 3; j++)
         {
            if(j == i) continue;
            if(d < 0 && v[j] < v[i]) { ok = false; break; }
            if(d > 0 && v[j] > v[i]) { ok = false; break; }
         }
         if(!ok) continue;
         bool driftSide = (d < 0) ? (cl > v[i]) : (cl < v[i]);
         if(MathAbs(px - v[i]) <= 0.5 * atrM1 && driftSide) return(true);
      }
   }
   return(false);
}

bool DriftSignal(const int k)
{
   string s = syms[k]; int d = Dir(s);
   double e20a = Buf(hE20[k], 1), e50a = Buf(hE50[k], 1), e50b = Buf(hE50[k], 2);
   if(e20a == EMPTY_VALUE || e50a == EMPTY_VALUE || e50b == EMPTY_VALUE) return(false);
   bool h4 = (d < 0) ? (e20a < e50a && e50a < e50b) : (e20a > e50a && e50a > e50b);
   if(!h4) return(false);
   double sh1, sh2, sl1, sl2;
   if(!Swings(s, PERIOD_H1, false, sh1, sh2) || !Swings(s, PERIOD_H1, true, sl1, sl2)) return(false);
   bool h1 = (d < 0) ? (sh1 < sh2 && sl1 < sl2) : (sh1 > sh2 && sl1 > sl2);
   if(!h1) return(false);
   double ea = Buf(hE15[k], 1), eb = Buf(hE15[k], 2);
   if(ea == EMPTY_VALUE || eb == EMPTY_VALUE) return(false);
   double c1 = iClose(s, PERIOD_M15, 1), h2 = iHigh(s, PERIOD_M15, 2), l2 = iLow(s, PERIOD_M15, 2);
   if(d < 0) return(h2 > eb && c1 < ea && c1 < l2);
   return(l2 < eb && c1 > ea && c1 > h2);
}

void CloseBasket(const int k, const string why)
{
   string s = syms[k];
   if(PosOpen(legT[k]))   { double p = PositionGetDouble(POSITION_PROFIT); trade.PositionClose(legT[k]);   Log(s, "LEG_CLOSE_" + why, 0, SymbolInfoDouble(s, SYMBOL_BID), p); }
   if(PosOpen(driftT[k])) { double p = PositionGetDouble(POSITION_PROFIT); trade.PositionClose(driftT[k]); Log(s, "DRIFT_CLOSE_" + why, 0, SymbolInfoDouble(s, SYMBOL_BID), p); }
   active[k] = false; legT[k] = 0; driftT[k] = 0; legs[k] = 0; spikePnl[k] = 0;
   coolUntil[k] = TimeCurrent() + 4 * 3600;
}

// this EA's own result (so the drift-only EA or manual trades on the same account do not trigger the guards)
double OwnClosed(const datetime from)
{
   double p = 0;
   if(!HistorySelect(from, TimeCurrent() + 60)) return(0);
   for(int k = 0; k < HistoryDealsTotal(); k++)
   {
      ulong dl = HistoryDealGetTicket(k);
      if(HistoryDealGetInteger(dl, DEAL_MAGIC) != InpMagic) continue;
      p += HistoryDealGetDouble(dl, DEAL_PROFIT) + HistoryDealGetDouble(dl, DEAL_SWAP) + HistoryDealGetDouble(dl, DEAL_COMMISSION);
   }
   return(p);
}
double OwnOpen()
{
   double p = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      p += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
   }
   return(p);
}
datetime startTime = 0; double startEq = 0;

int ActiveBaskets() { int c = 0; for(int k = 0; k < nS; k++) if(active[k]) c++; return(c); }

//------------------------------------------------------------------
int OnInit()
{
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO)
   {
      Alert("HDS-01 EA is DEMO ONLY. This is not a demo account, so the EA stopped. Nothing was traded.");
      return(INIT_FAILED);
   }
   nS = StringSplit(InpSymbols, ',', syms);
   if(nS <= 0) return(INIT_FAILED);
   ArrayResize(hE20, nS); ArrayResize(hE50, nS); ArrayResize(hE15, nS); ArrayResize(hA1, nS); ArrayResize(hAm, nS);
   ArrayResize(active, nS); ArrayResize(driftT, nS); ArrayResize(legT, nS); ArrayResize(driftE, nS); ArrayResize(driftLots, nS);
   ArrayResize(spikePnl, nS); ArrayResize(legs, nS); ArrayResize(driftOpen, nS); ArrayResize(legOpen, nS);
   ArrayResize(coolUntil, nS); ArrayResize(lastM1, nS); ArrayResize(lastM15, nS);
   for(int k = 0; k < nS; k++)
   {
      StringTrimLeft(syms[k]); StringTrimRight(syms[k]);
      if(!SymbolSelect(syms[k], true)) Print("HDS-01: symbol not found: ", syms[k]);
      hE20[k] = iMA(syms[k], PERIOD_H4, 20, 0, MODE_EMA, PRICE_CLOSE);
      hE50[k] = iMA(syms[k], PERIOD_H4, 50, 0, MODE_EMA, PRICE_CLOSE);
      hE15[k] = iMA(syms[k], PERIOD_M15, 20, 0, MODE_EMA, PRICE_CLOSE);
      hA1[k]  = iATR(syms[k], PERIOD_H1, 14);
      hAm[k]  = iATR(syms[k], PERIOD_M1, 14);
      active[k] = false; driftT[k] = 0; legT[k] = 0; legs[k] = 0; spikePnl[k] = 0;
      coolUntil[k] = 0; lastM1[k] = 0; lastM15[k] = 0;
      // re-attach to a basket left open by a previous run
      ulong t = LastPositionTicket(syms[k], "HDS drift");
      if(t > 0 && PositionSelectByTicket(t))
      {
         active[k] = true; driftT[k] = t; driftE[k] = PositionGetDouble(POSITION_PRICE_OPEN);
         driftLots[k] = PositionGetDouble(POSITION_VOLUME); driftOpen[k] = (datetime)PositionGetInteger(POSITION_TIME);
         legT[k] = LastPositionTicket(syms[k], "HDS spike");
         if(legT[k] > 0 && PositionSelectByTicket(legT[k])) legOpen[k] = (datetime)PositionGetInteger(POSITION_TIME);
      }
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(1000);
   string g1 = "HDS01_START_T_" + IntegerToString(InpMagic), g2 = "HDS01_START_EQ_" + IntegerToString(InpMagic), gv = "HDS01_PEAK_" + IntegerToString(InpMagic);
   if(!GlobalVariableCheck(g1)) { GlobalVariableSet(g1, (double)TimeCurrent()); GlobalVariableSet(g2, AccountInfoDouble(ACCOUNT_BALANCE)); }
   startTime = (datetime)GlobalVariableGet(g1); startEq = GlobalVariableGet(g2);
   peakEq = GlobalVariableCheck(gv) ? GlobalVariableGet(gv) : startEq;
   EventSetTimer(5);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); Comment(""); }
void OnTick() { }

void OnTimer()
{
   double eq = startEq + OwnClosed(startTime) + OwnOpen();          // this EA's own equity line
   MqlDateTime now; TimeToStruct(TimeCurrent(), now);
   if(now.day_of_year != dayOfYear) { dayOfYear = now.day_of_year; dayStartEq = eq; }
   if(eq > peakEq) { peakEq = eq; GlobalVariableSet("HDS01_PEAK_" + IntegerToString(InpMagic), peakEq); }
   bool dayStop = eq < dayStartEq * (1 - InpDailyLossPct / 100.0);
   if(eq < peakEq * (1 - InpMaxDDPct / 100.0) && !halted)
   {
      halted = true;
      for(int k = 0; k < nS; k++) if(active[k]) CloseBasket(k, "MAX_DD");
      Log("ALL", "HALT_MAX_DRAWDOWN", 0, 0, eq - peakEq);
   }
   if(dayStop) for(int k = 0; k < nS; k++) if(active[k]) CloseBasket(k, "DAILY_STOP");

   string panel = StringFormat("CTM-HDS-01 (DEMO ONLY)  own equity %.2f  peak %.2f  day start %.2f%s%s\n", eq, peakEq, dayStartEq,
                               dayStop ? "  [DAILY STOP]" : "", halted ? "  [HALTED: max drawdown]" : "");
   for(int k = 0; k < nS; k++)
   {
      string s = syms[k]; int d = Dir(s);
      if(d == 0) continue;
      double bid = SymbolInfoDouble(s, SYMBOL_BID), ask = SymbolInfoDouble(s, SYMBOL_ASK);
      datetime m1 = iTime(s, PERIOD_M1, 0), m15 = iTime(s, PERIOD_M15, 0);
      bool newM1 = (m1 != 0 && m1 != lastM1[k]); if(newM1) lastM1[k] = m1;
      bool newM15 = (m15 != 0 && m15 != lastM15[k]); if(newM15) lastM15[k] = m15;

      if(active[k])
      {
         // drift closed by the server (SL / TP)?
         if(!PosOpen(driftT[k]))
         {
            double p = ClosedProfit(driftT[k]);
            Log(s, "DRIFT_CLOSED_BY_SL_TP", driftLots[k], bid, p);
            CloseBasket(k, "WITH_DRIFT");
         }
         else if(TimeCurrent() - driftOpen[k] >= 24 * 3600) CloseBasket(k, "24H");
      }
      if(active[k])
      {
         // spike leg finished?
         if(legT[k] > 0 && !PosOpen(legT[k]))
         {
            double p = ClosedProfit(legT[k]);
            spikePnl[k] += p; Log(s, "LEG_CLOSED", driftLots[k], bid, p); legT[k] = 0;
         }
         else if(legT[k] > 0 && TimeCurrent() - legOpen[k] >= 15 * 60)
         {
            double p = PositionGetDouble(POSITION_PROFIT);
            trade.PositionClose(legT[k]); spikePnl[k] += p; Log(s, "LEG_TIME_EXIT", driftLots[k], bid, p); legT[k] = 0;
         }
         // breakeven shield
         if(legT[k] == 0 && spikePnl[k] < 0 && PositionSelectByTicket(driftT[k]))
         {
            double mpl = MoneyPerLot(s, 1.0) * driftLots[k];              // money per 1.0 price unit
            if(mpl > 0)
            {
               double spr = ask - bid;
               double need = -spikePnl[k] / mpl + 2 * spr;                  // price distance the drift must keep
               double shield = driftE[k] + d * need;                        // Boom: entry - need
               double cur = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
               bool possible = (d < 0) ? (shield > ask + spr) : (shield < bid - spr);
               if(!possible) CloseBasket(k, "SHIELD_BREAKEVEN");
               else if((d < 0 && shield < cur) || (d > 0 && shield > cur))
               {
                  if(trade.PositionModify(driftT[k], NormalizeDouble(shield, (int)SymbolInfoInteger(s, SYMBOL_DIGITS)), tp))
                     Log(s, "SHIELD_SL_MOVED", driftLots[k], shield, spikePnl[k]);
               }
            }
         }
         // new spike leg on a new M1 bar
         if(active[k] && newM1 && legT[k] == 0 && legs[k] < InpMaxLegs && PositionSelectByTicket(driftT[k]) &&
            PositionGetDouble(POSITION_PROFIT) > 0 && !dayStop && !halted)
         {
            double am = Buf(hAm[k], 1);
            if(am != EMPTY_VALUE && am > 0 && NearLine(s, d, am))
            {
               bool ok; int dg = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
               if(d < 0) ok = trade.Buy(driftLots[k], s, 0, NormalizeDouble(ask - am, dg), NormalizeDouble(ask + 3 * am, dg), "HDS spike");
               else      ok = trade.Sell(driftLots[k], s, 0, NormalizeDouble(bid + am, dg), NormalizeDouble(bid - 3 * am, dg), "HDS spike");
               if(ok) { legT[k] = LastPositionTicket(s, "HDS spike"); legOpen[k] = TimeCurrent(); legs[k]++; Log(s, "LEG_OPEN", driftLots[k], d < 0 ? ask : bid, 0); }
               else Log(s, "LEG_OPEN_FAIL_" + IntegerToString((int)trade.ResultRetcode()), driftLots[k], 0, 0);
            }
         }
      }
      else if(newM15 && !dayStop && !halted && TimeCurrent() >= coolUntil[k] && ActiveBaskets() < InpMaxBaskets && DriftSignal(k))
      {
         double a1 = Buf(hA1[k], 1);
         if(a1 != EMPTY_VALUE && a1 > 0)
         {
            double dist = 1.5 * a1, mpl = MoneyPerLot(s, dist);
            double risk = eq * InpRiskPct / 100.0;
            double lots = (mpl > 0) ? NormLots(s, risk / mpl) : 0;
            if(lots < 0 && -lots * mpl <= risk * InpMinLotMaxRiskMult) lots = -lots;   // minimum lot still acceptable
            if(lots > 0)
            {
               int dg = (int)SymbolInfoInteger(s, SYMBOL_DIGITS); bool ok;
               if(d < 0) ok = trade.Sell(lots, s, 0, NormalizeDouble(bid + dist, dg), NormalizeDouble(bid - 2 * dist, dg), "HDS drift");
               else      ok = trade.Buy(lots, s, 0, NormalizeDouble(ask - dist, dg), NormalizeDouble(ask + 2 * dist, dg), "HDS drift");
               if(ok)
               {
                  driftT[k] = LastPositionTicket(s, "HDS drift");
                  if(PositionSelectByTicket(driftT[k])) driftE[k] = PositionGetDouble(POSITION_PRICE_OPEN);
                  active[k] = true; driftLots[k] = lots; driftOpen[k] = TimeCurrent(); legs[k] = 0; spikePnl[k] = 0; legT[k] = 0;
                  Log(s, "DRIFT_OPEN", lots, d < 0 ? bid : ask, 0);
               }
               else Log(s, "DRIFT_OPEN_FAIL_" + IntegerToString((int)trade.ResultRetcode()), lots, 0, 0);
            }
            else Log(s, "SKIP_LOT_TOO_BIG_FOR_RISK", 0, 0, 0);
         }
      }
      // panel line
      if(active[k] && PositionSelectByTicket(driftT[k]))
         panel += StringFormat("%-16s %s %.2f  drift P&L %+.2f  legs %d/%d  spike P&L %+.2f%s\n", s, d < 0 ? "SELL" : "BUY ",
                               driftLots[k], PositionGetDouble(POSITION_PROFIT), legs[k], InpMaxLegs, spikePnl[k], legT[k] > 0 ? "  [leg open]" : "");
      else
         panel += StringFormat("%-16s waiting for drift signal%s\n", s, TimeCurrent() < coolUntil[k] ? " (cooldown)" : "");
   }
   panel += "Log: MQL5/Files/" + LOGFILE + "  |  Backtest did not beat random spike timing - forward demo test only.";
   Comment(panel);
}
//+------------------------------------------------------------------+
