"""Small integration test, using raw data in memory and Telegram doubles only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os,json
from datetime import datetime,timezone
import pandas as pd
import official_h4 as h
import official_scanner as day
import telegram_alerts as t1
import telegram_h4 as t4
from scanner_version import VERSION
from v3_signals import context
import signal_history as tr

def main():
    universe=json.loads(day.UNIVERSE.read_text())
    # Small, diverse sample. Never write into a real checkout's data folder.
    chosen=set('AAPL MSFT NVDA SPY QQQ DIA GLD EURUSD=X GBPUSD=X USDJPY=X BTC-USD ETH-USD SOL-USD GC=F SI=F CL=F PPC.AT ETE.AT TPEIR.AT'.split())
    items=[x for x in universe if x['ticker'] in chosen]
    assert set(r['market'] for r in items)==set(day.CONFIG['markets'])
    out=Path('demo_snapshots').resolve();out.mkdir(exist_ok=True)
    cwd=Path.cwd()
    with TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            # One daily shard with the selected subset.
            extra=[x for x in universe if x['ticker'] not in chosen]
            stride=(len(universe)+len(items)-1)//len(items)
            pool=iter(items);rest=iter(extra)
            ordered=[next(pool) if i%stride==0 else next(rest) for i in range(len(universe))]
            Path('official_universe.json').write_text(json.dumps(ordered))
            day.scan_shard(0,stride)
            p=Path('shards/shard-0.json');q=json.loads(p.read_text());q['count']=1
            p.write_text(json.dumps(q));Path('official_universe.json').write_text(json.dumps(items))
            day.merge(1)
            h.plan(True);h.scan(0);h.merge()
            for mod,file in [(t1,'latest'),(t4,'latest_h4')]:
                path=Path(f'data/{file}.json')
                snapshot=json.loads(path.read_text())
                assert snapshot['version']==VERSION and len(snapshot['rows'])>=len(items)*.7
                print('DRY_RUN',file,snapshot['successful'],len(items),snapshot.get('context_errors',[]))
                with patch.dict(os.environ,TELEGRAM_BOT_TOKEN='fake',TELEGRAM_CHAT_ID='fake'),patch.object(mod,'send') as sender:
                    mod.main();n=sender.call_count;mod.main();assert n and n==sender.call_count
                (out/(file+'.json')).write_bytes(path.read_bytes())
            tm=h.now_utc()
            for t,m in [('BTC-USD','Crypto'),('AAPL','US Stocks')]:
                ss=h.schedule(m,tm) if m in h.EQUITY else None
                f,raw=h.download(t,m,tm,ss,include_raw=True)
                two=h.aggregate(raw,m,tm,ss,hours=2)
                d=h.base.legacy.download(t,(tm+pd.Timedelta(days=1)).date().isoformat())
                a=context(d,two,ss,f.index[-1])
                assert a['dt'][-1]<=f.index[-1] and a['it'][-1]<=f.index[-1]
                print('CONTEXT',t,len(f),len(two),len(d),a['dt'][-1])
        finally:os.chdir(cwd)
if __name__=='__main__':main()
