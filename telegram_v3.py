"""Small Greek digests: each distinct observation acknowledged after successful delivery."""
from collections import defaultdict
from datetime import datetime,timezone
import math
from scanner_version import RELEASE,VERSION
from telegram_hooks import current_bar
from v3_signals import LABELS

def notify_extra(data,route,sent,now,markets,deliver,save,*,standalone_classic=False):
    if data['version']!=VERSION or data['timeframe']!=route:raise ValueError('incompatible snapshot')
    rows=defaultdict(list);combos={}
    def identity(r):
        tf=r['Timeframe'];t=r['Ticker'];s=r['Direction']
        if tf not in (('1D','1W') if route=='1D' else ('H4',)):raise ValueError('incorrect route')
        if not t or len(t)>64 or not t.isprintable() or s not in ('LONG','SHORT'):raise ValueError('invalid label')
        raw=r['Date'][:10] if tf!='H4' else r['Date']
        stamp=current_bar(tf,raw,now)
        return (tf,t,s,stamp) if stamp else None
    for r in data.get('combinations',[]):
        k=identity(r)
        if k:
            kinds=r['Strategies'].split(' + ')
            if len(set(kinds))<2 or not all(x in LABELS for x in kinds):raise ValueError('invalid combination')
            combos[k]=kinds;rows[k]=[]
    for r in data.get('indications',[]):
        k=identity(r)
        if not k:continue
        allowed = {'1D':('classic',), 'H4':('swing','fractal','hidden','ema3')}.get(r['Timeframe'], ())
        if r['Strategy'] not in allowed or r['Market'] not in markets:
            raise ValueError('unknown strategy or market')
        if not math.isfinite(float(r['Close'])) or float(r['Close'])<=0:raise ValueError('invalid close')
        rows[k].append(r)
    head=f'📡 Παρακολούθηση • v{RELEASE}\n'
    end='\nΣυμπτώσεις στο ίδιο κερί, όχι πιθανότητες επιτυχίας ή εντολές.'
    batch=[];size=0;count=0
    def flush():
        if not batch:return
        deliver(head+'\n\n'.join(msg for msg,keys in batch)+end)
        accepted = sum(key.startswith('v3-classic|1D|') for _,keys in batch for key in keys)
        if accepted:
            print('CLASSIC_TELEGRAM_ACCEPTED',accepted,flush=True)
        for _,keys in batch:
            for key in keys:sent[key]=now.isoformat()
        save();batch.clear()
    previous=None
    for k in sorted(rows,key=lambda a:(a not in combos,a[2],tuple(r['Strategy'] for r in rows[a]),a)):
        tf,t,s,stamp=k
        ident='|'.join(k);keys=[];lines=[]
        if k in combos:
            names=combos[k]
            key='v3-multi|'+'+'.join(names)+'|'+ident
            if key not in sent:
                lines.append('🔥 Πολλαπλή ένδειξη: '+' + '.join(LABELS[x] for x in names))
                keys.append(key)
        for r in rows[k]:
            kind=r['Strategy']
            # Suppress standalone classic divergence alerts; retain combinations.
            if kind=='classic' and not standalone_classic:continue
            key='v3-'+kind+'|'+ident
            if key in sent or key in keys:continue
            label=LABELS[kind]
            if kind=='swing':label+=f" {r['Level']:.7g}"
            elif kind=='classic':
                direction = 'Ανοδική' if s=='LONG' else 'Καθοδική'
                points = 'Πυθμένες' if s=='LONG' else 'Κορυφές'
                cross = 'πάνω από' if s=='LONG' else 'κάτω από'
                label=(f"{direction} κλασική απόκλιση MACD (12, 26, 9)\n"
                       f"{points} {r['PriorDate']} → {r['PivotDate']}\n"
                       f"Τιμή {r['Prior']:.7g} → {r['Pivot']:.7g} | MACD {r['MACD1']:.7g} → {r['MACD2']:.7g}\n"
                       f"Στο κλείσιμο ο MACD πέρασε {cross} τη Signal.")
            elif kind=='hidden':label+=f" {r['Prior']:.7g} → {r['Pivot']:.7g}"
            elif kind=='ema3':label+=f" από {r['Origin'][:16]}"
            if r.get('H2Hook'):label+=' • Hook 2ωρου'
            lines.append(label);keys.append(key)
        if not keys:continue
        when=stamp[:16].replace('T',' ')+(' UTC' if tf=='H4' else '')
        title=f"{'🟢' if s=='LONG' else '🔴'} {t} • {s} • {tf} • {when}"
        if rows[k]:
            rec=rows[k][0]
            title+=f"\n{markets[rec['Market']]} • κλείσιμο {rec['Close']:.7g}"
        msg='\n'.join([title,*lines]);n=len(msg.encode('utf-16-le'))//2+2
        if n>3200:raise ValueError('observation too large')
        group=(tf,s,tuple(r['Strategy'] for r in rows[k]),k in combos)
        if group!=previous or size+n>3200:flush();size=0
        previous=group
        size+=n;batch.append((msg,keys));count+=len(keys)
    flush();print('V3_TELEGRAM_SENT',route,count,flush=True)
