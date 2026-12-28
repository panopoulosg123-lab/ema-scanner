"""Official scanner notifications; no orders, no legacy alerts."""
import json, os, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from scanner_version import RELEASE, VERSION, ELLIOTT_ID, LEGACY_VERSION
from daily_squeeze import notify_squeeze
from ema_synod import notify_synods
from telegram_hooks import notify
from strategy_settings import enabled
from extra_signals import notify_extensions
from telegram_v3 import notify_extra
from daily_structure_alerts import notify_daily_structure
STATE=Path('data/telegram_sent.json')
SNAPSHOT=Path('data/latest.json')
MARKETS={'US Stocks':'ΗΠΑ μετοχές','Greek Stocks':'Ελλάδα μετοχές','US ETFs':'ETFs','Commodities':'Εμπορεύματα','Crypto':'Κρυπτονομίσματα','Forex':'Συνάλλαγμα'}
ACTIVATED='official-activation|'+LEGACY_VERSION

def candidates(data, sent, now):
    if data.get('version')!=VERSION or data.get('timeframe')!='1D': raise ValueError('wrong snapshot version; refusing legacy alerts')
    result=[]
    for row in data['rows']:
        if row.get('Version')!=VERSION: raise ValueError('mixed versions')
        s=row.get('Signal')
        if not s or s['status']!='pending_next_open':continue
        date=datetime.fromisoformat(s['date']).date()
        age=(now.date()-date).days
        if date!=datetime.fromisoformat(row['Date']).date() or not 1<=age<=4: continue
        key=f"{ELLIOTT_ID}|{row['Ticker']}|1D|{s['date']}|{s['direction']}"
        if key not in sent:result.append((key,row,s))
    return result

def digest(row,s):
    label='🟢 LONG' if s['direction']=='LONG' else '🔴 SHORT'
    if s.get('additional'):label+=' • Νέα κατεύθυνση παρακολούθησης (ομάδα με αρνητικό ιστορικό μέσο)'
    return (f"{label} • {row['Ticker']} — {MARKETS[row['Market']]} • {s['date']}\n"
            f"Κλείσιμο {s['close']:.7g} | κύμα 0/1/2: {s['wave0']:.7g} / {s['wave1']:.7g} / {s['wave2']:.7g}\n"
            f"Επίπεδο stop: {s['stop']:.7g} | στόχος {s['target_r']:g}R | έως {s['holding_bars']} ημερήσιες μπάρες\n"
            f"Επόμενο άνοιγμα: χωρίς επιβεβαιωμένη τιμή εισόδου. Έλεγχος κινδύνου 0,3–20% και ακύρωση σε μη έγκυρο gap.")

_last_send = None

def send(message, token, chat, *, retries=2):
    global _last_send
    if _last_send is not None:
        time.sleep(max(0, 1.1 - (time.monotonic() - _last_send)))
    token, chat = token.strip(), chat.strip()
    if not token or not chat or any(c.isspace() for c in token):
        raise RuntimeError('Telegram configuration invalid')
    req=Request(f'https://api.telegram.org/bot{token}/sendMessage',
                data=urlencode({'chat_id':chat,'text':message}).encode(),method='POST')
    try:
        with urlopen(req,timeout=20) as response:result=json.loads(response.read().decode())
        if not result.get('ok'):raise ValueError('rejected')
        _last_send = time.monotonic()
    except HTTPError as exc:
        # Never log the exception, response body or URL (contains the bot token).
        status = exc.code if type(exc.code) is int and 100 <= exc.code <= 599 else 'unknown'
        if status == 429 and retries:
            try:
                delay = int(json.loads(exc.read())["parameters"]["retry_after"])
            except (ValueError, KeyError, TypeError, OSError):
                delay = 30
            if 0 < delay <= 120:
                time.sleep(delay + 1)
                return send(message, token, chat, retries=retries-1)
        raise RuntimeError(f'Telegram delivery failed: HTTP {status}') from None
    except (TimeoutError, URLError):
        raise RuntimeError('Telegram delivery failed: network or timeout') from None
    except Exception:
        raise RuntimeError('Telegram delivery failed: invalid or rejected response') from None

def main():
    token=os.getenv('TELEGRAM_BOT_TOKEN','').strip();chat=os.getenv('TELEGRAM_CHAT_ID','').strip()
    if not token or not chat:raise SystemExit('Telegram secrets not configured')
    data=json.loads(SNAPSHOT.read_text());previous=json.loads(STATE.read_text()) if STATE.exists() else {}
    now=datetime.now(timezone.utc);date=now.date().isoformat()
    cutoff=(now-timedelta(days=45)).date().isoformat()
    sent={k:v for k,v in previous.get('sent',{}).items() if k==ACTIVATED or v>=cutoff}
    rows=candidates(data,sent,now)
    def save():
        STATE.parent.mkdir(exist_ok=True);STATE.write_text(json.dumps({'sent':sent},ensure_ascii=False,indent=2))
    if ACTIVATED not in sent:
        send(f"✅ Elliott / EMA / MACD v{RELEASE} • ενημέρωση Telegram\n"
             "Elliott και στις δύο κατευθύνσεις σε έξι αγορές. Τα Hook παραμένουν αυτόνομα.\n"
             "Στο H4: κρυφή απόκλιση, συγχρονισμός MACD, διάσπαση επιπέδου και επιβεβαίωση EMA.\n"
             "Οι έξι νέες κατευθύνσεις Elliott είχαν αρνητικό μέσο αποτέλεσμα ως ομάδα και στα δύο πλαίσια. "
             "Ενδείξεις παρακολούθησης, όχι αυτόματες συναλλαγές.",token,chat)
        sent[ACTIVATED]=date;save();print('TELEGRAM_ACTIVATION_SENT',flush=True)
    # Chunk complete entries; record only entries whose delivery Telegram accepted.
    header=f'📊 Elliott / EMA / MACD • 1D • v{RELEASE}\n'
    footer='\nΣήματα ανάλυσης, όχι σύσταση ή εντολή συναλλαγής.'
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
    flush(group);save()
    print('TELEGRAM_NEW_SIGNALS_SENT',len(rows),flush=True)
    notify_extensions(data,sent,now,lambda msg:send(msg,token,chat),save)
    from system_scan import notify as notify_system
    notify_system(data,sent,now,lambda msg:send(msg,token,chat),save)
    notify(data,'1D',sent,now,MARKETS,lambda msg:send(msg,token,chat),save)
    notify_extra(data,'1D',sent,now,MARKETS,lambda msg:send(msg,token,chat),save,standalone_classic=enabled('classic_telegram'))
    notify_synods(data,sent,now,MARKETS,lambda msg:send(msg,token,chat),save)
    notify_squeeze(data,sent,now,MARKETS,lambda msg:send(msg,token,chat),save)
    if any(enabled(k) for k in ("structure", "bullish_continuation", "bearish_continuation")):notify_daily_structure(sent,now,lambda msg:send(msg,token,chat),save)

    if "batch_total" in data:
        from telegram_report import report
        report(data,sent,now,lambda msg:send(msg,token,chat),save)

def selftest():
    now=datetime(2026,12,12,tzinfo=timezone.utc)
    s=dict(direction='LONG',date='2026-12-11',status='pending_next_open',close=100,wave0=80,wave1=105,wave2=90,stop=89,target_r=3,holding_bars=20)
    r=dict(Ticker='TEST',Market='US Stocks',Date=s['date'],Version=VERSION,Signal=s)
    snap=dict(version=VERSION,timeframe='1D',rows=[r])
    result=candidates(snap,{},now);assert len(result)==1 and 'TEST' in digest(r,s)
    assert not candidates(snap,{result[0][0]:s['date']},now)
    assert not candidates(snap,{},now+timedelta(days=10))
    try:candidates(dict(version='legacy',rows=[r]),{},now)
    except ValueError:pass
    else:raise AssertionError('legacy accepted')
    print('TELEGRAM_SELFTEST_OK')
if __name__=='__main__':
    import sys
    selftest() if '--selftest' in sys.argv else main()
