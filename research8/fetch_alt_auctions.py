"""Fetch (on GitHub Actions): Binance spot daily klines for all USDT pairs (top by volume + history), and US Treasury auction results."""
import json, os, time, urllib.request, csv, gzip
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data'); os.makedirs(OUT,exist_ok=True)
def get(url):
    for k in range(4):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60).read())
        except Exception as e: print('retry',url[:80],e); time.sleep(3)
    return None
# Treasury auctions (all auctioned securities)
au=[]
for pg in range(1,80):
    x=get(f'https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json&pagesize=250&pagenum={pg}')
    if not x: break
    au+=x
    if len(x)<250: break
if au:
    keys=['cusip','securityType','securityTerm','auctionDate','issueDate','highYield','bidToCoverRatio','offeringAmount','totalAccepted','indirectBidderAccepted','primaryDealerAccepted']
    with gzip.open(f'{OUT}/treasury_auctions.csv.gz','wt',newline='') as f:
        w=csv.writer(f); w.writerow(keys)
        for r in au: w.writerow([r.get(k,'') for k in keys])
    print('auctions',len(au))
# Binance: list USDT spot pairs (current + we cannot get delisted ones from exchangeInfo -> survivorship noted)
info=get('https://data-api.binance.vision/api/v3/exchangeInfo')
syms=[s['symbol'] for s in info['symbols'] if s['quoteAsset']=='USDT' and s['status']=='TRADING' and not any(x in s['baseAsset'] for x in ('UP','DOWN','BULL','BEAR')) and s['baseAsset'] not in ('USDC','FDUSD','TUSD','BUSD','DAI','USDP','EUR','TRY','PAX','USDE','AEUR','XUSD','BFUSD','USD1','RLUSD')]
print('pairs',len(syms))
with gzip.open(f'{OUT}/binance_usdt_daily.csv.gz','wt',newline='') as f:
    w=csv.writer(f); w.writerow(['sym','t','o','h','l','c','qv'])
    for s in syms:
        start=1502928000000
        while True:
            k=get(f'https://data-api.binance.vision/api/v3/klines?symbol={s}&interval=1d&startTime={start}&limit=1000')
            if not k: break
            for x in k: w.writerow([s,x[0],x[1],x[2],x[3],x[4],x[7]])
            if len(k)<1000: break
            start=k[-1][0]+86400000; time.sleep(0.1)
        time.sleep(0.05)
print('done')
