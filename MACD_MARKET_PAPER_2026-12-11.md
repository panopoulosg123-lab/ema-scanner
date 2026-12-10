# Market-specific MACD paper overlay — 2026-12-11

Frozen settings in [champion_macd_policy.json](champion_macd_policy.json). New isolated workflow [Elliott MACD market profiles paper monitor](.github/workflows/champion-macd-paper.yml). No Telegram, orders, production scanner or prior policy changes. Original, directional MACD, market-specific MACD and existing risk-qualified original arms are independent paper simulations. The registry locks original entry, filters, side and exit. Forward candidates strictly after 2026-12-11; only completed daily candles, next open entry, existing risk/exit rules, 0.30% round trip. Manual workflow full=true scans whole universe; absent/false runs smoke. No schedule.

## Retrospective selection (not independent validation)
Minimum 30 final-period closed observations and positive mean. Highest measured added-filter win rate, not future accuracy.

| Market | Gate | Baseline win % | New win % | Trades | Wins | Mean net % |
|---|---|---:|---:|---:|---:|---:|
| US Stocks | hist_direction | 62.069 | 62.069 | 145 | 90 | 1.90112 |
| Greek Stocks | hist_direction | 68.142 | 68.687 | 99 | 68 | 5.04796 |
| US ETFs | cross5 | 70.37 | 75.581 | 86 | 65 | 3.32279 |
| Commodities | phase_wave2 | 64.706 | 65.625 | 32 | 21 | 3.81321 |
| Crypto | hist_direction | 61.818 | 62.963 | 54 | 34 | 5.14044 |
| Forex | hist_direction | 61.111 | 62.857 | 35 | 22 | 1.01997 |

Pooled 300/451 = 66.519%, mean 3.31813%. All samples were part of the retrospective filter selection; pre-2021 results were lower. No production approval.

## Verification
[Smoke workflow](https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48663576074): six successful jobs. Synthetic prefix-invariance of filter flags over 2304 candidate snapshots, 100 simulated signal rows. Actual data smoke: 27/30 usable, 429 historical replay rows across arms (not unique trades), kept separate from forward reports. No forward-closed trades: requested data cutoff preceded freeze. Missing ticker data recorded in artifacts; no evidence of prospective success yet.

| Market | Usable | Requested | Historical replay rows |
|---|---:|---:|---:|
| Commodities | 5 | 5 | 30 |
| US Stocks | 4 | 5 | 0 |
| Crypto | 5 | 5 | 223 |
| Forex | 5 | 5 | 34 |
| Greek Stocks | 5 | 5 | 114 |
| US ETFs | 3 | 5 | 28 |
