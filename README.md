# Elliott / EMA / MACD scanner v2.0.0

## Independent MACD Hook notifications

The scanner now sends independent MACD Hook observations to the existing Telegram destination for H4, daily (1D) and weekly (1W) candles. The Elliott strategy remains separate. It runs on 1D and H4 with its existing market-specific rules and delivery keys. No orders are placed.

The Hook detector uses MACD (12, 26, 9), three progressively smaller reductions in the gap to the signal line, a near-touch without crossing, and renewed separation. Detection is independent of Elliott, EMA alignment, and portfolio state. The independent historical replay had negative mean net returns across all three timeframes.

Daily opportunities use the previous UTC date. Weekly candles are labelled by the Sunday ending the week, with delivery on Monday UTC via the daily workflow. H4 notifications expire six hours after the labelled close. The dashboard can still show the last completed week. Confirmed deliveries are tracked by strategy, ticker, timeframe, bar and direction. There is one version notice via the daily workflow.

## Daily Elliott strategy

The production daily market-signal pipeline is `.github/workflows/hourly-scan.yml` (legacy filename, new implementation). It uses the frozen six market-specific `market_macd` rules from `champion_macd_policy.json`, verified by the exact five-year replay (248/388 profitable, 63.918%, historical not prospective). It downloads completed daily OHLCV data and reconstructs causal wave and MACD features; no portfolio or broker execution. It uses the fixed 1,669-symbol universe from backtest run 48412895237, stored permanently as `official_universe.json`. No expired artifact dependency.

Daily at 05:07 UTC (07:07 Athens winter, 08:07 summer); manual dispatch supported. The old hourly H4/1D/1W crossover notification strategy is retired, not combined with the new tested strategy. Weekly context applies where the selected policy requires it. The final bar must be a new nonoverlapping setup; entry at next open is conditional on valid gap, risk, and positive stop/target. No simulated fill quoted as a real trade. Telegram messages use the existing bot/chat secrets, a versioned key, and persist sent state; no legacy alerts. Incomplete coverage fails rather than publishing a misleading snapshot.

The Streamlit dashboard reads only official snapshots. Deploy `app.py` from main. Historical backtest code and reports remain for reproducibility, not alternative production versions. Data may be delayed or unavailable. No investment advice or automatic trade execution.

## Official H4 extension
The same official scanner now also checks four-hour bars via `.github/workflows/official-h4-scan.yml`. Six markets and the same fixed universe and frozen rules; the daily files, policy and schedule are unchanged. Yahoo Finance hourly history (up to 720 days) is aggregated into completed session-anchored equity bars, including shorter session-end candles, and UTC four-hour buckets for other assets. FX and commodity buckets may contain fewer hours at market breaks. Runs at four-hour UTC checkpoints and additional US session checkpoints; skips markets with no new expected close. Separate H4 snapshot and Telegram deduplication state; old crossover logic remains retired. Historical H4 metrics are separate retrospective measurements, not the daily five-year rate, and not a guarantee or independent forward validation. No orders.
