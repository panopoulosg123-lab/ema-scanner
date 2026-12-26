"""Independent MACD scan; existing Elliott and Squeeze routes untouched."""
import json, os
from pathlib import Path
import pandas as pd
from scanner_catalog import observation, publish
import yfinance as yf
from strategy_settings import enabled
from macd_mtf import scan
from telegram_alerts import send

STATE = Path("data/macd_mtf_sent.json")

def frames(symbol, now):
    t = yf.Ticker(symbol)
    daily = t.history(period="max", interval="1d", auto_adjust=True)
    intra = t.history(period="60d", interval="30m", auto_adjust=True)
    if daily.empty or intra.empty:
        raise ValueError("missing history")
    tz = daily.index.tz
    local = now.tz_convert(tz)
    # Conservative: use only prior local dates and completed calendar periods.
    daily = daily[daily.index.date < local.date()].copy()
    daily.index = daily.index.normalize() + pd.DateOffset(days=1)
    daily.index = daily.index.tz_convert("UTC")
    d = daily.copy()
    d.index = d.index.tz_convert(tz) - pd.DateOffset(days=1)
    def aggregate(rule):
        f = d.resample(rule).agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
        f.index = (f.index.normalize()+pd.DateOffset(days=1)).tz_convert("UTC")
        return f[f.index<=now]
    monthly, weekly = aggregate("ME"), aggregate("W-SUN")
    intra = intra.sort_index()
    intra = intra[~intra.index.duplicated()]
    # Anchor each uninterrupted sequence to its first bar; discard partial groups.
    # Local date changes reset the session for equities.
    starts = intra.index.to_series()
    groups = ((starts.diff()!=pd.Timedelta(minutes=30)) |
              (starts.dt.date!=starts.shift().dt.date)).cumsum()
    bars=[]
    for _, g in intra.groupby(groups):
        for i in range(0,len(g)-3,4):
            x=g.iloc[i:i+4]
            end=x.index[-1]+pd.Timedelta(minutes=30)
            if end<=now:
                bars.append(dict(date=end,Open=x.Open.iloc[0],High=x.High.max(),Low=x.Low.min(),Close=x.Close.iloc[-1]))
    if not bars:
        raise ValueError("no completed two-hour bars")
    h2=pd.DataFrame(bars).set_index("date").tz_convert("UTC")
    intra.index=(intra.index+pd.Timedelta(minutes=30)).tz_convert("UTC")
    return monthly,weekly,daily,h2,intra[intra.index<=now]

def main():
    if not (enabled("mtf") or enabled("mtf_beta")):return
    now=pd.Timestamp.now(tz="UTC")
    token=os.environ["TELEGRAM_BOT_TOKEN"]
    chat=os.environ["TELEGRAM_CHAT_ID"]
    sent=json.loads(STATE.read_text()) if STATE.exists() else {}
    def save():
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(sent,indent=2))
    if enabled("mtf") and "activation" not in sent:
        send("MACD Multi-Timeframe + Price Action: ενεργοποίηση ανεξάρτητης σάρωσης LONG / SHORT.",token,chat)
        sent["activation"]=now.isoformat()
        save()
    if enabled("mtf_beta") and "activation_beta" not in sent:
        send("MACD MTF BETA • PAPER TEST • LONG / SHORT • 30m Price Action χωρίς υποχρεωτικό MACD crossover.",token,chat)
        sent["activation_beta"]=now.isoformat()
        save()
    universe=json.loads(Path("official_universe.json").read_text())
    ok=0
    from telegram_groups import deliver_groups
    entries=[]
    observations=[]
    for row in universe:
        symbol=row["ticker"]
        try:
            f=frames(symbol,now)
            if now-f[3].index[-1]>pd.Timedelta(hours=2):
                continue
            signal=scan(*f) if enabled("mtf") else None
            beta=scan(*f, require_lower_cross=False) if enabled("mtf_beta") else None
            ok+=1
        except Exception as exc:
            print(symbol,type(exc).__name__,str(exc)[:200],flush=True)
            continue
        if signal:observations.append(observation(row,'mtf',signal,'Strict','H2'))
        if beta:observations.append(observation(row,'mtf_beta',beta,'Beta','H2'))
        if signal:
            key="|".join([symbol,signal["date"],signal["direction"]])
            entries.append((f"MACD MTF + Price Action • {signal['direction']}", key,
                            f"{symbol} • 2H {signal['date']} | Close: {signal['price']:.7g}"))
        if beta:
            key="|".join(["BETA",symbol,beta["date"],beta["direction"]])
            entries.append((f"MACD MTF BETA • PAPER TEST • {beta['direction']}", key,
                            f"{symbol} • 2H {beta['date']} | Close: {beta['price']:.7g}"))
    deliver_groups(entries,sent,now,lambda msg:send(msg,token,chat),save)
    print("MACD MTF evaluated",ok,"of",len(universe),flush=True)
    publish("mtf",now,ok,len(universe),observations)
    if not ok:
        raise SystemExit("No fresh symbols evaluated")
if __name__=="__main__":
    main()
