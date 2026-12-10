# Exact five-year replay of current frozen policy — 2026-12-11

Completed [run 48664199083](https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48664199083); artifact current-macd-5y-results. Dates 2021-12-10 through 2026-12-09; uses frozen real-data-derived events and MACD flags from audit 48662438137, 8477 candidate rows across periods. No refit or new download; no prospective independent validation. Signal selection before per-symbol nonoverlap. Closed trades only, original targets/stop/cost 0.30%. Mean return arithmetic per trade, not portfolio. Historical selection bias, no funding/borrow cost model. 2021 and 2026 partial calendar years. Original and market overlays share 382 closed trades. No live changes.

## Totals

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | 0.6% cost win % | 0.6% cost mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| directional_macd | 427 | 269 | 62.998 | 2.71555 | 2.1019 | 1.2346 | 61.124 | 2.41555 |
| market_macd | 388 | 248 | 63.918 | 2.77133 | 2.1147 | 1.1938 | 62.113 | 2.47133 |
| original | 473 | 298 | 63.002 | 2.58373 | 2.0659 | 1.2132 | 61.311 | 2.28373 |
| risk_original | 2158 | 1015 | 47.034 | 1.23166 | 1.4576 | 1.6414 | 46.200 | 0.93166 |

## US Stocks

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 128 | 78 | 60.938 | 1.99345 | 1.9461 | 1.2475 | 57.813 | 1.69345 |
| directional_macd | 128 | 78 | 60.938 | 1.99345 | 1.9461 | 1.2475 | 57.813 | 1.69345 |
| market_macd | 128 | 78 | 60.938 | 1.99345 | 1.9461 | 1.2475 | 57.813 | 1.69345 |
| risk_original | 160 | 69 | 43.125 | 1.92244 | 1.4242 | 1.8783 | 41.250 | 1.62244 |

## Greek Stocks

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 99 | 67 | 67.677 | 4.3776 | 2.7055 | 1.2922 | 67.677 | 4.07760 |
| directional_macd | 86 | 58 | 67.442 | 4.43478 | 2.7203 | 1.3132 | 67.442 | 4.13478 |
| market_macd | 86 | 58 | 67.442 | 4.43478 | 2.7203 | 1.3132 | 67.442 | 4.13478 |
| risk_original | 97 | 61 | 62.887 | 6.76906 | 3.2951 | 1.9446 | 62.887 | 6.46906 |

## US ETFs

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 108 | 70 | 64.815 | 1.68982 | 1.8633 | 1.0115 | 62.963 | 1.38982 |
| directional_macd | 91 | 59 | 64.835 | 1.81354 | 1.9368 | 1.0505 | 62.637 | 1.51354 |
| market_macd | 67 | 48 | 71.642 | 2.42779 | 2.4316 | 0.9625 | 70.149 | 2.12779 |
| risk_original | 1277 | 619 | 48.473 | 0.64669 | 1.4107 | 1.4996 | 47.612 | 0.34669 |

## Commodities

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 43 | 26 | 60.465 | 2.73331 | 1.9545 | 1.278 | 60.465 | 2.43331 |
| directional_macd | 41 | 25 | 60.976 | 3.02179 | 2.0767 | 1.3291 | 60.976 | 2.72179 |
| market_macd | 26 | 15 | 57.692 | 1.61532 | 1.4669 | 1.0757 | 57.692 | 1.31532 |
| risk_original | 48 | 27 | 56.25 | 5.59749 | 2.6203 | 2.038 | 56.250 | 5.29749 |

## Crypto

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 50 | 30 | 60 | 3.98032 | 1.7999 | 1.1999 | 58.000 | 3.68032 |
| directional_macd | 49 | 30 | 61.224 | 4.17686 | 1.8417 | 1.1664 | 59.184 | 3.87686 |
| market_macd | 49 | 30 | 61.224 | 4.17686 | 1.8417 | 1.1664 | 59.184 | 3.87686 |
| risk_original | 576 | 239 | 41.493 | 1.04033 | 1.2286 | 1.7324 | 40.799 | 0.74033 |

## Forex

| Arm | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| original | 45 | 27 | 60 | 0.76699 | 1.8742 | 1.2495 | 57.778 | 0.46699 |
| directional_macd | 32 | 19 | 59.375 | 0.91863 | 2.1082 | 1.4425 | 56.250 | 0.61863 |
| market_macd | 32 | 19 | 59.375 | 0.91863 | 2.1082 | 1.4425 | 56.250 | 0.61863 |

## Current by signal year

| Group | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2021 | 6 | 2 | 33.333 | -2.27421 | 0.5338 | 1.0677 | 33.333 | -2.57421 |
| 2022 | 54 | 26 | 48.148 | -1.42824 | 0.725 | 0.7807 | 46.296 | -1.72824 |
| 2023 | 75 | 49 | 65.333 | 2.90601 | 2.681 | 1.4226 | 64.000 | 2.60601 |
| 2024 | 105 | 68 | 64.762 | 3.08553 | 2.4645 | 1.341 | 64.762 | 2.78553 |
| 2025 | 67 | 45 | 67.164 | 3.5011 | 2.6527 | 1.2969 | 62.687 | 3.20110 |
| 2026 | 81 | 58 | 71.605 | 4.80914 | 3.4022 | 1.3491 | 69.136 | 4.50914 |

## Current by direction

| Group | Trades | Wins | Win % | Mean net % | PF | Payoff | Stress win % | Stress mean % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LONG | 339 | 218 | 64.307 | 2.56817 | 2.2067 | 1.2248 | 62.537 | 2.26817 |
| SHORT | 49 | 30 | 61.224 | 4.17686 | 1.8417 | 1.1664 | 59.184 | 3.87686 |

Conclusion: current market-specific MACD 63.918% vs original 63.002%, mean 2.77133% vs 2.58373%, fewer trades. ETFs improve most; commodities deteriorate; no proof of stable future edge. 2022 negative. Prior 66.519% refers to longer 2021-01-01–2026-12-09 window. No configuration change.
