"""H4 notifications to the existing Telegram channel; daily state is untouched."""
import json, os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from telegram_alerts import send, MARKETS
from scanner_version import RELEASE, VERSION, ELLIOTT_ID
from daily_squeeze import notify_squeeze
from telegram_hooks import notify
from extra_signals import notify_extensions
from telegram_v3 import notify_extra
STATE=Path('data/telegram_h4_sent.json')
SNAP=Path('data/latest_h4.json')
ACTIVATED='official-h4-activation|'+ELLIOTT_ID

def candidates(data,sent,now):
    if data.get('version')!=VERSION or data.get('timeframe')!='H4':raise ValueError('not official H4')
    result=[]
    for r in data['rows']:
        s=r.get('Signal')
        if r.get('Version')!=VERSION or r.get('Timeframe')!='H4':raise ValueError('mixed timeframe')
        if not s or s['status']!='pending_next_open':continue
        stamp=datetime.fromisoformat(s['date'])
        if stamp.tzinfo is None or not timedelta(0)<=now-stamp<=timedelta(hours=6):continue
        if s['date']!=r['Date']:continue
        key=f"{ELLIOTT_ID}|{r['Ticker']}|H4|{s['date']}|{s['direction']}"
        if key not in sent:result.append((key,r,s))
    return result

def digest(r,s):
    note='Νέα κατεύθυνση παρακολούθησης (ομάδα με αρνητικό ιστορικό μέσο)\n' if s.get('additional') else ''
    return note+(f"{'🟢 LONG' if s['direction']=='LONG' else '🔴 SHORT'} • {r['Ticker']} — {MARKETS[r['Market']]}\n"
            f"H4 κλείσιμο (UTC): {s['date'].replace('T',' ').replace('+00:00','')} | Τιμή: {s['close']:.7g}\n"
            f"Κύματα 0/1/2: {s['wave0']:.7g} / {s['wave1']:.7g} / {s['wave2']:.7g}\n"
            f"Stop: {s['stop']:.7g} | Στόχος {s['target_r']:g}R | έως {s['holding_bars']} μπάρες H4\n"
            "Σήμα στο κλείσιμο, όχι τρέχουσα τιμή ή εκτελεσμένη εντολή.")

def main():
    token=os.getenv('TELEGRAM_BOT_TOKEN','').strip();chat=os.getenv('TELEGRAM_CHAT_ID','').strip()
    if not token or not chat:raise SystemExit('Telegram secrets not configured')
    data=json.loads(SNAP.read_text());previous=json.loads(STATE.read_text()) if STATE.exists() else {}
    now=datetime.now(timezone.utc);cutoff=(now-timedelta(days=45)).isoformat()
    sent={k:v for k,v in previous.get('sent',{}).items() if k==ACTIVATED or v>=cutoff}
    rows=candidates(data,sent,now)
    def save():STATE.parent.mkdir(exist_ok=True);STATE.write_text(json.dumps({'sent':sent},ensure_ascii=False,indent=2))
    if ACTIVATED not in sent:
        send(f"✅ Τετράωρη ανάλυση H4 ενεργοποιήθηκε στον επίσημο Elliott / EMA / MACD scanner.\n"
             f"Πρώτη κάλυψη: {data['successful']}/{data['total']} assets.\n"
             "Αυτόνομες ενδείξεις, χωρίς αυτόματες συναλλαγές. Η ιστορική επίδοση του ημερήσιου μοντέλου δεν ισχύει αυτομάτως για H4.",token,chat)
        sent[ACTIVATED]=now.isoformat();save();print('H4_ACTIVATION_SENT',flush=True)
    header=f'📊 Elliott / EMA / MACD • H4 • v{RELEASE}\n';footer='\nΣήματα ανάλυσης, όχι σύσταση ή εντολή.'
    group=[];length=len(header)+len(footer)
    def flush(group):
        if not group:return
        send(header+'\n\n'.join(digest(r,s) for _,r,s in group)+footer,token,chat)
        for k,r,s in group:sent[k]=s['date']
        save()
    for entry in sorted(rows,key=lambda x:x[2]['direction']):
        if group and group[-1][2]['direction']!=entry[2]['direction']:
            flush(group);group=[];length=len(header)+len(footer)
        n=len(digest(entry[1],entry[2]))+2
        if length+n>3500:flush(group);group=[];length=len(header)+len(footer)
        group.append(entry);length+=n
    flush(group);save();print('H4_TELEGRAM_NEW_SIGNALS_SENT',len(rows),flush=True)

    notify_extensions(data,sent,now,lambda msg:send(msg,token,chat),save)
    from system_scan import notify as notify_system
    notify_system(data,sent,now,lambda msg:send(msg,token,chat),save)
    notify(data,'H4',sent,now,MARKETS,lambda msg:send(msg,token,chat),save)
    notify_extra(data,'H4',sent,now,MARKETS,lambda msg:send(msg,token,chat),save)
    notify_squeeze(data,sent,now,MARKETS,lambda msg:send(msg,token,chat),save)

def selftest():
    now=datetime(2026,12,12,12,tzinfo=timezone.utc)
    s=dict(direction='LONG',date='2026-12-12T08:00:00+00:00',status='pending_next_open',close=100,wave0=80,wave1=105,wave2=90,stop=89,target_r=3,holding_bars=20)
    r=dict(Ticker='TEST',Market='US Stocks',Date=s['date'],Version=VERSION,Timeframe='H4',Signal=s)
    snap=dict(version=VERSION,timeframe='H4',rows=[r])
    result=candidates(snap,{},now);assert len(result)==1 and '|H4|' in result[0][0]
    assert not candidates(snap,{result[0][0]:s['date']},now)
    assert not candidates(snap,{},now+timedelta(hours=3))
    print('H4_TELEGRAM_SELFTEST_OK')
if __name__=='__main__':
    import sys
    selftest() if '--selftest' in sys.argv else main()
