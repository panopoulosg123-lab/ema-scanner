"""Research-only shared cash ledger. Input: chronological executable events in EUR.
Each row: strategy, asset, entry_time, exit_time, side (+1/-1), entry, exit.
Prices must be EUR-converted and adjusted consistently. No future-dependent selection.
This is a realized-cash ledger, not a mark-to-market drawdown calculator.
"""
import argparse
import json
import pandas as pd

def simulate(events, initial=10000., fraction=.05, fee=.002):
    required={'strategy','asset','entry_time','exit_time','side','entry','exit'}
    if not required.issubset(events.columns):
        raise ValueError(f"Missing columns: {required-set(events.columns)}")
    f=events.copy()
    for c in ('entry_time','exit_time'):
        f[c]=pd.to_datetime(f[c],utc=True,errors='raise')
    if f[['entry_time','exit_time','entry','exit','side']].isna().any().any():
        raise ValueError('Missing event values')
    if ((f.exit_time<=f.entry_time)|(f.entry<=0)|(f.exit<=0)|(~f.side.isin([-1,1]))).any():
        raise ValueError('Invalid event')
    f=f.drop_duplicates(subset=['strategy','asset','entry_time','side'])
    f=f.sort_values(['entry_time','strategy','asset','side'])
    cash=initial
    active=[]
    trades=[]
    rejected=0
    def settle(t):
        nonlocal cash,active
        remaining=[]
        for p in active:
            if p['exit_time']<t:
                cash+=p['stake']+p['pnl']
                trades.append(p)
            else:
                remaining.append(p)
        active=remaining
    for t,group in f.groupby('entry_time',sort=True):
        settle(t)
        # Equal allocation at simultaneous entries; reserve short collateral too.
        equity=cash+sum(p['stake'] for p in active)
        stake=min(equity*fraction,cash/len(group))
        if stake<=0:
            rejected+=len(group)
            continue
        for row in group.itertuples(index=False):
            pnl=stake*(row.side*(row.exit/row.entry-1)-fee)
            cash-=stake
            active.append(dict(strategy=row.strategy,asset=row.asset,exit_time=row.exit_time,stake=stake,pnl=pnl))
    settle(pd.Timestamp.max.tz_localize('UTC'))
    wins=sum(p['pnl']>0 for p in trades)
    gross_profit=sum(max(p['pnl'],0) for p in trades)
    gross_loss=sum(max(-p['pnl'],0) for p in trades)
    return dict(initial=initial,final=cash,return_pct=100*(cash/initial-1),trades=len(trades),rejected=rejected,win_pct=100*wins/len(trades) if trades else None,profit_factor=gross_profit/gross_loss if gross_loss else None,drawdown=None,limitations=['Realized ledger only; mark-to-market and short margin/liquidation model required before portfolio validation.','Input adapters and point-in-time universe must be independently validated.'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('events')
    args=p.parse_args()
    print(json.dumps(simulate(pd.read_csv(args.events)),indent=2))
