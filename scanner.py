"""Hourly EMA scanner; writes data/latest.json for the Streamlit dashboard."""
import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pandas as pd
import yfinance as yf
import requests
from io import StringIO

UNIVERSES = {
 "US Stocks": {"Apple":"AAPL","Microsoft":"MSFT","Nvidia":"NVDA","Amazon":"AMZN","Alphabet":"GOOGL","Tesla":"TSLA","Meta":"META","AMD":"AMD","Netflix":"NFLX","Palantir":"PLTR","SPY ETF":"SPY","QQQ ETF":"QQQ","Broadcom":"AVGO","Costco":"COST","Walmart":"WMT","JPMorgan":"JPM","Visa":"V","Mastercard":"MA","Berkshire":"BRK-B","Exxon":"XOM","Chevron":"CVX","Coca-Cola":"KO","Pepsi":"PEP","Intel":"INTC","Qualcomm":"QCOM","Salesforce":"CRM","Oracle":"ORCL","Uber":"UBER","Disney":"DIS","Boeing":"BA","Caterpillar":"CAT","Goldman Sachs":"GS","Morgan Stanley":"MS","Bank of America":"BAC","Pfizer":"PFE","Eli Lilly":"LLY","Johnson & Johnson":"JNJ","Procter & Gamble":"PG","Home Depot":"HD","McDonald's":"MCD","Nike":"NKE","IBM":"IBM","Cisco":"CSCO","Adobe":"ADBE","Shopify":"SHOP","Coinbase":"COIN","Robinhood":"HOOD","Micron":"MU","Applied Materials":"AMAT","Texas Instruments":"TXN"},
 "Greek Stocks": {"Alpha Bank":"ALPHA.AT","Eurobank":"EUROB.AT","National Bank":"ETE.AT","Piraeus":"TPEIR.AT","OPAP":"OPAP.AT","OTE":"HTO.AT","Metlen":"METLEN.AT","Jumbo":"BELA.AT","PPC":"PPC.AT","Motor Oil":"MOH.AT","Hellenic Energy":"ELPE.AT","GEK Terna":"GEKTERNA.AT","Terna Energy":"TENERGY.AT","Aegean":"AEGN.AT","Titan":"TITC.AT","Viohalco":"VIO.AT","Cenergy":"CENER.AT","Lamda":"LAMDA.AT","Autohellas":"OTOEL.AT"},
 "Forex": {"EUR/USD":"EURUSD=X"},
 "Crypto": {"Bitcoin":"BTC-USD","Ethereum":"ETH-USD","Solana":"SOL-USD","XRP":"XRP-USD","Cardano":"ADA-USD","Dogecoin":"DOGE-USD","Avalanche":"AVAX-USD","Chainlink":"LINK-USD","Polkadot":"DOT-USD","Litecoin":"LTC-USD","Bitcoin Cash":"BCH-USD","Stellar":"XLM-USD","Uniswap":"UNI-USD","Aave":"AAVE-USD"},
 "Commodities": {"Gold":"GC=F","Silver":"SI=F","Copper":"HG=F","Platinum":"PL=F","Palladium":"PA=F","WTI Oil":"CL=F","Brent Oil":"BZ=F","Natural Gas":"NG=F","Corn":"ZC=F","Wheat":"ZW=F","Soybeans":"ZS=F","Coffee":"KC=F","Sugar":"SB=F","Cocoa":"CC=F","Cotton":"CT=F","Oats":"ZO=F","Soybean Oil":"ZL=F","Soybean Meal":"ZM=F","Live Cattle":"LE=F","Lean Hogs":"HE=F"}
}

NASDAQ_URLS = [
 ("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt", "Symbol", "Security Name", "Test Issue"),
 ("https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt", "ACT Symbol", "Security Name", "Test Issue"),
]

def expanded_universe():
    """Load US-listed securities from Nasdaq Trader's public symbol directories."""
    items = [(market, name, ticker) for market, names in UNIVERSES.items() for name, ticker in names.items()]
    seen = {ticker for _, _, ticker in items}
    for url, symbol_col, name_col, test_col in NASDAQ_URLS:
        try:
            response = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 EMA research scanner"})
            response.raise_for_status()
            directory = pd.read_csv(StringIO(response.text), sep="|", dtype=str, on_bad_lines="skip").fillna("")
            for _, row in directory.iterrows():
                ticker = row.get(symbol_col, "").strip()
                name = row.get(name_col, "").strip()
                if not ticker or ticker.startswith("File Creation") or row.get(test_col, "") == "Y":
                    continue
                # Exclude warrants, units, preferred issues and other non-common securities.
                low = name.lower()
                if any(word in low for word in (" warrant", " warrants", " unit ", " units ", " preferred", " preference", " right ", " rights ", " notes due", " bond", " depositary")):
                    continue
                ticker = ticker.replace(".", "-").replace("$", "-")
                if not all(ch.isalnum() or ch == "-" for ch in ticker) or ticker in seen:
                    continue
                seen.add(ticker)
                market = "US ETFs" if "etf" in low or "exchange traded fund" in low else "US Stocks"
                items.append((market, name or ticker, ticker))
        except Exception as exc:
            print(f"Symbol directory unavailable: {url}: {exc}")
    # Stable ordering ensures cursor progress across hourly scans.
    return sorted(items, key=lambda item: (item[0], item[2]))

def breakout_signals(close, expansion=0.02, convergence=0.01, max_bars=52):
    """Causal continuation candidate; one signal per crossover.
    Defaults are research heuristics, not calibrated Elliott wave rules.
    """
    a = close.ewm(span=8, adjust=False).mean()
    b = close.ewm(span=21, adjust=False).mean()
    c = close.rolling(50).mean()
    out = pd.Series(None, index=close.index, dtype=object)
    direction = phase = 0
    origin = None
    cross_i = 0
    for i in range(50, len(close)):
        price = close.iloc[i]
        d, prev = a.iloc[i]-b.iloc[i], a.iloc[i-1]-b.iloc[i-1]
        if not all(pd.notna(v) for v in (price, d, prev, c.iloc[i])) or price <= 0:
            direction = phase = 0
            continue
        if (prev <= 0 < d) or (prev >= 0 > d):
            direction, phase = (1 if d > 0 else -1), 1
            cross_i = i
            # Close-based proxy for wave origin, not a confirmed Elliott pivot.
            window = close.iloc[max(0, i-21):i+1]
            origin = window.min() if direction > 0 else window.max()
        if not phase:
            continue
        if (direction*d <= 0 or i-cross_i > max_bars
                or direction*(price-origin) < 0):
            direction = phase = 0
            continue
        ordered = direction*(b.iloc[i]-c.iloc[i]) > 0
        spread = abs(a.iloc[i]-c.iloc[i])/price
        if phase == 1:
            if ordered and spread >= expansion:
                phase = 2
            continue
        if not ordered:
            direction = phase = 0
            continue
        if phase == 2:
            old_spread = abs(a.iloc[i-1]-c.iloc[i-1])/close.iloc[i-1]
            if spread <= convergence and spread < old_spread and abs(d) < abs(prev):
                phase = 3
            continue
        if spread > convergence:
            phase = 2
            continue
        # Require directional slopes of both fast averages and non-opposing SMA.
        slopes_ok = (direction*(a.iloc[i]-a.iloc[i-1]) > 0
                     and direction*(b.iloc[i]-b.iloc[i-1]) > 0
                     and direction*(c.iloc[i]-c.iloc[i-1]) >= 0)
        if (slopes_ok and direction*(price-a.iloc[i]) > 0
                and direction*(close.iloc[i-1]-a.iloc[i-1]) <= 0
                and direction*(price-close.iloc[i-1]) > 0):
            out.iloc[i] = ("LONG" if direction > 0 else "SHORT") + " WAVE 3 BREAKOUT"
            direction = phase = 0
    return out


def indicators(close):
    if len(close) < 51:
        return None
    e8 = close.ewm(span=8, adjust=False).mean()
    e21 = close.ewm(span=21, adjust=False).mean()
    sma = close.rolling(50).mean()
    a, b, c = float(e8.iloc[-1]), float(e21.iloc[-1]), float(sma.iloc[-1])
    price = float(close.iloc[-1])
    if not all(math.isfinite(v) for v in (a, b, c, price)) or price <= 0 or b == 0:
        return None
    delta = a - b
    prior = float(e8.iloc[-2] - e21.iloc[-2])
    spread = (max(a,b,c)-min(a,b,c))/price*100
    old = [float(e8.iloc[-2]), float(e21.iloc[-2]), float(sma.iloc[-2])]
    previous_price = float(close.iloc[-2])
    if not all(math.isfinite(v) for v in old + [prior, previous_price]) or previous_price <= 0:
        return None
    old_spread = (max(old)-min(old))/previous_price*100
    long_ok = c < min(a,b) and c > old[2] and old[2] < min(old[:2])
    short_ok = c > max(a,b) and c < old[2] and old[2] > max(old[:2])
    cross = "Bullish crossover" if prior <= 0 < delta else "Bearish crossover" if prior >= 0 > delta else "—"
    alert = None
    if spread <= 1:
        if long_ok and cross == "Bullish crossover":
            alert = "LONG confirmed"
        elif short_ok and cross == "Bearish crossover":
            alert = "SHORT confirmed"
        elif spread < old_spread and abs(delta) < abs(prior):
            if long_ok and delta < 0 and a > old[0] and old[0] <= float(e8.iloc[-3]):
                alert = "LONG warning"
            elif short_ok and delta > 0 and a < old[0] and old[0] >= float(e8.iloc[-3]):
                alert = "SHORT warning"
    # Expansion is a one-time follow-up to a qualified crossover.
    # Replay only completed bars; no future observations are used.
    if alert is None:
        for sign, label in ((1, "LONG"), (-1, "SHORT")):
            armed = False
            for i in range(max(50, len(close)-11), len(close)):
                x, y, z = float(e8.iloc[i]), float(e21.iloc[i]), float(sma.iloc[i])
                p, q, r = float(e8.iloc[i-1]), float(e21.iloc[i-1]), float(sma.iloc[i-1])
                ordered = sign*(x-y)>0 and sign*(y-z)>0
                if not ordered:
                    armed = False
                    continue
                if sign*(p-q)<=0:
                    armed = (sign*(p-r)>0 and sign*(q-r)>0
                             and sign*(z-r)>0 and float(close.iloc[i])>0
                             and (max(x,y,z)-min(x,y,z))/float(close.iloc[i])<=0.01)
                    continue
                if armed and sign*(x-p)>0 and sign*(y-q)>0 and sign*(z-r)>=0 and sign*((x-z)-(p-r))>0 and sign*((y-z)-(q-r))>0 and sign*((x-y)-(p-q))>0:
                    if i == len(close)-1:
                        alert = label + " WAVE 3 EXPANSION"
                    armed = False
    breakout = breakout_signals(close).iloc[-1]
    if breakout is not None:
        alert = breakout
    if not all(math.isfinite(v) for v in (spread, abs(delta)/abs(b)*100)):
        return None
    return {"Price":price,"EMA8":a,"EMA21":b,"SMA50":c,"Spread":spread,
            "Distance":abs(delta)/abs(b)*100,"Direction":"LONG" if delta>0 else "SHORT" if delta<0 else "NEUTRAL",
            "Cross":cross,"Alert":alert,"Date":str(close.index[-1].date())}

def four_hour_indicators(ticker):
    """UTC-aligned four-hour buckets; require four completed hourly observations."""
    frame = yf.download(ticker, period="60d", interval="1h", auto_adjust=True,
                        progress=False, threads=False, timeout=15)
    if frame.empty:
        return None
    close = frame["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = close.dropna()
    if close.index.tz is None:
        return None
    close = close.tz_convert("UTC").sort_index()
    close = close[~close.index.duplicated(keep="last")]
    now = pd.Timestamp.now(tz="UTC")
    close = close[(close.index + pd.Timedelta(hours=1) <= now) & close.map(lambda v: math.isfinite(v) and v > 0)]
    grouped = close.resample("4h", label="right", closed="left")
    bars = grouped.last()
    bars = bars[(grouped.count() == 4) & (bars.index <= now)].dropna()
    result = indicators(bars)
    if result is not None:
        result["Date"] = bars.index[-1].isoformat()
    return result

def fetch_one(item):
    market, name, ticker = item
    for attempt in range(2):
        try:
            frame = yf.download(ticker, period="3y", interval="1d", auto_adjust=True, progress=False, threads=False, timeout=15)
            if frame.empty:
                raise ValueError("empty")
            close = frame["Close"]
            if isinstance(close, pd.DataFrame):
                close = close.iloc[:, 0]
            close = close.dropna()
            if len(close) < 50:
                raise ValueError("insufficient history")
            today = datetime.now(timezone.utc).date()
            close = close[close.index.date < today]
            weekly = close.resample("W-FRI").last().dropna()
            weekly = weekly[weekly.index.date < today]
            daily = indicators(close)
            if daily is None:
                raise ValueError("insufficient completed history")
            try:
                h4 = four_hour_indicators(ticker)
                h4_error = None if h4 is not None else "H4 insufficient completed data"
            except Exception:
                h4, h4_error = None, "H4 data unavailable"
            return {"Market": market, "Name": name, "Ticker": ticker, **daily, "Weekly": indicators(weekly), "H4": h4}, (f"{ticker}: {h4_error}" if h4_error else None)
        except Exception as exc:
            if attempt == 0:
                time.sleep(1)
            else:
                return None, f"{ticker}: {str(exc)[:120]}"

def scan(max_items=2000, previous=None):
    """Scan one rotating batch and preserve recent successful results."""
    items = expanded_universe()
    previous = previous or {}
    cursor = int(previous.get("next_cursor", 0)) % max(len(items), 1)
    batch = [items[(cursor + i) % len(items)] for i in range(min(max_items, len(items)))]
    rows, errors = [], []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for row, error in pool.map(fetch_one, batch):
            if row:
                row["ScannedAt"] = datetime.now(timezone.utc).isoformat()
                rows.append(row)
            if error:
                errors.append(error)
    now = datetime.now(timezone.utc)
    merged = {}
    for row in previous.get("rows", []):
        try:
            if (now - datetime.fromisoformat(row["ScannedAt"].replace("Z","+00:00"))).total_seconds() <= 48*3600:
                merged[row["Ticker"]] = row
        except (KeyError, ValueError, TypeError):
            pass
    for row in rows:
        merged[row["Ticker"]] = row
    return {"updated_at":now.isoformat(),"total":len(items),"successful":len(merged),
            "batch_successful":len(rows),"batch_total":len(batch),
            "next_cursor":(cursor+len(batch)) % max(len(items),1),
            "rows":sorted(merged.values(),key=lambda x:x["Distance"]),"errors":errors}

if __name__ == "__main__":
    target = Path(__file__).parent / "data" / "latest.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.exists() else None
    result = scan(previous=previous)
    if result["batch_successful"] == 0:
        raise SystemExit("No data downloaded this hour; preserve previous snapshot")
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    print(f"Batch: {result['batch_successful']}/{result['batch_total']}; cached {result['successful']} of {result['total']} discovered")
