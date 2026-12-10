# 12-week parallel MACD paper trial

Enabled workflow [.github/workflows/champion-macd-trial.yml](.github/workflows/champion-macd-trial.yml). First completed full run [48665132221](https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48665132221), 17/17 jobs succeeded. Freeze 2026-12-11, scan through 2027-03-05 (UTC guard stops scans from 2027-03-06). Scheduled Tuesdays and Fridays at 04:15 UTC. Manual run allowed during active window. Fixed code SHA 07ca849392ecb3d128972d3f475ce101d22efa72 and frozen universe artifact. Full scans twice weekly rather than daily to reduce runner usage; GitHub plan quotas and scheduling delays may apply. Each run rebuilds all causal daily candidates since freeze, so between-run signals are retrospective paper simulations, not contemporaneous alerts. Each summary artifact retained 90 days; shard artifacts 7 days. No real orders, no Telegram changes, no live scanner changes. No parameter tuning during trial. First scan before forward observation period; zero new closed positions is not a failure or a win percentage.

## First scan coverage

| Market | Requested | Usable |
|---|---:|---:|
| US Stocks | 1200 | 1139 |
| Greek Stocks | 19 | 16 |
| US ETFs | 400 | 345 |
| Commodities | 20 | 20 |
| Crypto | 14 | 13 |
| Forex | 16 | 16 |
| Total | 1669 | 1549 |

## Comparison

Four independent arms: original, directional MACD, market-specific MACD, risk-qualified original (where available). Evaluate closed trades, win rate, mean net return, profit factor, open/pending/cancelled/overlap. Based on latest exact 5-year backtest, evaluate ETFs and commodities vs their old gates rather than changing them from hindsight; FX remains exploratory. No automatic promotion. Review first 2 weeks for operational health, then monthly and end-of-window; open trades remain separately reported. Coverage below 80% fails workflow rather than silently reporting missing symbols as no signals.
