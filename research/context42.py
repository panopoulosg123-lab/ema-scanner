"""Run from repository with PYTHONPATH=. and adjusted Yahoo CSV folder argument."""
from daily_context import indicators, continuations, assessment
from structure_reversal import reversals
from multiprocessing import Pool
from pathlib import Path
import pandas as pd
import json, sys

def replay(t):
    path = Path(sys.argv[1]) / (t + '.csv')
    if not path.exists():
        return None
    f = pd.read_csv(path, index_col=0, parse_dates=True).loc["2019":"2026-12-24"]
    f = f[(f[['Open','High','Low','Close']]>0).all(axis=1) & (f.High>=f.Low)]
    if len(f)<200 or f.index[-1]<pd.Timestamp('2026-12-20'):
        return None
    d = indicators(f)
    rows = []
    for e in reversals(f) + continuations(f,d):
        if e['date'][:10]<'2021-12-25':
            continue
        i = f.index.get_loc(pd.Timestamp(e['date']))
        s = 1 if e['direction']=='LONG' else -1
        ctx = assessment(f,d,e,i)
        r = 100*s*(f.Close.iloc[i+20]/f.Open.iloc[i+1]-1)-.2 if i+20<len(f) else None
        rows.append([t,e['date'][:10],e.get('strategy',e['stage']),e['direction'],ctx['Status'],r])
    return rows

if __name__=='__main__':
    items = json.loads(Path('official_universe.json').read_text())
    with Pool(4) as p:
        results = p.map(replay,[x['ticker'] for x in items])
    print('eligible',sum(x is not None for x in results))
    a = pd.DataFrame([r for batch in results if batch for r in batch],
                     columns=['Ticker','Date','Rule','Direction','Status','Net20'])
    print(a.query("Ticker in ['AJG','PHI'] and Date=='2026-12-24'"))
    out = a.groupby(['Rule','Direction','Status']).Net20.agg(['size','count','mean','median'])
    print(out)
    out.to_csv('releases/continuation-check.csv')
