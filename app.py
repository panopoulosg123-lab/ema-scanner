import json
from zipfile import ZipFile
from datetime import datetime,timezone
from pathlib import Path
import pandas as pd
import requests
import streamlit as st
from security_engine import SecurityEngine

from scanner_version import VERSION, RELEASE, READABLE_VERSIONS
from strategy_settings import SETTINGS, EXTRAS, enabled
from accumulation import LABELS as ACCUMULATIONS
from daily_context import NAMES as CONTINUATIONS
from historical_rules import proximity, BETA, FX
from scanner_catalog import FEEDS,catalog,visible,setups,frames
from v3_signals import LABELS
SNAPSHOT_URL='https://raw.githubusercontent.com/panopoulosg123-lab/ema-scanner/main/data/latest.json'
WORKFLOW_URL='https://github.com/panopoulosg123-lab/ema-scanner/actions/workflows/hourly-scan.yml'
MARKETS=['US Stocks','Greek Stocks','US ETFs','Commodities','Crypto','Forex']
@st.cache_resource
def security_engine():return SecurityEngine()
@st.cache_data(ttl=120,show_spinner=False)
def load_snapshot(timeframe='1D'):
    file='latest_h4.json' if timeframe=='H4' else 'latest.json'
    try:
        r=requests.get(SNAPSHOT_URL.replace('latest.json',file),timeout=12,headers={'Cache-Control':'no-cache'});r.raise_for_status();d=r.json()
        if d.get('version') in READABLE_VERSIONS and d.get('timeframe')==timeframe:return d
    except Exception:pass
    p=Path(__file__).parent/'data'/file
    if p.exists():
        d=json.loads(p.read_text())
        if d.get('version') in READABLE_VERSIONS and d.get('timeframe')==timeframe:return d
    return None
@st.cache_data(ttl=120,show_spinner=False)
def load_feed(feed):
    file=f'latest_{feed}.json'
    try:
        r=requests.get(SNAPSHOT_URL.replace('latest.json',file),timeout=5)
        r.raise_for_status()
        d=r.json()
        if 'checked' in d:return d
    except (requests.RequestException, OSError, ValueError):pass
    p=Path(__file__).parent/'data'/file
    return json.loads(p.read_text()) if p.exists() else None

st.set_page_config(page_title='Elliott EMA MACD Scanner',layout='wide')
st.title(f'Elliott / EMA / MACD Scanner · v{RELEASE}')
timeframe=st.radio('Χρονικό πλαίσιο',['1D','H4'],horizontal=True)
st.caption('Ολοκληρωμένα κεριά · EMA 8/21 · SMA 50/200 · MACD 12/26/9 · έξι αγορές · Yahoo Finance')
if timeframe=='H4':st.caption('Ξεχωριστή τετράωρη σάρωση· τα μικρότερα κεριά στο κλείσιμο της συνεδρίασης συμπεριλαμβάνονται.')
with st.sidebar.expander('Ρυθμίσεις στρατηγικών'):
    st.caption('Οι αλλαγές στο strategies.json του main ισχύουν από την επόμενη σάρωση. off = ανενεργό · dashboard = μόνο προβολή · telegram = προβολή και αποστολή.')
    st.link_button('Επεξεργασία στο GitHub','https://github.com/panopoulosg123-lab/ema-scanner/edit/main/strategies.json')
    st.json(SETTINGS)
with st.expander('Πλήρης κατάλογος στρατηγικών και κανόνων'):
    st.caption('Η λίστα δείχνει τις ρυθμίσεις του σαρωτή, ακόμη και χωρίς σήματα. Η ιστορική απόδοση δεν περιορίζει την εμφάνιση. Οι διασπάσεις Squeeze και EMA Synod ακολουθούν τον αντίστοιχο διακόπτη.')
    st.dataframe(pd.DataFrame(catalog()),hide_index=True)
    st.caption('Δομή και αποκλίσεις 1D · ' + ' · '.join(BETA))
    st.caption('Forex 1D · ' + ' · '.join(FX))
    st.link_button('Ενότητες 3–5 • Παράμετροι και εκκρεμότητες', 'https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/System-3-5-GR.pdf')
    st.link_button('Νέα χαρακτηριστικά 4.2.0','https://github.com/panopoulosg123-lab/ema-scanner/releases/tag/v4.2.0')
    st.link_button("ROBLOX 2.6 και 2.7 • Κανόνες", "https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/Roblox-26-GR.pdf")
    st.link_button('Bullish και Bearish Continuation · PDF','https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/EMA-Continuation-GR.pdf')
    st.link_button('1.7 Διασπάσεις · PDF','https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/EMA-Breakout-17-GR.pdf')
    st.link_button('Συσσωρεύσεις 1.8 και 1.9 · PDF','https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/EMA-Accumulation-18-19-GR.pdf')
    st.link_button('Τριπλές σύνοδοι και MATCH · ισχύοντες κανόνες','https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/EMA-triple-v3-GR.pdf')
    st.link_button('Εγχειρίδιο παραμέτρων 4.1.0','https://github.com/panopoulosg123-lab/ema-scanner/blob/main/Emma%20Scanner/EMA-Scanner-v4.1.0-GR.pdf')
guard=security_engine()
st.link_button('Νέα σάρωση μέσω GitHub Actions',WORKFLOW_URL.replace('hourly-scan.yml','official-h4-scan.yml') if timeframe=='H4' else WORKFLOW_URL)
if st.button('Ανανέωση αποθηκευμένων αποτελεσμάτων'):
    if guard.acquire('refresh',120):load_snapshot.clear();load_feed.clear()
    else:st.warning('Η ανανέωση περιορίζεται προσωρινά.')
archive=Path(__file__).parent/'releases/v4.1.0-scan.zip'
review=archive.exists() and st.toggle('Προβολή αποθηκευμένης σάρωσης ελέγχου 4.1.0 · 25/12/2026 UTC',value=False)
def archived(file):
    with ZipFile(archive) as z:
        return json.loads(z.read(file))
if review:
    st.warning('Αρχείο ελέγχου της 25/12/2026. Κάθε ροή έχει τη δική της ώρα. Απενεργοποίησε την προβολή αρχείου για τα τελευταία αποτελέσματα.')
    data=archived('latest_h4.json' if timeframe=='H4' else 'latest.json')
else:
    data=load_snapshot(timeframe)
if timeframe == '1D' and not review:
    with st.expander('Αρχείο προηγούμενων κανόνων · Σύνοδοι και Pullback · 25/12/2026'):
        sample=json.loads((Path(__file__).parent/'releases/ma-2026-12-25.json').read_text())
        st.caption(f"Αποθηκευμένα ημερήσια δεδομένα Yahoo έως 25/12/2026 · {sample['checked']} από {sample['total']} προϊόντα με επαρκή στοιχεία. Χωριστά από την τελευταία σάρωση και τα φίλτρα της.")
        st.write('Σύνοδοι στο τελευταίο διαθέσιμο κλείσιμο ανά σύμβολο · απόσταση έως 1%')
        for size,title in [(2,'EMA8 / EMA21'),(3,'EMA8 / EMA21 / SMA50')]:
            group=[r for r in setups(sample) if r['Size']==size]
            st.caption(f'{title} · {len(group)} σήματα')
            st.dataframe(pd.DataFrame(group).drop(columns=['Flips','Bias']),hide_index=True)
        st.write('Pullback στα τελευταία 20 κλεισίματα · Age 0 για το τελευταίο κερί')
        st.dataframe(pd.DataFrame(sample['pullbacks']),hide_index=True)
if data is None:st.info('Αναμένεται η πρώτη επιτυχής επίσημη σάρωση. Δεν εμφανίζονται παλαιά σήματα.')
else:
    if data['version']!=VERSION:
        st.warning(f"Εμφανίζεται παλαιότερη σάρωση {data['version']}. Αναμένεται νέα σάρωση {RELEASE}.")
    elif data.get('settings')!=SETTINGS:
        st.warning('Οι τρέχουσες ρυθμίσεις διαφέρουν από εκείνες της σάρωσης.')
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(data['updated_at'])).total_seconds()/3600
    st.caption(f"Τελευταία σάρωση: {data['updated_at']} · {data['successful']}/{data['total']} διαθέσιμα · {len(data['errors'])} εξαιρέσεις")
    if not review and age>(8 if timeframe=='H4' else 30):st.warning('Παλαιότερο στιγμιότυπο — έλεγξε την τελευταία ροή GitHub.')
    cats=st.multiselect('Αγορές',MARKETS,default=MARKETS)
    side=st.selectbox('Κατεύθυνση',['ALL','LONG','SHORT','NEUTRAL'])
    only=st.checkbox('Μόνο ενεργά σήματα',value=True)
    search=st.text_input('Αναζήτηση ονόματος ή συμβόλου')
    symbols={r['Ticker']:r['Name'] for r in data['rows']}
    if 'profiles' in data:
        with st.expander('EMA 8/21 · απόσταση MATCH'):
            st.caption('Απόσταση ως ποσοστό του EMA21. Η αλλαγή ορίου επηρεάζει μόνο την προβολή. Τα όρια είναι σε ποσοστιαίες μονάδες.')
            st.caption('1D με ένα και τρία έτη ιστορικού, 1W με λήξη Παρασκευή.' if timeframe=='1D' else 'H4 UTC με τέσσερις πλήρεις ώρες. Η επίσημη σάρωση H4 ακολουθεί τις συνεδριάσεις.')
            left,right=st.columns(2)
            limit=left.number_input('Μέγιστη απόσταση (%)',0.,10.,0.10,0.01,format='%.2f')
            choices=st.multiselect('Κατάσταση απόστασης',['MATCH','OUT'],default=['MATCH','OUT'])
            profiles=[dict(r,Status=proximity(r['Distance'],limit)) for r in visible(data['profiles'],cats,side,search,symbols)]
            selected_profiles=[r for r in profiles if r['Status'] in choices]
            st.caption(f"Εντός ορίου {sum(r['Status']=='MATCH' for r in profiles)} · Στην επιλογή {len(selected_profiles)}")
            if selected_profiles:
                table=pd.DataFrame(selected_profiles).sort_values('Distance')
                if not review:
                    table=table.drop(columns=['Cross'],errors='ignore')
                    if 'Alert' in table:
                        table.loc[table.Alert.isin(['LONG warning','SHORT warning','LONG confirmed','SHORT confirmed']),'Alert']=None
                st.dataframe(table,hide_index=True)
                st.download_button('CSV αποστάσεων EMA',table.to_csv(index=False).encode('utf-8-sig'),f'EMA-{timeframe}.csv')
            else:st.info('Δεν υπάρχουν διαθέσιμες μετρήσεις για τα φίλτρα.')
        if timeframe=='1D':
            st.subheader('Δομή, αποκλίσεις και Forex · 1D')
            options41=list(BETA)+['FX '+name for name in FX]
            chosen=st.multiselect('Κανόνες δομής και Forex',options41,default=options41)
            events=[r for r in visible(data['legacy_hits'],cats,side,search,symbols) if r['Strategy'] in chosen]
            if events:st.dataframe(pd.DataFrame(events),hide_index=True)
            else:st.caption('Δεν υπάρχουν σήματα για τα επιλεγμένα φίλτρα.')
        if data.get('legacy_errors'):
            with st.expander('Σφάλματα πρόσθετων ελέγχων EMA, δομής και Forex'):
                st.json(data['legacy_errors'])
    st.subheader('Ανεξάρτητες σαρώσεις · όλα τα πλαίσια')
    for feed,keys in FEEDS.items():
        snap=archived(f'latest_{feed}.json') if review else load_feed(feed)
        title=' / '.join(CONTINUATIONS.get(k,k) for k in keys)
        if feed == 'structure' and not review:
            st.caption('1D · Τελευταία 20 κλεισίματα. Age 0 = νέο σήμα. ACTIVE σε ισχύ · CONFLICT αντίθετες ενδείξεις · INVALIDATED υπέρβαση ορίου σε κλείσιμο. Το Stage διατηρείται ως ιστορικό.')
            st.caption('Level = διάσπαση ή EMA21 κατά το Continuation. Close = κλείσιμο AsOf. MACD 12/26 σε προσαρμοσμένες τιμές, με Signal EMA9 και συγκριτικά SMA9.')
        if not snap:
            st.caption(title+' · αναμονή πρώτης δημοσίευσης')
            continue
        hits=visible(snap['rows'],cats,side,search,symbols)
        if feed=="structure" and not review:
            st.caption("Continuation 1D · αυστηρή σειρά EMA8/EMA21/SMA50 σε όλη τη διόρθωση. Η τιμή επιτρέπεται να διαπεράσει τον SMA50.")
            hits=[r for r in hits if r["Strategy"]=="structure" or (r["Strategy"] in CONTINUATIONS and "CorrectionStart" in r)]
            hits=[dict(r,Strategy=CONTINUATIONS.get(r["Strategy"],r["Strategy"])) for r in hits]
            if hits:
                st.download_button("CSV δομής και Continuation",pd.DataFrame(hits).to_csv(index=False).encode("utf-8-sig"),"continuation.csv")
        st.caption(f"{title} · {snap['updated_at']} · {snap['checked']}/{snap['total']} ελέγχθηκαν · {len(hits)} εμφανίζονται")
        if hits:st.dataframe(pd.DataFrame(hits),hide_index=True)
    if timeframe=="1D" and not review:
        st.subheader("Συσσωρεύσεις 1.8 και 1.9")
        st.caption("Εύρος έως 0,50% · απόλυτη μέση ημερήσια μεταβολή έως 0,10% σε 10 συνεδριάσεις. Στην 1.9 ο SMA50 φιλτράρει την κατεύθυνση.")
        if "accumulations" not in data:
            st.info("Αναμονή νέας σάρωσης για τις συσσωρεύσεις.")
        else:
            acc=visible(data["accumulations"],cats,side,search,symbols)
            for key,label in ACCUMULATIONS.items():
                group=[r for r in acc if r["Strategy"]==key]
                st.write(f"{label} · {len(group)}")
                if group:
                    table=pd.DataFrame(group).drop(columns="Strategy")
                    st.dataframe(table,hide_index=True)
                    st.download_button("CSV "+label,table.to_csv(index=False).encode("utf-8-sig"),key+".csv")
    st.subheader('Squeeze και σύνοδοι EMA' if timeframe=='1D' else 'Squeeze H4')
    st.caption('Η πλέξη EMA8, EMA21 και SMA50 είναι ουδέτερη (NEUTRAL). Η κατεύθυνση ακολουθεί τον SMA50. LONG με πτωτικούς EMA από πάνω, SHORT με ανοδικούς EMA από κάτω. Η πρώτη διάσπαση του εύρους με κλείσιμο εντός πέντε κεριών καταγράφεται χωριστά.')
    hits=visible(setups(data),cats,side,search,symbols)
    if not review:
        if timeframe=='1D' and data.get('synod_rules')!='triple-v3':
            hits=[r for r in hits if not r['Strategy'].startswith('EMA Synod')]
            st.info('Τριπλές σύνοδοι EMA8/21/SMA50 · αναμονή πρώτης σάρωσης με τους νέους κανόνες.')
    if timeframe=="1D" and not review:
        st.caption("Η 1.7 καλύπτει και τις 1.8/1.9. Στη στήλη Setup φαίνονται οι ημερομηνίες και τα επίπεδα που διασπάστηκαν.")
        if not data.get("accumulation_breakouts"):
            st.info("Αναμονή σάρωσης με διασπάσεις από συσσωρεύσεις.")
        else:
            breaks=[r for r in hits if r.get("Source")]
            if breaks:
                st.download_button("CSV 1.7 από 1.8/1.9",pd.DataFrame(breaks).to_csv(index=False).encode("utf-8-sig"),"breakouts-17.csv")
    if hits:st.dataframe(pd.DataFrame(hits),hide_index=True)
    elif 'setup_breakouts' not in data:st.caption('Αναμονή νέας σάρωσης με διασπάσεις.')
    else:st.caption('Δεν υπάρχουν μοτίβα για τα επιλεγμένα φίλτρα.')
    if "system_events" in data:
        st.subheader("Confluence · Squeeze · Elliott phases")
        st.caption(f"Έλεγχος {data['system_checked']} συμβόλων · σφάλματα {len(data['system_errors'])}")
        if data.get("system_coverage"):
            st.caption(" · ".join(f"{tf} {n}/{data['batch_total']}" for tf,n in data["system_coverage"].items()))
        families=st.multiselect("Οικογένειες",["confluence","squeeze_cycle","elliott_phases"])
        intervals=st.multiselect("Πλαίσια ενδείξεων",["H4","1D","1W","1M","MTF"])
        view=st.radio("Κατάσταση ενδείξεων", ["Μεταβολές","Ενεργές συμπτώσεις","Συμπιέσεις και Release"], horizontal=True)
        items=data["system_events"]
        if view=="Ενεργές συμπτώσεις":
            items=[dict(row,Strategy="confluence",Market=data["system_book"][row["Ticker"]][timeframe]["market"],
                        Timeframe=row["Scope"]) for row in data["system_active"]]
        elif view=="Συμπιέσεις και Release":
            items=[dict(Ticker=t,Timeframe=tf,Direction="NEUTRAL",Strategy="squeeze_cycle",
                        Date=q["bars"][-1],Market=q["market"],Length=q["length"],Watch=q["watch"])
                   for t,states in data["system_book"].items() for tf,q in states.items()
                   if q["length"]>=5 or q["watch"]]
        observations=[r for r in visible(items,cats,side,search,symbols)
                      if (not families or r["Strategy"] in families)
                      and (not intervals or r["Timeframe"] in intervals)]
        table=pd.DataFrame(observations)
        st.dataframe(table)
        st.download_button("CSV ενδείξεων",table.to_csv(index=False).encode("utf-8-sig"),"system-events.csv")
    if 'extensions' in data or not review:
        st.subheader('Πρόσθετες στρατηγικές · έρευνα')
        if timeframe == "1D":
            st.caption("2.5 · Η διαφωνία MACD και οι κινητοί είναι πληροφοριακά στοιχεία. Το Hook ενεργοποιείται ανεξάρτητα.")
            st.caption("Wave Degree · μηνιαία κατεύθυνση, εβδομαδιαία κύματα, ημερήσια ενεργοποίηση. Στο degree_5_exhaustion η κατεύθυνση αφορά την πιθανή αναστροφή.")
        if data.get('extension_errors'):
            with st.expander('Σφάλματα πρόσθετων στρατηγικών'):
                st.json(data['extension_errors'])
        rows=visible(data.get('extensions',[]),cats,side,search,symbols)
        rows=[r for r in rows if r["Strategy"] not in ("ema_breakout","breakout_hook_ma")]
        if not review:
            rows=[r for r in rows if r["Strategy"] not in ("ema_warning","ema_confirmed")]
        if timeframe == "1D":
            selected_frames = st.multiselect("Χρονικά πλαίσια πρόσθετων σημάτων", ["1D","1W","1M"], default=["1D","1W","1M"])
            rows = [r for r in rows if r["Timeframe"] in selected_frames]
        options=sorted({k for k in EXTRAS if timeframe in frames(k) and (review or enabled(k))} | {r['Strategy'] for r in rows})
        if options:
            if not review:
                st.caption('Σήματα ανά στρατηγική μετά τα φίλτρα αγοράς, κατεύθυνσης και συμβόλου. Το 1D περιλαμβάνει εβδομαδιαίες και μηνιαίες ενδείξεις. Δείτε τη στήλη Timeframe στο CSV.')
                summary=[]
                for key in options:
                    found=[r for r in rows if r['Strategy']==key]
                    checked='extensions' in data and data.get('settings',{}).get(key) in ('dashboard','telegram')
                    status='Αναμονή σάρωσης' if not checked else 'Μερικός έλεγχος' if data.get('extension_errors') or data.get('errors') else 'Ελέγχθηκε'
                    summary.append({'Στρατηγική':key,'Πλαίσιο':frames(key).removesuffix(' / H4') if timeframe=='1D' else 'H4',
                                    'LONG':sum(r['Direction']=='LONG' for r in found) if checked else None,
                                    'SHORT':sum(r['Direction']=='SHORT' for r in found) if checked else None,
                                    'Κατάσταση':status})
                st.dataframe(pd.DataFrame(summary),hide_index=True)
            selected=st.multiselect('Προβολή στρατηγικών',options,default=options)
            table=pd.DataFrame([r for r in rows if r['Strategy'] in selected])
            if table.empty:st.caption('Κανένα σήμα για την επιλογή.')
            else:
                st.dataframe(table)
            st.download_button('CSV πρόσθετων στρατηγικών',table.to_csv(index=False),f'extras-{timeframe}.csv')
        else:st.caption('Δεν υπάρχουν πρόσθετα σήματα για τα επιλεγμένα φίλτρα.')
    st.subheader('Ευκαιριακές είσοδοι MACD Hook')
    st.caption('Ανεξάρτητη παρακολούθηση χωρίς διασταύρωση ή φίλτρα Elliott και τάσης. Το 1D περιλαμβάνει και το τελευταίο κλεισμένο εβδομαδιαίο κερί. Οι ώρες H4 είναι UTC.')
    st.caption('Ξεχωριστές ειδοποιήσεις Telegram για κάθε νέο Hook. Η μέση καθαρή απόδοση του αυτόνομου Hook στο ιστορικό τεστ ήταν αρνητική και στα τρία χρονικά πλαίσια.')
    if 'opportunities' not in data:
        st.info('Αναμονή πρώτης σάρωσης Hook.')
    else:
        hooks=[q for q in data['opportunities'] if q['Market'] in cats and side in ('ALL',q['Direction']) and search.lower() in q['Ticker'].lower()]
        if hooks:
            hf=pd.DataFrame(hooks)
            st.dataframe(hf,hide_index=True,use_container_width=True)
            st.download_button('Λήψη Hook CSV',hf.to_csv(index=False).encode('utf-8-sig'),f'macd_hook_{timeframe}.csv','text/csv')
        else:st.caption('Δεν βρέθηκε Hook στην τελευταία σάρωση με τις τρέχουσες επιλογές.')
    if timeframe=='H4' or 'indications' in data:
        if timeframe=='1D':
            st.subheader('Κλασική απόκλιση MACD στο ημερήσιο')
            st.caption('Σύγκριση των δύο τελευταίων κορυφών ή πυθμένων, ανεξάρτητα από το πρόσημο του MACD. Η ημερομηνία σήματος είναι το κλείσιμο με διασταύρωση MACD και Signal.')
            if data.get('classic_errors'):
                st.warning(f"Ο έλεγχος απόκλισης απέτυχε για {len(data['classic_errors'])} τίτλους.")
        else:
            st.subheader('Αυτόνομες ενδείξεις τετραώρου')
            st.caption('Η κρυφή απόκλιση και η διάσπαση σημείου που όρισε ο MACD δεν χρειάζονται Elliott. Ο συγχρονισμός χρησιμοποιεί εβδομάδα, ημέρα, 4ωρο και 2ωρο. Η επιβεβαίωση EMA ελέγχει τα τρία προηγούμενα κεριά.')
            if data.get('context_errors'):
                st.warning(f"Ελλιπής έλεγχος πολλαπλών χρονικών πλαισίων σε {len(data['context_errors'])} τίτλους.")
        vv=[{**r,'Strategy':LABELS.get(r['Strategy'],r['Strategy'])} for r in data.get('indications',[]) if
            r['Market'] in cats and side in ('ALL',r['Direction']) and search.lower() in r['Ticker'].lower()]
        if vv:
            vf=pd.DataFrame(vv)
            st.dataframe(vf,hide_index=True,use_container_width=True)
            st.download_button('Λήψη ενδείξεων CSV',vf.to_csv(index=False).encode('utf-8-sig'),f'observations_{timeframe.lower()}.csv','text/csv')
        else:st.caption('Δεν υπάρχουν νέες ενδείξεις στην τελευταία παρτίδα με αυτά τα φίλτρα.')
    names={q['Ticker']:q['Market'] for q in data['rows']+data.get('opportunities',[])+data.get('indications',[])}
    combos=[r for r in data.get('combinations',[]) if names.get(r['Ticker']) in cats and side in ('ALL',r['Direction']) and search.lower() in r['Ticker'].lower()]
    if combos:
        st.subheader('Πολλαπλές ενδείξεις στο ίδιο κερί')
        st.dataframe(pd.DataFrame(combos),hide_index=True,use_container_width=True)
    stats=[r for r in data.get('forward_stats',[]) if r['Market'] in cats and side in ('ALL',r['Direction'])]
    if stats:
        with st.expander('Αποτελέσματα παρακολούθησης από την έκδοση 3.0'):
            st.caption('Ανά αγορά και κατεύθυνση, ανεξάρτητα από αναζήτηση τίτλου. Μόνο καταγεγραμμένα σήματα. Υποθετική είσοδος στο επόμενο άνοιγμα, κόστος 0,30%. Οι συνδυασμοί μετρούν την απόδοση 20 κεριών, όχι συναλλαγές λογαριασμού.')
            sf=pd.DataFrame(stats)
            st.dataframe(sf,hide_index=True,use_container_width=True)
            st.download_button('Λήψη στατιστικών CSV',sf.to_csv(index=False).encode('utf-8-sig'),f'forward_{timeframe}.csv','text/csv')
    st.subheader('Σήματα Elliott')
    st.caption('Και οι δύο κατευθύνσεις ανά αγορά. Οι έξι πρόσθετες κατευθύνσεις παρακολούθησης είχαν ως ομάδα αρνητική μέση απόδοση στην ιστορική δοκιμή 1D και H4.')
    rows=[]
    for r in data['rows']:
        if r['Market'] not in cats or (side!='ALL' and r['Direction']!=side) or (only and not r.get('Signal')):continue
        if search.lower() not in (r['Ticker']+' '+r['Name']).lower():continue
        s=r.get('Signal') or {}
        rows.append({**{k:v for k,v in r.items() if k not in ('Signal','Version','ScannedAt')},'Νέα κατεύθυνση':s.get('additional'),'Wave0':s.get('wave0'),'Wave1':s.get('wave1'),'Wave2':s.get('wave2'),'Stop':s.get('stop'),'TargetR':s.get('target_r'),'MaxBars':s.get('holding_bars'),'MACD rule':s.get('gate')})
    df=pd.DataFrame(rows)
    st.metric('Σήματα Elliott στο σύνολο της σάρωσης',sum(r.get('Signal') is not None for r in data['rows']))
    st.dataframe(df,hide_index=True,use_container_width=True)
    if len(df):st.download_button('Λήψη CSV',df.to_csv(index=False).encode('utf-8-sig'),f'elliott_macd_scan_{timeframe}.csv','text/csv')
    st.dataframe(pd.DataFrame(data['coverage']).T, use_container_width=True)
    st.info('Τα σήματα είναι ανάλυση στο κλείσιμο, όχι εκτελεσμένες συναλλαγές. Η πραγματική τιμή επόμενου ανοίγματος και το gap μπορεί να ακυρώσουν το σήμα.'+(' Η ημερήσια ιστορική επίδοση δεν ισχύει για H4.' if timeframe=='H4' else ' Καμία ιστορική επίδοση δεν εγγυάται μελλοντικό αποτέλεσμα.'))
if st.query_params.get('admin')=='preview' and not st.session_state.get('decoy_seen'):
    guard.decoy();st.session_state['decoy_seen']=True;st.info('Preview unavailable.')
with st.sidebar.expander('Security Dashboard'):
    counts,_=guard.snapshot()
    st.write('Περιορισμένες σαρώσεις:',counts.get('scan_limited',0))
    st.write('Περιορισμένες ανανεώσεις:',counts.get('refresh_limited',0))
    st.write('Προσβάσεις δοκιμαστικού δολώματος:',counts.get('decoy_access',0))
try:
    token=st.secrets.get('SECURITY_TELEGRAM_BOT_TOKEN');chat=st.secrets.get('SECURITY_TELEGRAM_CHAT_ID')
    if token and chat and guard.alert_due():
        requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':'EMA SECURITY: repeated limited operations or decoy access. Review dashboard.'},timeout=3).raise_for_status()
except Exception:pass
