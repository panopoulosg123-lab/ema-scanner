# Historical market champions — 2026-12-10

Corrected audit: https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48654748212, six successful jobs. First run 48654394451 completed computations but failed NumPy boolean JSON serialization; fixed and rerun. Legacy audit: https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48654935265.

## Comparable retrospective ranking
170,136 unique market-specific rules across the archived development-qualified original/nested Elliott candidate menus, supported targeted-market rules, all latest asset-profile combinations and prior controls. 117,301 met minimum test sample requirements, 1,453 additionally met risk/return criteria on all three periods. Exact nonoverlap per instrument and rule calculated before excluding trades that cross period boundaries. Common matched sample across latest profile and nested artifacts: 2,237,258 candidate observations (overlapping, not independent positions).

Cost 0.3% round trip, hypothetical. Training 2007–2015, validation 2016–2020, retrospective 2021–2026-12-09; crypto 2016–2018 / 2019–2020 due to shorter history. Minimum test samples 100 for US equities and ETFs, 50 elsewhere, at least five symbols. Risk criteria: positive net expectancy, PF≥1.2 and realized payoff≥1.5 in all three periods, train/validation minimum 100/75 for US/ETF and 50/30 elsewhere. Historical max deliberately selected by test win rate, not an out-of-sample or causal probability estimate. Highest among audited configurations, not exhaustive of every conceivable parameter or every earlier incompatible algorithm.

| Market | Highest historical win | Mean net/trade | Actual payoff | Risk-qualified historical leader | Mean net/trade | Actual payoff |
|---|---:|---:|---:|---:|---:|---:|
| US Stocks | 62.069% (90/145) | 1.90112% | 1.1504 | 49.261% (100/203) | 3.21609% | 1.8424 |
| Greek Stocks | 68.142% (77/113) | 4.82232% | 1.3664 | 62.963% (68/108) | 6.85276% | 1.9685 |
| US ETFs | 70.37% (95/135) | 2.66171% | 1.099 | 49.762% (733/1473) | 0.82354% | 1.5493 |
| Commodities | 64.706% (33/51) | 3.86351% | 1.4106 | 53.968% (34/63) | 5.04039% | 2.0559 |
| Crypto | 61.818% (34/55) | 4.94424% | 1.2554 | 41.493% (278/670) | 1.01968% | 1.7074 |
| Forex | 61.111% (33/54) | 0.80002% | 1.2407 | — | — | — |

All six max-win rules were positive after assumed costs in the retrospective period but NONE passed all three period risk criteria. Pooled descriptive winner rate 362/553 = 65.461%; selected after inspecting the same historical period and not portfolio return or future expected probability. Risk-qualified leaders exist for five markets, not FX. This is post-selection historical screening, not production approval.

- **US Stocks:** max-win {"span":5,"entry":"wave1","side":"LONG","filters":["ema_cross","five","weekly"],"exit":"r3_20"}. Development win 54.95%/202; validation 57.031%/128. Risk-qualified {"span":5,"entry":"ema","side":"LONG","filters":["adx","ema_converge","ema_cross","weekly"],"exit":"r3_60"}.
- **Greek Stocks:** max-win {"span":3,"entry":"wave1","side":"LONG","filters":["gr_cmf","gr_rs20","weekly"],"exit":"r1.5_60"}. Development win 48.387%/31; validation 50.98%/51. Risk-qualified {"span":3,"entry":"wave1","side":"LONG","filters":["ema50_200","gr_cmf","macd_turn","weekly"],"exit":"r3_60"}.
- **US ETFs:** max-win {"span":8,"entry":"break3","side":"LONG","filters":["abc","adx","five"],"exit":"r1.5_60"}. Development win 43.182%/88; validation 50.575%/87. Risk-qualified {"span":5,"entry":"ema","side":"LONG","filters":["etf_ichimoku","etf_vol_relative"],"exit":"r2_60"}.
- **Commodities:** max-win {"span":5,"entry":"wave1","side":"LONG","filters":["cmd_volume","weekly"],"exit":"r1.5_20"}. Development win 62.295%/61; validation 44.444%/45. Risk-qualified {"span":3,"entry":"wave1","side":"LONG","filters":["cmd_mom120","cmd_vol_break"],"exit":"r3_60"}.
- **Crypto:** max-win {"span":2,"entry":"wave1","side":"SHORT","filters":["crypto_bb_expand","crypto_vol_stable"],"exit":"r1.5_20"}. Development win 57.143%/7; validation 57.143%/7. Risk-qualified {"span":2,"entry":"ema","side":"both","filters":["crypto_btc_trend","crypto_vol_stable"],"exit":"r2_20"}.
- **Forex:** max-win {"span":5,"entry":"ema","side":"LONG","filters":["convergence","macd_div"],"exit":"r1.5_60"}. Development win 45.588%/68; validation 35.294%/34. Risk-qualified none.

## Earlier EMA results (different algorithm / period / cost)
Older EMA study results use 2026 assessment only, cost 0.2%, and potentially overlapping signals. Highest market-specific archived values with minimum 50 events: US equities 65.625% (42/64), +1.8012% average, PF1.4657, implied payoff ~0.768; ETFs 77.124% (118/153), +2.122%, PF3.1328, implied payoff ~0.929; FX 49.333% (37/75), negative net. No comparable sampled market-specific candidates for Greece, commodities, crypto. These are provenance records, NOT comparable to the 2021–2026 common Elliott audit and not selected for routing.

## Operational decision
`champion_policies.json` freezes one historical max-positive hypothesis per market and a separate risk-qualified hypothesis if available. `wave3_champion_paper.py` routes instrument by market to these policies, without production alerts, broker connections or trades. Freeze date 2026-12-10; prospective signals strictly later. Existing paper controls and production Telegram scanner unchanged. Paper workflow manual full run by default, push smoke tests five symbols per market. 
No guarantee of 50% or 75% future performance. Reused test period creates extensive selection bias. Present-day universe/survivorship, adjusted Yahoo Finance data, futures roll and true execution costs/financing, short feasibility and market reference availability remain limitations. No point-in-time macro/fundamentals. Original relative filter excluded from forward router due to cross-market close timing. No portfolio simulation.
