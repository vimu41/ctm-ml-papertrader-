//+------------------------------------------------------------------+
//| CTM_Mirror_EA.mq5  —  DEMO ONLY                                   |
//| Mirrors the GitHub paper bots onto the MT5 demo account so the   |
//| owner can SEE and supervise every trade in MT5.                  |
//|                                                                  |
//| Every InpPollSec seconds it downloads each bot's state.json from |
//| the public repo (raw.githubusercontent.com) and:                 |
//|  - opens a demo position for each new paper trade, same side,    |
//|    same SL and TP prices, lot size from the paper risk in USD;   |
//|  - closes the demo position when the paper trade is gone.        |
//| It never invents trades. If a download fails it does nothing.    |
//|                                                                  |
//| Bots mirrored: Forex v3, v2, v3-50, v3-50 Meta, Deriv CV 01.     |
//| (Boom/Crash drift has its own EA; trend bots hold daily weights  |
//|  and are not mirrored.)                                          |
//|                                                                  |
//| SETUP: Tools > Options > Expert Advisors > tick "Allow WebRequest|
//| for listed URL" and add  https://raw.githubusercontent.com       |
//| Refuses to run on a REAL account.                                |
//+------------------------------------------------------------------+
#property copyright "CTM paper research"
#property version   "1.00"
#property description "DEMO ONLY: shows the GitHub paper bots' trades as demo positions in MT5."
#include <Trade/Trade.mqh>

input string InpBase     = "https://raw.githubusercontent.com/vimu41/ctm-ml-papertrader-/main/"; // repo raw base URL
input string InpBots     = "v3=data,v2=fx_v2/data,v350=fx_v3_50/data,meta=fx_v3_50_meta/data,cv01=deriv/data"; // tag=folder list
input double InpRiskScale = 1.0;   // 1.0 = same USD risk as the paper trade
input int    InpPollSec  = 60;     // how often to check GitHub (seconds)
input long   InpMagicBase = 71000; // magic = base + bot number (71001 = first bot ...)

CTrade trade;
string tags[], paths[];
int    nB = 0;
string statusLine[];
datetime lastPoll = 0;

//------------------------------------------------------------------
string MapSymbol(const string s)
{
   // Deriv API names -> Deriv MT5 names
   if(StringSubstr(s, 0, 2) == "R_")
      return("Volatility " + StringSubstr(s, 2) + " Index");
   if(StringSubstr(s, 0, 3) == "1HZ" && StringSubstr(s, StringLen(s) - 1) == "V")
      return("Volatility " + StringSubstr(s, 3, StringLen(s) - 4) + " (1s) Index");
   return(s);                                         // forex / metals: same name
}

int MatchBrace(const string t, const int open)
{
   int depth = 0;
   for(int i = open; i < StringLen(t); i++)
   {
      ushort c = StringGetCharacter(t, i);
      if(c == '{') depth++;
      else if(c == '}') { depth--; if(depth == 0) return(i); }
   }
   return(-1);
}

double GetNum(const string obj, const string key)
{
   int p = StringFind(obj, "\"" + key + "\"");
   if(p < 0) return(EMPTY_VALUE);
   p = StringFind(obj, ":", p);
   if(p < 0) return(EMPTY_VALUE);
   int e = p + 1;
   while(e < StringLen(obj))
   {
      ushort c = StringGetCharacter(obj, e);
      if(c == ',' || c == '}' || c == '\n') break;
      e++;
   }
   string v = StringSubstr(obj, p + 1, e - p - 1);
   StringTrimLeft(v); StringTrimRight(v);
   return(StringToDouble(v));
}

string GetStr(const string obj, const string key)
{
   int p = StringFind(obj, "\"" + key + "\"");
   if(p < 0) return("");
   p = StringFind(obj, ":", p);
   int q1 = StringFind(obj, "\"", p + 1);
   int q2 = StringFind(obj, "\"", q1 + 1);
   if(q1 < 0 || q2 < 0) return("");
   return(StringSubstr(obj, q1 + 1, q2 - q1 - 1));
}

bool Fetch(const string url, string &body)
{
   char data[], res[]; string hdr;
   ResetLastError();
   int code = WebRequest("GET", url, "", 15000, data, res, hdr);
   if(code != 200) { body = "HTTP " + IntegerToString(code) + " err " + IntegerToString(GetLastError()); return(false); }
   body = CharArrayToString(res, 0, WHOLE_ARRAY, CP_UTF8);
   return(true);
}

double MoneyPerLot(const string s, const double dist)
{
   double ts = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_SIZE), tv = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_VALUE);
   if(ts <= 0) return(0);
   return(dist / ts * tv);
}

double Lots(const string s, const double risk, const double dist)
{
   double mpl = MoneyPerLot(s, dist);
   double step = SymbolInfoDouble(s, SYMBOL_VOLUME_STEP), mn = SymbolInfoDouble(s, SYMBOL_VOLUME_MIN), mx = SymbolInfoDouble(s, SYMBOL_VOLUME_MAX);
   if(mpl <= 0 || step <= 0) return(0);
   double lots = MathFloor(risk / mpl / step) * step;
   if(lots < mn) lots = (mn * mpl <= 3 * risk) ? mn : 0;   // minimum lot only if it risks at most 3x the paper risk
   if(lots > mx) lots = mx;
   return(NormalizeDouble(lots, 2));
}

// one bot: make the demo positions match the paper 'open' trades
void SyncBot(const int b)
{
   string body;
   string url = InpBase + paths[b] + "/state.json";
   if(!Fetch(url, body)) { statusLine[b] = tags[b] + ": download failed (" + body + ") - nothing changed"; return; }
   int p = StringFind(body, "\"open\"");
   if(p < 0) { statusLine[b] = tags[b] + ": no 'open' block - nothing changed"; return; }
   int o = StringFind(body, "{", p);
   int c = MatchBrace(body, o);
   if(o < 0 || c < 0) { statusLine[b] = tags[b] + ": bad JSON - nothing changed"; return; }
   string open = StringSubstr(body, o + 1, c - o - 1);
   long magic = InpMagicBase + b + 1;

   // collect wanted keys "tag SYMBOL signal_t"
   string wanted[]; int nw = 0;
   int i = 0;
   while(true)
   {
      int k1 = StringFind(open, "\"", i); if(k1 < 0) break;
      int k2 = StringFind(open, "\"", k1 + 1); if(k2 < 0) break;
      string psym = StringSubstr(open, k1 + 1, k2 - k1 - 1);
      int ob = StringFind(open, "{", k2); if(ob < 0) break;
      int cb = MatchBrace(open, ob); if(cb < 0) break;
      string obj = StringSubstr(open, ob, cb - ob + 1);
      i = cb + 1;
      string side = GetStr(obj, "side");
      double sl = GetNum(obj, "sl"), tp = GetNum(obj, "tp"), entry = GetNum(obj, "entry"), risk = GetNum(obj, "risk_usd");
      double sig = GetNum(obj, "signal_t");
      string key = tags[b] + " " + psym + " " + DoubleToString(sig, 0);
      string ms = MapSymbol(psym);
      ArrayResize(wanted, nw + 1); wanted[nw++] = ms;                 // paper bots hold max one trade per symbol

      // already open on demo?
      bool have = false;
      for(int j = PositionsTotal() - 1; j >= 0; j--)
      {
         ulong t = PositionGetTicket(j);
         if(t > 0 && PositionGetInteger(POSITION_MAGIC) == magic && PositionGetString(POSITION_SYMBOL) == ms) { have = true; break; }
      }
      string gv = "CTMM_" + IntegerToString(magic) + "_" + psym + "_" + DoubleToString(sig, 0);
      if(have || GlobalVariableCheck(gv)) continue;          // open now, or already mirrored once (closed on demo)
      if(!SymbolSelect(ms, true)) { Print("CTM Mirror: symbol not found ", ms); GlobalVariableSet(gv, 1); continue; }
      if(sl == EMPTY_VALUE || tp == EMPTY_VALUE || entry == EMPTY_VALUE) continue;
      if(risk == EMPTY_VALUE || risk <= 0) risk = 25;
      double bid = SymbolInfoDouble(ms, SYMBOL_BID), ask = SymbolInfoDouble(ms, SYMBOL_ASK);
      bool buy = (side == "BUY");
      // price already through SL or TP -> do not chase
      if((buy && (bid <= sl || bid >= tp)) || (!buy && (ask >= sl || ask <= tp)))
      { GlobalVariableSet(gv, 1); Print("CTM Mirror: skip ", key, " (price already past SL/TP)"); continue; }
      double lots = Lots(ms, risk * InpRiskScale, MathAbs(entry - sl));
      if(lots <= 0) { GlobalVariableSet(gv, 1); Print("CTM Mirror: skip ", key, " (min lot too big for the risk)"); continue; }
      int dg = (int)SymbolInfoInteger(ms, SYMBOL_DIGITS);
      trade.SetExpertMagicNumber(magic);
      bool ok = buy ? trade.Buy(lots, ms, 0, NormalizeDouble(sl, dg), NormalizeDouble(tp, dg), key)
                    : trade.Sell(lots, ms, 0, NormalizeDouble(sl, dg), NormalizeDouble(tp, dg), key);
      if(ok) { GlobalVariableSet(gv, 1); Print("CTM Mirror: opened ", key, " ", lots, " lots on ", ms); }
      else Print("CTM Mirror: open failed ", key, " retcode ", trade.ResultRetcode());
   }

   // close demo positions whose paper trade is gone
   int closed = 0;
   for(int j = PositionsTotal() - 1; j >= 0; j--)
   {
      ulong t = PositionGetTicket(j);
      if(t == 0 || PositionGetInteger(POSITION_MAGIC) != magic) continue;
      string ps = PositionGetString(POSITION_SYMBOL);
      bool still = false;
      for(int w = 0; w < nw; w++) if(wanted[w] == ps) { still = true; break; }
      if(!still) { trade.SetExpertMagicNumber(magic); if(trade.PositionClose(t)) { closed++; Print("CTM Mirror: closed ", ps, " (paper trade closed)"); } }
   }
   statusLine[b] = StringFormat("%-5s paper open %d | synced %s%s", tags[b], nw, TimeToString(TimeCurrent(), TIME_MINUTES),
                                closed > 0 ? StringFormat(" | closed %d", closed) : "");
}

int OnInit()
{
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO)
   {
      Alert("CTM Mirror EA is DEMO ONLY. This is not a demo account, so the EA stopped. Nothing was traded.");
      return(INIT_FAILED);
   }
   string items[];
   int n = StringSplit(InpBots, ',', items);
   ArrayResize(tags, n); ArrayResize(paths, n); ArrayResize(statusLine, n);
   nB = 0;
   for(int k = 0; k < n; k++)
   {
      string kv[];
      if(StringSplit(items[k], '=', kv) != 2) continue;
      StringTrimLeft(kv[0]); StringTrimRight(kv[0]); StringTrimLeft(kv[1]); StringTrimRight(kv[1]);
      tags[nB] = kv[0]; paths[nB] = kv[1]; statusLine[nB] = kv[0] + ": waiting for first sync"; nB++;
   }
   trade.SetDeviationInPoints(1000);
   EventSetTimer(5);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason) { EventKillTimer(); Comment(""); }
void OnTick() { }

void OnTimer()
{
   if(TimeLocal() - lastPoll >= InpPollSec)
   {
      lastPoll = TimeLocal();
      for(int b = 0; b < nB; b++) SyncBot(b);
   }
   string panel = "CTM Mirror (DEMO ONLY) - GitHub paper bots shown as demo positions (magic " + IntegerToString(InpMagicBase + 1) + "+)\n";
   for(int b = 0; b < nB; b++) panel += statusLine[b] + "\n";
   panel += "Paper bots on GitHub stay the official record; demo fills can differ a little (entry minutes later, broker spread).";
   Comment(panel);
}
//+------------------------------------------------------------------+
