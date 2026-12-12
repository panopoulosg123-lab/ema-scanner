import json
from datetime import datetime,timezone
from pathlib import Path
import pandas as pd
import requests
import streamlit as st
from security_engine import SecurityEngine

from scanner_version import VERSION, RELEASE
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
        if d.get('version')==VERSION and d.get('timeframe')==timeframe:return d
    except Exception:pass
    p=Path(__file__).parent/'data'/file
    if p.exists():
        d=json.loads(p.read_text())
        if d.get('version')==VERSION and d.get('timeframe')==timeframe:return d
    return None
st.set_page_config(page_title='Elliott EMA MACD Scanner',layout='wide')
st.title(f'Elliott / EMA / MACD Scanner · v{RELEASE}')
timeframe=st.radio('Χρονικό πλαίσιο',['1D','H4'],horizontal=True)
st.caption('Ολοκληρωμένα κεριά · EMA 8/21/50/200 · MACD 12/26/9 · έξι αγορές · Yahoo Finance')
if timeframe=='H4':st.caption('Ξεχωριστή τετράωρη σάρωση· τα μικρότερα κεριά στο κλείσιμο της συνεδρίασης συμπεριλαμβάνονται.')
guard=security_engine()
st.link_button('Νέα σάρωση μέσω GitHub Actions',WORKFLOW_URL.replace('hourly-scan.yml','official-h4-scan.yml') if timeframe=='H4' else WORKFLOW_URL)
if st.button('Ανανέωση αποθηκευμένων αποτελεσμάτων'):
    if guard.acquire('refresh',120):load_snapshot.clear()
    else:st.warning('Η ανανέωση περιορίζεται προσωρινά.')
data=load_snapshot(timeframe)
if data is None:st.info('Αναμένεται η πρώτη επιτυχής επίσημη σάρωση. Δεν εμφανίζονται παλαιά σήματα.')
else:
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(data['updated_at'])).total_seconds()/3600
    st.caption(f"Τελευταία σάρωση: {data['updated_at']} · {data['successful']}/{data['total']} διαθέσιμα · {len(data['errors'])} σφάλματα λήψης")
    if age>(8 if timeframe=='H4' else 30):st.warning('Παλαιότερο στιγμιότυπο — έλεγξε την τελευταία ροή GitHub.')
    cats=st.multiselect('Αγορές',MARKETS,default=MARKETS)
    side=st.selectbox('Κατεύθυνση',['ALL','LONG','SHORT'])
    only=st.checkbox('Μόνο ενεργά σήματα',value=True)
    search=st.text_input('Αναζήτηση ονόματος ή συμβόλου')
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
    st.subheader('Σήματα Elliott')
    rows=[]
    for r in data['rows']:
        if r['Market'] not in cats or (side!='ALL' and r['Direction']!=side) or (only and not r.get('Signal')):continue
        if search.lower() not in (r['Ticker']+' '+r['Name']).lower():continue
        s=r.get('Signal') or {}
        rows.append({**{k:v for k,v in r.items() if k not in ('Signal','Version','ScannedAt')},'Wave0':s.get('wave0'),'Wave1':s.get('wave1'),'Wave2':s.get('wave2'),'Stop':s.get('stop'),'TargetR':s.get('target_r'),'MaxBars':s.get('holding_bars'),'MACD rule':s.get('gate')})
    df=pd.DataFrame(rows)
    st.metric('Σήματα στο σύνολο της σάρωσης',sum(r.get('Signal') is not None for r in data['rows']))
    st.dataframe(df,hide_index=True,use_container_width=True)
    if len(df):st.download_button('Λήψη CSV',df.to_csv(index=False).encode('utf-8-sig'),f'elliott_macd_scan_{timeframe}.csv','text/csv')
    st.dataframe(pd.DataFrame(data['coverage']).T, use_container_width=True)
    st.info('Τα σήματα είναι ανάλυση στο κλείσιμο, όχι εκτελεσμένες συναλλαγές. Η πραγματική τιμή επόμενου ανοίγματος και το gap μπορεί να ακυρώσουν το σήμα.'+(' Η ημερήσια ιστορική επίδοση δεν ισχύει για H4.' if timeframe=='H4' else ' Η ιστορική επιτυχία 63,92% δεν εγγυάται μελλοντική επίδοση.'))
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
