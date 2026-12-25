# Unified daily portfolio research

Run from the repository root with Python 3.12. Use a fresh output directory for each run.

```sh
python -m pip install -r requirements.txt exchange_calendars
python -m unittest discover -s tests -p test_unified_portfolio.py
python -m research.unified_run ../prices ../pilot
python -m research.unified_run ../prices ../replay --events ../pilot/signals.csv
# After checking pilot coverage, trades, drawdowns and signal completeness
python -m research.unified_run ../prices ../universe --full
```

Pilot selects 20 symbols alphabetically within market quotas except for fixed Brent and cotton futures (cocoa lacks Yahoo history). Full selects the
1,669 current constituents (survivorship bias). Inspect coverage.csv for late listings.
Dates run from 2021-12-24 through 2026-12-23 with earlier warmup.
Cache contains adjusted native OHLC CSVs named by ticker with a date index,
including EUR currency pairs. Missing files require Yahoo access. Use a new cache
after changing source prices, strategy code or dates.

Generated signals include daily and weekly EMA and Hook, daily Roblox (canonical),
Classic MACD, reversal stages and Wave3 entries. Overlapping variants compete
as separate positions. Intraday H4 and five-timeframe MACD need additional history.
The full flag expands the universe only. To reuse a complete external daily signal
stream pass --events with asset,strategy,direction (+1/-1),confirmed_at (session date).
This replaces generation. Only use signals independent of outcomes. Horizon summaries
and events selected for completed trades can omit recent signals.

Each horizon has an independent EUR 10,000 account. Opens are treated as simultaneous
across markets. Each new trade receives at most 5% of opening equity, sharing available
cash equally. Multiple trades can reference the same ticker. Entries follow confirmation
at the next open. Close on holding session 5/10/20/60 or at sample end.
The ledger reserves full short collateral and closes exhausted collateral at daily close.
Costs are 20 bps round trip. Daily drawdown uses closing equity including open positions.
Closed markets carry the last mark. Conversion uses the prior available FX close.
These are fractional price exposures. Contract sizes, futures rolls, borrowing,
intraday margin and execution slippage require separate modeling.

When a short gap leaves negative cash, the model sells the largest available
holding by net proceeds at the same close until cash is restored. These exits
are labelled forced. This is a daily approximation. If selling all liquid
positions cannot cover the debit the run stops. AAVE warmup starts on
2020-10-04 to exclude invalid early quotes.

For the market and intraday adapters use the following order from the repository root.
Check coverage after downloads. Yahoo limits intraday history. The pilot reuses
../pilot-verified/signals.csv when available and otherwise generates daily events.

```sh
python -m research.market_history
python -m research.champion_replay
python -m research.fetch_intraday
python -m research.h4_audit
python -m research.pilot_routes
python -m research.compare_routes ../pilot-out --extra ../pilot-routes.csv
```
