//+------------------------------------------------------------------+
//| BC_D1_Drift_EA.mq5  —  DEMO ONLY                                  |
//| Same rule as the paper bot bc_d1 (CTM research, Dec 7 2026):     |
//|   SELL every Boom index, BUY every Crash index, all the time.    |
//|   Size = % of balance as notional per index, checked once a day. |
//| No stop-loss / take-profit (that is the tested rule).            |
//| Refuses to run on a REAL account.                                |
//| Research status: no proven edge (Deriv states zero expected      |
//| value). This EA is for learning MT5 and checking real demo       |
//| costs (spread, swap, fills) against the paper bot.               |
//+------------------------------------------------------------------+
#property copyright "CTM paper research"
#property version   "1.00"
#property description "DEMO ONLY: Boom/Crash D1 drift experiment (sell Boom, buy Crash)."
#include <Trade/Trade.mqh>

input string InpSymbols     = "Boom 500 Index,Crash 500 Index,Boom 1000 Index,Crash 1000 Index"; // symbols, comma separated (exact Market Watch names)
input double InpAllocPct    = 0;      // % of balance per index as notional (0 = equal split: 100 / number of symbols)
input bool   InpAllowMinLot = true;   // if the target is below the broker minimum lot, trade the minimum lot (else skip)
input double InpResizeBand  = 0.25;   // resize only if the lot differs from target by more than this fraction
input long   InpMagic       = 70712;  // magic number for this EA's positions

CTrade   trade;
string   syms[];
datetime lastDay[];
double   startBal = 0;
string   LOGFILE  = "bc_d1_ea_log.csv";

int OnInit()
{
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO)
   {
      Alert("BC D1 EA is DEMO ONLY. This is not a demo account, so the EA stopped. Nothing was traded.");
      return(INIT_FAILED);
   }
   int n = StringSplit(InpSymbols, ',', syms);
   if(n <= 0) { Alert("BC D1 EA: no symbols in the input list."); return(INIT_FAILED); }
   ArrayResize(lastDay, n);
   ArrayInitialize(lastDay, 0);
   for(int i = 0; i < n; i++)
   {
      StringTrimLeft(syms[i]);
      StringTrimRight(syms[i]);
      if(!SymbolSelect(syms[i], true)) Print("BC D1 EA: symbol not found in Market Watch: ", syms[i]);
   }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(1000);
   string gv = "BCD1_START_" + IntegerToString(InpMagic);
   if(!GlobalVariableCheck(gv)) GlobalVariableSet(gv, AccountInfoDouble(ACCOUNT_BALANCE));
   startBal = GlobalVariableGet(gv);
   EventSetTimer(60);
   Work();
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); Comment(""); }
void OnTimer() { Work(); }
void OnTick()  { }

int Drift(const string s)
{
   string u = s;
   StringToUpper(u);
   if(StringFind(u, "BOOM") >= 0)  return(-1);   // Boom drifts down  -> SELL
   if(StringFind(u, "CRASH") >= 0) return(+1);   // Crash drifts up   -> BUY
   return(0);
}

bool FindPos(const string s, ulong &ticket, double &vol, long &type, double &pnl)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == s && PositionGetInteger(POSITION_MAGIC) == InpMagic)
      {
         ticket = t;
         vol    = PositionGetDouble(POSITION_VOLUME);
         type   = PositionGetInteger(POSITION_TYPE);
         pnl    = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
         return(true);
      }
   }
   return(false);
}

double TargetLots(const string s, const int n)
{
   double pct      = (InpAllocPct > 0) ? InpAllocPct : 100.0 / n;
   double notional = AccountInfoDouble(ACCOUNT_BALANCE) * pct / 100.0;
   double price    = SymbolInfoDouble(s, SYMBOL_BID);
   double cs       = SymbolInfoDouble(s, SYMBOL_TRADE_CONTRACT_SIZE);
   double step     = SymbolInfoDouble(s, SYMBOL_VOLUME_STEP);
   double mn       = SymbolInfoDouble(s, SYMBOL_VOLUME_MIN);
   double mx       = SymbolInfoDouble(s, SYMBOL_VOLUME_MAX);
   if(price <= 0 || cs <= 0 || step <= 0) return(0);
   double lots = MathFloor(notional / (price * cs) / step) * step;
   if(lots < mn) lots = InpAllowMinLot ? mn : 0;
   if(lots > mx) lots = mx;
   return(NormalizeDouble(lots, 2));
}

void Log(const string s, const string action, const double lots, const double pnl)
{
   int h = FileOpen(LOGFILE, FILE_READ | FILE_WRITE | FILE_CSV | FILE_ANSI, ',');
   if(h == INVALID_HANDLE) return;
   if(FileSize(h) == 0) FileWrite(h, "time", "symbol", "action", "lots", "bid", "pos_pnl_incl_swap", "balance", "equity");
   FileSeek(h, 0, SEEK_END);
   FileWrite(h, TimeToString(TimeCurrent(), TIME_DATE | TIME_MINUTES), s, action, DoubleToString(lots, 2),
             DoubleToString(SymbolInfoDouble(s, SYMBOL_BID), 3), DoubleToString(pnl, 2),
             DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2), DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY), 2));
   FileClose(h);
}

void Work()
{
   int    n     = ArraySize(syms);
   double total = 0;
   string panel = "BC D1 drift EA  (DEMO ONLY)  -  sell Boom / buy Crash, checked once a day\n";
   for(int i = 0; i < n; i++)
   {
      string s = syms[i];
      int    d = Drift(s);
      if(d == 0) { panel += s + ": not a Boom/Crash symbol, ignored\n"; continue; }
      datetime day = iTime(s, PERIOD_D1, 0);
      ulong tk = 0; double vol = 0, pnl = 0; long typ = -1;
      bool has = FindPos(s, tk, vol, typ, pnl);

      if(day != 0 && day != lastDay[i])                   // once per new daily bar (and at start)
      {
         if(has) Log(s, "DAILY", vol, pnl);
         double lots = TargetLots(s, n);
         bool wrongSide = has && ((d < 0 && typ != POSITION_TYPE_SELL) || (d > 0 && typ != POSITION_TYPE_BUY));
         bool resize    = has && lots > 0 && MathAbs(vol - lots) / lots > InpResizeBand;
         if(wrongSide || resize)
         {
            if(trade.PositionClose(tk)) { Log(s, wrongSide ? "CLOSE_WRONG_SIDE" : "CLOSE_FOR_RESIZE", vol, pnl); has = false; }
         }
         bool done = true;
         if(lots == 0)
            Log(s, "SKIP_BELOW_MIN_LOT", 0, 0);
         else if(!has)
         {
            bool ok = (d < 0) ? trade.Sell(lots, s, 0, 0, 0, "BC D1 drift") : trade.Buy(lots, s, 0, 0, 0, "BC D1 drift");
            Log(s, ok ? "OPEN" : "OPEN_FAIL_" + IntegerToString((int)trade.ResultRetcode()), lots, 0);
            done = ok;
         }
         if(done) lastDay[i] = day;                         // a failed open is retried on the next timer
         has = FindPos(s, tk, vol, typ, pnl);
      }
      if(has)
      {
         total += pnl;
         panel += StringFormat("%-18s %s %.2f lots   P&L incl. swap: %+.2f\n", s, (typ == POSITION_TYPE_SELL ? "SELL" : "BUY "), vol, pnl);
      }
      else panel += StringFormat("%-18s no position\n", s);
   }
   double bal = AccountInfoDouble(ACCOUNT_BALANCE), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   panel += StringFormat("\nOpen P&L: %+.2f   Balance: %.2f   Equity: %.2f   Since EA start: %+.2f (%+.2f%%)\n",
                         total, bal, eq, eq - startBal, startBal > 0 ? (eq / startBal - 1) * 100 : 0);
   panel += "Log file: MQL5/Files/" + LOGFILE + "   |   Research check at day 90 (paper bot t-score > +2), else stop.";
   Comment(panel);
}
//+------------------------------------------------------------------+
