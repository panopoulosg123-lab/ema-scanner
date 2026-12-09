"""Broad five-year historical event study, using the existing backtest rules."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from io import StringIO

import numpy as np
import pandas as pd
import requests
import yfinance as yf
import backtest as bt
import scanner

OUT = Path("wide_results")
N = 16
COLS = ["ticker","market","timeframe","date","alert","weekly_aligned","horizon",
        "entry_date","exit_date","gross_return","net_return","mfe","mae"]
HEADERS = {"User-Agent": "Mozilla/5.0 EMA research scanner"}
ETF = """SPY QQQ VOO IVV VTI IWM DIA VEA VWO EFA EEM ACWI VT VXUS BND AGG TLT IEF SHY TIP LQD HYG JNK EMB GLD IAU SLV USO UNG DBA DBC PDBC XLE XLF XLK XLY XLP XLV XLI XLU XLB XLRE XLC VNQ IYR SMH SOXX XBI IBB ARKK ARKG ARKF ARKW KRE KBE XRT XOP GDX GDXJ SIL COPX TAN ICLN PBW ITA XAR JETS PAVE GRID BOTZ ROBO CIBR HACK IGV FDN SKYY CLOU FINX KWEB FXI MCHI INDA EWT EWJ EWY EWG EWU EWC EWA EWH EWS EZA EWZ EWW EWI EWP EWL EWN EWD EWO EWK EIDO EPI TUR GREK RSX ILF EPP VIG DVY SCHD DGRO NOBL SDY VYM SPHD RSP SPLV USMV MTUM QUAL VLUE SIZE IWF IWD IWB IWR IWS IWP IWN IWO IJR IJH IJT IJS VB VBR VBK VO VOT VOE VUG VTV SCHG SCHV SCHX SCHB SCHA SCHF SCHE SPYG SPYV SPMD SPSM MDY VIS VHT VGT VFH VDE VDC VCR VPU VAW VOX VYM VTEB MUB VCIT VCSH BSV BIV BLV EDV GOVT VGIT VGSH VG TQQQ SQQQ UPRO SPXU TNA TZA SOXL SOXS LABU LABD FAS FAZ TMF TMV UGL ZSL NUGT DUST BOIL KOLD UCO SCO BITO IBIT FBTC GBTC ETHA""".split()
FOREX = "EURUSD=X GBPUSD=X USDJPY=X AUDUSD=X USDCAD=X USDCHF=X NZDUSD=X EURGBP=X EURJPY=X GBPJPY=X AUDJPY=X EURCHF=X USDNOK=X USDSEK=X USDZAR=X USDMXN=X".split()

def get_text(url):
    response = requests.get(url, headers=HEADERS, timeout=25)
    response.raise_for_status()
    return response.text

def prepare(shards):
    universe = {}
    def add(t, market, name=""):
        t = str(t).strip().replace(".", "-") if market.startswith("US ") else str(t).strip()
        if t and t not in universe:
            universe[t] = {"ticker":t,"market":market,"name":name or t}
    for market, names in scanner.UNIVERSES.items():
        for name, ticker in names.items():
            add(ticker, "US ETFs" if ticker in ETF else market, name)
    for t in ETF:
        if t != "RSX": add(t,"US ETFs")
    for t in FOREX: add(t,"Forex")
    # Prefer broad large-cap coverage, then use a stable, diversified sample of other listed securities.
    try:
        table = pd.read_csv(StringIO(get_text("https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv")), dtype=str)
        for t in table["Symbol"].dropna(): add(t,"US Stocks")
        print("S&P 500 list loaded:",len(table),flush=True)
    except Exception as exc:
        print("S&P 500 source unavailable:",exc,flush=True)
    candidates = {"US Stocks": {}, "US ETFs": {}}
    for url,symbol_col,name_col,test_col in scanner.NASDAQ_URLS:
        try:
            table = pd.read_csv(StringIO(get_text(url)),sep="|",dtype=str,on_bad_lines="skip").fillna("")
            for _, row in table.iterrows():
                raw = row.get(symbol_col,"").strip()
                name = row.get(name_col,"").strip()
                if not raw or not name or raw.startswith("File Creation") or row.get(test_col,"") == "Y": continue
                t = raw.replace(".","-").replace("$","-")
                if not all(c.isalnum() or c=="-" for c in t): continue
                low = " "+name.lower()+" "
                if any(w in low for w in (" warrant"," unit "," units "," preferred"," preference"," right "," rights "," notes due"," depositary")): continue
                market = "US ETFs" if row.get("ETF","")=="Y" or " etf " in low or "exchange traded fund" in low else "US Stocks"
                if t not in universe: candidates[market][t]=name
            print("Directory:",url,"rows",len(table),flush=True)
        except Exception as exc:
            print("Directory unavailable:",url,exc,flush=True)
    for market, limit in (("US Stocks",1200),("US ETFs",400)):
        remaining = max(0,limit-sum(v["market"]==market for v in universe.values()))
        order = sorted(candidates[market],key=lambda t: hashlib.sha256(t.encode()).hexdigest())
        for t in order[:remaining]: add(t,market,candidates[market][t])
    items = sorted(universe.values(),key=lambda x: hashlib.sha256(x["ticker"].encode()).hexdigest())
    if len(items)<100: raise RuntimeError("Universe too small")
    Path("wide_universe.json").write_text(json.dumps(items,ensure_ascii=False),encoding="utf-8")
    print("UNIVERSE",len(items),pd.Series([x["market"] for x in items]).value_counts().to_dict(),flush=True)

def write_results(rows,coverage,errors):
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows,columns=COLS).to_csv(OUT/"events.csv",index=False)
    pd.DataFrame(coverage,columns=["ticker","market","status","first_date","last_date","daily_bars","weekly_bars","events"]).to_csv(OUT/"coverage.csv",index=False)
    pd.DataFrame(errors,columns=["ticker","market","error"]).to_csv(OUT/"errors.csv",index=False)

def process(shard,shards):
    items = json.loads(Path("wide_universe.json").read_text())[shard::shards]
    rows,coverage,errors=[],[],[]
    for i,item in enumerate(items,1):
        t,market = item["ticker"],item["market"]
        try:
            f = yf.download(t,start="2018-12-01",end=str(bt.END.date()),auto_adjust=True,progress=False,threads=False,timeout=20)
            if isinstance(f.columns,pd.MultiIndex): f.columns=f.columns.get_level_values(0)
            f=f[["Open","High","Low","Close"]].dropna().sort_index()
            f=f.loc[np.isfinite(f).all(axis=1)&(f>0).all(axis=1)]
            if f.index.tz is not None: f.index=f.index.tz_localize(None)
            f=f[~f.index.duplicated(keep="last")]
            if len(f)<51 or not ((f.index>=bt.START)&(f.index<bt.END)).any(): raise ValueError("insufficient usable history")
            w=f.resample("W-FRI").agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
            w=w[w.index<bt.END]
            es=bt.events(f,t,"1D",w)+bt.events(w,t,"1W",w)
            for e in es: e["market"]=market
            rows.extend(es)
            coverage.append(dict(ticker=t,market=market,status="ok",first_date=f.index[0],last_date=f.index[-1],daily_bars=len(f),weekly_bars=len(w),events=len(es)))
            print(f"SHARD {shard} {i}/{len(items)} {t}: {len(es)} observations",flush=True)
        except Exception as exc:
            errors.append(dict(ticker=t,market=market,error=str(exc)))
            coverage.append(dict(ticker=t,market=market,status="error"))
            print(f"SHARD {shard} {i}/{len(items)} {t}: ERROR {exc}",flush=True)
        if i%10==0 or i==len(items): write_results(rows,coverage,errors)
    if not items: write_results(rows,coverage,errors)
    print(f"SHARD_DONE {shard} {len(items)-len(errors)}/{len(items)} observations={len(rows)}",flush=True)

def aggregate(shards):
    folder=Path("wide_parts")
    parts=list(folder.glob("wide-shard-*"))
    if len(parts)!=shards: raise RuntimeError(f"Only {len(parts)}/{shards} shard artifacts")
    ev=pd.concat([pd.read_csv(x/"events.csv") for x in parts],ignore_index=True)
    cv=pd.concat([pd.read_csv(x/"coverage.csv") for x in parts],ignore_index=True)
    er=pd.concat([pd.read_csv(x/"errors.csv") for x in parts],ignore_index=True)
    expected=json.loads(Path("wide_universe.json").read_text())
    if len(cv)!=len(expected) or cv.ticker.nunique()!=len(expected): raise RuntimeError("Incomplete universe coverage")
    OUT.mkdir(exist_ok=True)
    ev.to_csv(OUT/"events.csv",index=False); cv.to_csv(OUT/"coverage.csv",index=False); er.to_csv(OUT/"errors.csv",index=False)
    if ev.empty: raise RuntimeError("No measurable signals")
    ev["direction"]=ev.alert.str.split().str[0]
    ev["win"]=ev.net_return>0
    ev["gross_win"]=ev.gross_return>0
    def metrics(x):
        return dict(n=len(x),wins=int(x.win.sum()),win_pct=round(100*x.win.mean(),4),gross_win_pct=round(100*x.gross_win.mean(),4),mean_net_pct=round(100*x.net_return.mean(),4))
    records=[]
    def record(label,x):
        if len(x): records.append({"group":label,**metrics(x)})
    record("all_horizons",ev)
    for (tf,h),x in ev.groupby(["timeframe","horizon"]): record(f"{tf}_{h}",x)
    primary=ev[(ev.timeframe=="1D")&(ev.horizon==20)]
    record("primary_daily_20",primary)
    for col in ["direction","market","alert","weekly_aligned"]:
        for v,x in primary.groupby(col,dropna=False): record(f"primary_{col}_{v}",x)
    for col in ["direction","market","alert"]:
        for v,x in ev.groupby(col,dropna=False): record(f"all_{col}_{v}",x)
    results={"period":[str(bt.START.date()),str(bt.END.date())],"requested":len(expected),"usable":int((cv.status=="ok").sum()),"with_signals":int((cv.events.fillna(0)>0).sum()),"errors":len(er),"unique_signals":int(ev[["ticker","timeframe","date","alert"]].drop_duplicates().shape[0]),"coverage":cv.groupby(["market","status"]).size().unstack(fill_value=0).to_dict("index"),"metrics":records}
    pd.DataFrame(records).to_csv(OUT/"summary.csv",index=False)
    (OUT/"report.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    print("WIDE_RESULT_JSON="+json.dumps(results,separators=(",",":")),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","run","aggregate"])
    p.add_argument("--shard",type=int,default=0)
    p.add_argument("--shards",type=int,default=N)
    args=p.parse_args()
    if args.mode=="prepare": prepare(args.shards)
    elif args.mode=="run": process(args.shard,args.shards)
    else: aggregate(args.shards)
