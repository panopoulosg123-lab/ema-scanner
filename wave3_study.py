"""Run python wave3_study.py CACHE_DIR OUTPUT_DIR [--pilot] on daily CSVs."""
import json
import sys
from pathlib import Path
import pandas as pd
from wave3_daily import events

PILOT = "PEP AAPL MSFT NVDA AMZN META JPM XOM WMT DIS INTC CSCO KO ABBV AMD TSLA GS V MA JNJ".split()


def run(cache, out, pilot, degree=False):
    detector = events
    if degree:
        from wave_degree import events as detector
    out.mkdir(exist_ok=True, parents=True)
    symbols = PILOT if pilot else sorted({r['ticker'] for r in json.loads(
        Path(__file__).with_name('official_universe.json').read_text())})
    rows, coverage = [], []
    for ticker in symbols:
        path = cache / (ticker + '.csv')
        if not path.exists():
            coverage.append((ticker, None, None, 0))
            continue
        f = pd.read_csv(path, index_col=0, parse_dates=True).loc[:'2026-12-24']
        if f.empty:
            coverage.append((ticker, None, None, 0))
            continue
        coverage.append((ticker, f.index[0], f.index[-1], len(f)))
        f = f.loc['2019-01-01':] if not pilot else f
        for i, side, key in detector(f):
            if f.index[i] < pd.Timestamp('2021-12-25') and not (
                    pilot and ticker == 'PEP' and "2018-05" <= str(f.index[i])[:7] <= "2020-03"):
                continue
            row = dict(ticker=ticker, date=f.index[i], strategy=key, side=side)
            for h in (5,10,20,60):
                if i+h < len(f) and f.Open.iloc[i+1] > 0:
                    row[str(h)] = side*(f.Close.iloc[i+h]/f.Open.iloc[i+1]-1)-.002
            rows.append(row)
    pd.DataFrame(coverage, columns=['ticker','first','last','bars']).to_csv(out/'coverage.csv',index=False)
    df = pd.DataFrame(rows)
    df.to_csv(out/'events.csv', index=False)
    summary = df.groupby(['strategy','side'])[['5','10','20','60']].agg(['count','mean'])
    summary.to_csv(out/'summary.csv')
    if degree:
        df.groupby(["strategy","side"])[["5","10","20","60"]].median().to_csv(out/"medians.csv")
    print(len(symbols),len(rows),summary.to_string())


if __name__ == '__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),'--pilot' in sys.argv, '--degree' in sys.argv)
