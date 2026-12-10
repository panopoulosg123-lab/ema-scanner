# Six asset profiles — 2026-12-10

Run: https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48652425241 (all 22 jobs successful).

## Method and coverage
48 new market-specific causal tests (8 per market), each individually and all 28 pairs per market, with or without weekly alignment across 4 pivot spans, 4 entries, 6 exits and LONG/SHORT/both. 76,687 configurations passed development sample screening; 51 shortlisted configurations remained eligible after exact nonoverlap and development cost/payoff checks. All 48 filters were computed; 47 were represented in at least one sufficiently sampled development comparison. Crypto Bollinger expansion had no sufficiently sampled comparison (only 1 control test signal), not a viable conclusion. 1,545 symbols with frozen candidate events; 2,259,079/2,307,083 frozen candidate observations matched to refreshed OHLCV and causal structural anchors (97.92%); observations overlap across configurations. Not 2.26 million independent trades.

Selection uses 2007–2015 development and 2016–2020 validation only, except crypto 2016–2018 / 2019–2020 due to later inception. 2021–2026-12-09 retrospective assessment. All outcomes at hypothetical 0.3% round-trip cost. Nonoverlapping positions per symbol within rule, not portfolio. Requirements: positive expectancy, PF≥1.2, actual payoff≥1.5, minimum 100/75 for US stocks/ETFs, 50/30 others, at least 5 tickers. Approximate overlapping screening then exact validation of diverse pre-2021 finalists; not exhaustive exact nonoverlap optimization. Cross-market reference closes lagged by at least one calendar day, Ichimoku cloud uses causal shifted values, seasonal outcomes only completed prior years. Synthetic truncation invariance verified for all 48. Fixed-control single filters and all pairs evaluated; chosen pair by pre-2021 data only. General selected rules and fixed-control enhancement are separate research paths, no selection based on final test.

## Results (2021–2026; win rate and closed N)
| Market | Symbols | Dev tests | Finalists | Common rule | Prior market control | New general selection | Fixed-control selected addition |
|---|---:|---:|---:|---:|---:|---:|---:|
| US Stocks | 1136 | 20736 | 1 | 52.471% (1315) | 49.482% (1738) | 38.015% (2741) | — |
| Greek Stocks | 16 | 11325 | 24 | 32% (25) | 52.349% (149) | 54.922% (193) | 56% (125) |
| US ETFs | 344 | 16134 | 0 | 54.076% (503) | 54.076% (503) | — | — |
| Commodities | 20 | 14990 | 20 | 37.209% (43) | 52.83% (53) | 36.364% (44) | 57.143% (42) |
| Crypto | 13 | 1811 | 5 | 50% (4) | 50% (4) | 43.659% (481) | — |
| Forex | 16 | 11691 | 1 | 37.209% (43) | 37.209% (43) | 33.333% (45) | — |

## Findings
- Greece fixed-control addition: span3, wave1, both, weekly+ema50_200+macd_turn+gr_liquid_days+gr_cmf, 3R/60. Development 48.485%/66 and 52.308%/65; assessment 56%/125, +4.89382% mean net per position, PF2.4419, realized payoff1.9186, quarterly block bootstrap 95% win CI 43.103–67.913%, mean CI +1.1533 to +8.54361%. At hypothetical 0.6% still +4.59382%. Prior control on identical matched input 52.349%/149, +4.06251%, PF2.1437, payoff1.9513. CMF individually 56%/125, +5.12611%; liquidity alone 52.349%/149, +3.86763%; these are retrospective descriptive ablations, not a basis to discard/reselect the rule. General index-trend selection 54.922%/193, payoff1.422 and removing index filter improved test results; not retained.
- Commodities fixed-control addition: span5, wave1, LONG, weekly+fib_deep+cmd_mom120+cmd_channel, 2R/60. Development 54%/50, 54.286%/35. Assessment 57.143%/42, +3.31873% net, PF1.7276, payoff1.2957 below target; win CI 42.857–73.342%, net CI -0.44708 to +7.72967%. Control 52.83%/53, +2.87021%, payoff1.3935. Standalone seasonality 63.158%/19 and volatility regime 68.421%/19: tiny samples, exploratory only. General selected rule 36.364%/44, negative mean, rejected.
- US stocks general selection 38.015%/2741, -0.16459% despite payoff1.5747; rejected. VIX individually on old control 52.017%/1165, +1.78024%, payoff1.3148, below target; no fixed selected addition qualified.
- US ETFs: no new eligible finalist. Relative volatility on fixed common control 55.714%/350, +0.15113%, payoff0.8916; stable volatility 55.819%/464, +0.10291%, payoff0.8372. Not approved.
- Crypto: BTC trend + stable volatility, span3, ema, both, 1.5R/20 selected only from development. Assessment 43.659%/481, +0.55169%, PF1.1121, payoff1.4351; removing either new filter weakened historical result but does not validate strategy. Common baseline 50%/4, -4.05951%, not comparable in reliability.
- Forex: one development finalist, SHORT, span2, confirmation, weekly+momentum+range room, 1.5R/60. Assessment 33.333%/45, -0.61290%, rejected. No fixed addition qualified.

## Decision
Freeze Greek enhanced and commodity enhanced candidate only in the manual prospective paper watch alongside previous two candidate policies. Commodity candidate is explicitly experimental and fails payoff criterion. No production Telegram or broker changes. No real trades. No robust 50% across every market or 75% overall, and even Greek 56% is not a calibrated future probability. 2021–2026 reused repeatedly; no genuinely new independent evidence until prospective data. Fundamental earnings, macro release timestamps, actual bid/ask/funding, sector and ETF-specific reference benchmarks, futures contract roll and term structure, crypto funding/on-chain data were NOT available/implemented; yield and dollar indices are proxies, not rate differentials. Data source Yahoo Finance, present-day universe subject to survivorship/selection bias, adjusted OHLCV and returns/volume proxies; 0.3% not broker-observed costs. Full individual and pair selection diagnostics per market stored in workflow artifacts.
