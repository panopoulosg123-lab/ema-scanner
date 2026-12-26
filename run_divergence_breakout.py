import json, os
from pathlib import Path
import pandas as pd
from scanner_catalog import observation, publish
import yfinance as yf
from strategy_settings import enabled
from divergence_breakout import signals
from telegram_alerts import send
STATE=Path("data/divergence_breakout_sent.json")

def main():
    if not enabled("divergence"):return
    now=pd.Timestamp.now(tz="UTC")
    sent=json.loads(STATE.read_text()) if STATE.exists() else {}
    token=os.environ["TELEGRAM_BOT_TOKEN"]
    chat=os.environ["TELEGRAM_CHAT_ID"]
    universe=json.loads(Path("official_universe.json").read_text())
    ok=0
    from telegram_groups import deliver_groups
    entries=[]
    observations=[]
    for row in universe:
        symbol=row["ticker"]
        try:
            f=yf.Ticker(symbol).history(period="2y",interval="1d",auto_adjust=True)
            if f.empty: continue
            local=now.tz_convert(f.index.tz)
            closed=f[f.index.date<local.date()]
            current=f[f.index.date==local.date()]
            live=None if current.empty else dict(current.iloc[-1],date=current.index[-1])
            events=signals(closed,live)
            ok+=1
        except Exception as exc:
            print(symbol,type(exc).__name__,str(exc)[:150],flush=True)
            continue
        for s in events:
            if (local.date()-pd.Timestamp(s["date"]).date()).days>3: continue
            stage=s['kind']+(' • live' if live and pd.Timestamp(s['date'])==live['date'] else '')
            observations.append(observation(row,"divergence",s,stage))
            key="|".join([symbol,s["direction"],s["pivot"],s["low_date"],s["kind"]])
            if key in sent: continue
            entries.append((f"MACD Divergence + Price Action • 1D • {s['direction']} • {stage}",key,
                            f"{symbol} | Level: {s['level']:.7g} | {s['date']}"))
    def save():
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(sent,indent=2))
    deliver_groups(entries,sent,now,lambda msg:send(msg,token,chat),save)
    print("Evaluated",ok,"of",len(universe),flush=True)
    publish("divergence",now,ok,len(universe),observations)
    if not ok: raise SystemExit("No symbols evaluated")
if __name__=="__main__": main()
