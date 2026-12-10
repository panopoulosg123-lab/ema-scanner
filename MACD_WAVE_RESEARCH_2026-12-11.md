# MACD phase-wave research — 2026-12-11

Research only. Run [48660029961](https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48660029961), 17/17 jobs successful. Raw events, coverage, side-specific metrics and JSON report in macd-research-results artifact.

Requested 1669, usable 1549, 149692 event rows across methods, overlapping before per-variant nonoverlap. Daily observations 2021-12-10 to 2026-12-09; long/short; completed weekly MACD filter only. Classical 12/26/9 fixed. Crossover candle assigned to new phase; confirmed extreme only at next crossover. Pivot five baseline uses identical simplified structural and exit logic, not the existing champion/live scanner. Next-open entry; stop beyond anchor with 0.15 ATR buffer; 2R target, 60 bars, risk 0.3–20%, cost 0.30% round trip. Win = positive net return, not proof of Elliott wave count. No overlapping trades per ticker per variant. Date splits reset overlap and require exits within each period. No point-in-time universe, borrow/funding or portfolio simulation; no independent prospective validation. No production changes.

All-period aggregate:

| Method | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 | 9879 | 4109 | 41.593 | -0.53409 | 0.8963 | 1.259 | 7 |
| MACD wave 1 | 9097 | 3769 | 41.431 | -0.36515 | 0.9269 | 1.31 | 8 |
| MACD wave 1 + ATR | 8232 | 3464 | 42.08 | -0.37496 | 0.925 | 1.273 | 9 |
| MACD wave 1 + EMA | 6875 | 2923 | 42.516 | -0.4261 | 0.916 | 1.239 | 11 |
| MACD wave 1 + weekly MACD | 2920 | 1070 | 36.644 | -1.60339 | 0.7063 | 1.221 | 10 |
| Pivot wave 2 | 41178 | 14251 | 34.608 | -0.70691 | 0.838 | 1.583 | 5 |
| Pivot wave 2 + reversal | 11850 | 4090 | 34.515 | -0.69455 | 0.8285 | 1.572 | 5 |
| MACD wave 2 | 25590 | 9324 | 36.436 | -0.88046 | 0.8297 | 1.447 | 5 |
| MACD wave 2 + reversal | 8114 | 2889 | 35.605 | -0.91806 | 0.8147 | 1.473 | 5 |
| MACD wave 2 + reversal + EMA | 5499 | 1985 | 36.097 | -0.9989 | 0.806 | 1.427 | 5 |
| MACD wave 2 + reversal + weekly | 5928 | 2102 | 35.459 | -0.99498 | 0.8019 | 1.46 | 5 |

## Commodities
Coverage: {"error":0,"ok":20}

| Method / period | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 / all | 139 | 60 | 43.165 | -0.36898 | 0.9281 | 1.222 | 7 |
| Pivot wave 1 / early | 56 | 26 | 46.429 | -0.91973 | 0.8407 | 0.97 | 6.5 |
| Pivot wave 1 / late | 78 | 33 | 42.308 | 0.39334 | 1.0865 | 1.482 | 8 |
| MACD wave 1 / all | 156 | 57 | 36.538 | -1.46932 | 0.7512 | 1.305 | 8.5 |
| MACD wave 1 / early | 65 | 21 | 32.308 | -2.43484 | 0.6368 | 1.334 | 7 |
| MACD wave 1 / late | 88 | 35 | 39.773 | -0.68182 | 0.8731 | 1.322 | 10.5 |
| MACD wave 1 + ATR / all | 139 | 51 | 36.691 | -1.62743 | 0.7318 | 1.263 | 10 |
| MACD wave 1 + ATR / early | 56 | 18 | 32.143 | -2.69406 | 0.6109 | 1.29 | 8 |
| MACD wave 1 + ATR / late | 80 | 32 | 40 | -0.80495 | 0.8546 | 1.282 | 11 |
| MACD wave 1 + EMA / all | 120 | 43 | 35.833 | -1.93551 | 0.6869 | 1.23 | 11 |
| MACD wave 1 + EMA / early | 45 | 12 | 26.667 | -3.78514 | 0.4914 | 1.351 | 9 |
| MACD wave 1 + EMA / late | 73 | 30 | 41.096 | -0.84311 | 0.8479 | 1.215 | 12 |
| MACD wave 1 + weekly MACD / all | 47 | 15 | 31.915 | -1.21183 | 0.777 | 1.658 | 9 |
| MACD wave 1 + weekly MACD / early | 17 | 5 | 29.412 | -1.3286 | 0.6965 | 1.672 | 8 |
| MACD wave 1 + weekly MACD / late | 29 | 10 | 34.483 | -0.83178 | 0.8587 | 1.632 | 11 |
| Pivot wave 2 / all | 619 | 230 | 37.157 | -0.44604 | 0.8844 | 1.496 | 5 |
| Pivot wave 2 / early | 266 | 98 | 36.842 | -0.34592 | 0.9089 | 1.558 | 5 |
| Pivot wave 2 / late | 347 | 131 | 37.752 | -0.43105 | 0.8872 | 1.463 | 5 |
| Pivot wave 2 + reversal / all | 174 | 66 | 37.931 | -0.36832 | 0.8989 | 1.471 | 5 |
| Pivot wave 2 + reversal / early | 72 | 29 | 40.278 | -0.09803 | 0.9724 | 1.442 | 5 |
| Pivot wave 2 + reversal / late | 99 | 37 | 37.374 | -0.34199 | 0.9045 | 1.516 | 5 |
| MACD wave 2 / all | 392 | 144 | 36.735 | -1.12839 | 0.7735 | 1.332 | 5 |
| MACD wave 2 / early | 155 | 58 | 37.419 | -1.00597 | 0.7926 | 1.326 | 5 |
| MACD wave 2 / late | 234 | 85 | 36.325 | -1.21783 | 0.7593 | 1.331 | 5 |
| MACD wave 2 + reversal / all | 137 | 48 | 35.036 | -0.72937 | 0.8494 | 1.575 | 5 |
| MACD wave 2 + reversal / early | 53 | 19 | 35.849 | 0.20491 | 1.0433 | 1.867 | 4 |
| MACD wave 2 + reversal / late | 81 | 29 | 35.802 | -1.2101 | 0.7549 | 1.354 | 5 |
| MACD wave 2 + reversal + EMA / all | 104 | 35 | 33.654 | -1.09996 | 0.7872 | 1.552 | 4.5 |
| MACD wave 2 + reversal + EMA / early | 42 | 17 | 40.476 | 0.71638 | 1.1449 | 1.684 | 4 |
| MACD wave 2 + reversal + EMA / late | 59 | 18 | 30.508 | -2.23251 | 0.5849 | 1.332 | 5 |
| MACD wave 2 + reversal + weekly / all | 94 | 32 | 34.043 | -1.13931 | 0.7744 | 1.5 | 5 |
| MACD wave 2 + reversal + weekly / early | 35 | 12 | 34.286 | -0.587 | 0.8796 | 1.686 | 4 |
| MACD wave 2 + reversal + weekly / late | 56 | 20 | 35.714 | -1.31757 | 0.7467 | 1.344 | 5.5 |

## Crypto
Coverage: {"error":1,"ok":13}

| Method / period | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 / all | 80 | 38 | 47.5 | 4.29897 | 1.7167 | 1.897 | 6 |
| Pivot wave 1 / early | 36 | 15 | 41.667 | 0.71705 | 1.1152 | 1.561 | 7 |
| Pivot wave 1 / late | 44 | 23 | 52.273 | 7.22964 | 2.2435 | 2.048 | 6 |
| MACD wave 1 / all | 55 | 29 | 52.727 | 7.27969 | 2.1395 | 1.918 | 8 |
| MACD wave 1 / early | 17 | 9 | 52.941 | 7.37275 | 2.2068 | 1.962 | 6 |
| MACD wave 1 / late | 37 | 20 | 54.054 | 7.63933 | 2.1782 | 1.852 | 10 |
| MACD wave 1 + ATR / all | 51 | 28 | 54.902 | 8.22066 | 2.3684 | 1.945 | 8 |
| MACD wave 1 + ATR / early | 15 | 8 | 53.333 | 7.43792 | 2.2473 | 1.966 | 7 |
| MACD wave 1 + ATR / late | 35 | 20 | 57.143 | 9.00838 | 2.5062 | 1.88 | 10 |
| MACD wave 1 + EMA / all | 41 | 23 | 56.098 | 8.72044 | 2.4372 | 1.907 | 11 |
| MACD wave 1 + EMA / early | 9 | 5 | 55.556 | 6.7176 | 1.9929 | 1.594 | 8 |
| MACD wave 1 + EMA / late | 31 | 18 | 58.065 | 9.82865 | 2.6902 | 1.943 | 12 |
| MACD wave 1 + weekly MACD / all | 26 | 12 | 46.154 | 3.79574 | 1.4907 | 1.739 | 7 |
| MACD wave 1 + weekly MACD / early | 8 | 4 | 50 | 4.32545 | 1.638 | 1.638 | 6 |
| MACD wave 1 + weekly MACD / late | 18 | 8 | 44.444 | 3.56031 | 1.4363 | 1.795 | 8 |
| Pivot wave 2 / all | 626 | 217 | 34.665 | -0.3577 | 0.9439 | 1.779 | 5 |
| Pivot wave 2 / early | 244 | 85 | 34.836 | -0.24595 | 0.9606 | 1.797 | 5 |
| Pivot wave 2 / late | 381 | 132 | 34.646 | -0.41583 | 0.9354 | 1.765 | 5 |
| Pivot wave 2 + reversal / all | 178 | 53 | 29.775 | -1.64437 | 0.727 | 1.715 | 5 |
| Pivot wave 2 + reversal / early | 61 | 19 | 31.148 | -1.37891 | 0.7714 | 1.705 | 5 |
| Pivot wave 2 + reversal / late | 117 | 34 | 29.06 | -1.78278 | 0.7038 | 1.718 | 5 |
| MACD wave 2 / all | 311 | 96 | 30.868 | -2.18825 | 0.7495 | 1.679 | 6 |
| MACD wave 2 / early | 114 | 31 | 27.193 | -2.75279 | 0.675 | 1.807 | 6 |
| MACD wave 2 / late | 193 | 63 | 32.642 | -1.85371 | 0.7919 | 1.634 | 5 |
| MACD wave 2 + reversal / all | 88 | 28 | 31.818 | -1.81563 | 0.796 | 1.706 | 6 |
| MACD wave 2 + reversal / early | 33 | 11 | 33.333 | -1.35637 | 0.8361 | 1.672 | 6 |
| MACD wave 2 + reversal / late | 53 | 17 | 32.075 | -1.84082 | 0.8019 | 1.698 | 5 |
| MACD wave 2 + reversal + EMA / all | 68 | 22 | 32.353 | -2.20365 | 0.7682 | 1.606 | 5 |
| MACD wave 2 + reversal + EMA / early | 24 | 9 | 37.5 | -1.00223 | 0.8864 | 1.477 | 6 |
| MACD wave 2 + reversal + EMA / late | 42 | 13 | 30.952 | -2.5796 | 0.7404 | 1.652 | 5 |
| MACD wave 2 + reversal + weekly / all | 58 | 23 | 39.655 | 0.28651 | 1.0351 | 1.575 | 5 |
| MACD wave 2 + reversal + weekly / early | 21 | 8 | 38.095 | -0.06251 | 0.9921 | 1.612 | 5 |
| MACD wave 2 + reversal + weekly / late | 36 | 15 | 41.667 | 0.76663 | 1.093 | 1.53 | 5.5 |

## Forex
Coverage: {"error":0,"ok":16}

| Method / period | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 / all | 142 | 60 | 42.254 | -0.19381 | 0.8824 | 1.206 | 9 |
| Pivot wave 1 / early | 56 | 22 | 39.286 | -0.45412 | 0.7693 | 1.189 | 9 |
| Pivot wave 1 / late | 82 | 36 | 43.902 | 0.01994 | 1.0138 | 1.295 | 9 |
| MACD wave 1 / all | 145 | 65 | 44.828 | -0.38099 | 0.7813 | 0.962 | 10 |
| MACD wave 1 / early | 52 | 20 | 38.462 | -0.96563 | 0.6019 | 0.963 | 8 |
| MACD wave 1 / late | 88 | 42 | 47.727 | 0.01392 | 1.0102 | 1.106 | 10 |
| MACD wave 1 + ATR / all | 126 | 55 | 43.651 | -0.4523 | 0.755 | 0.975 | 10 |
| MACD wave 1 + ATR / early | 43 | 13 | 30.233 | -1.42219 | 0.4982 | 1.15 | 10 |
| MACD wave 1 + ATR / late | 79 | 40 | 50.633 | 0.14584 | 1.11 | 1.082 | 10 |
| MACD wave 1 + EMA / all | 114 | 54 | 47.368 | -0.32718 | 0.8063 | 0.896 | 12 |
| MACD wave 1 + EMA / early | 37 | 14 | 37.838 | -1.15723 | 0.5598 | 0.92 | 12 |
| MACD wave 1 + EMA / late | 73 | 38 | 52.055 | 0.17637 | 1.1442 | 1.054 | 10 |
| MACD wave 1 + weekly MACD / all | 42 | 19 | 45.238 | -0.67095 | 0.6103 | 0.739 | 11.5 |
| MACD wave 1 + weekly MACD / early | 11 | 4 | 36.364 | -2.15629 | 0.2604 | 0.456 | 16 |
| MACD wave 1 + weekly MACD / late | 28 | 14 | 50 | 0.08776 | 1.0742 | 1.074 | 9 |
| Pivot wave 2 / all | 513 | 160 | 31.189 | -0.60375 | 0.5761 | 1.271 | 5 |
| Pivot wave 2 / early | 227 | 75 | 33.04 | -0.55403 | 0.6515 | 1.32 | 5 |
| Pivot wave 2 / late | 291 | 86 | 29.553 | -0.63495 | 0.507 | 1.209 | 5 |
| Pivot wave 2 + reversal / all | 131 | 40 | 30.534 | -0.72788 | 0.4948 | 1.126 | 5 |
| Pivot wave 2 + reversal / early | 50 | 16 | 32 | -0.71393 | 0.5452 | 1.159 | 5 |
| Pivot wave 2 + reversal / late | 80 | 24 | 30 | -0.71997 | 0.4676 | 1.091 | 5 |
| MACD wave 2 / all | 326 | 117 | 35.89 | -0.50822 | 0.6624 | 1.183 | 6 |
| MACD wave 2 / early | 141 | 45 | 31.915 | -0.74247 | 0.5763 | 1.23 | 6 |
| MACD wave 2 / late | 182 | 69 | 37.912 | -0.32073 | 0.7556 | 1.237 | 6 |
| MACD wave 2 + reversal / all | 101 | 34 | 33.663 | -0.65128 | 0.5851 | 1.153 | 5 |
| MACD wave 2 + reversal / early | 36 | 11 | 30.556 | -0.50537 | 0.6911 | 1.571 | 5 |
| MACD wave 2 + reversal / late | 63 | 22 | 34.921 | -0.71839 | 0.5332 | 0.994 | 6 |
| MACD wave 2 + reversal + EMA / all | 68 | 25 | 36.765 | -0.62028 | 0.6348 | 1.092 | 5 |
| MACD wave 2 + reversal + EMA / early | 26 | 8 | 30.769 | -0.41766 | 0.7522 | 1.692 | 5 |
| MACD wave 2 + reversal + EMA / late | 40 | 16 | 40 | -0.7248 | 0.5798 | 0.87 | 5 |
| MACD wave 2 + reversal + weekly / all | 79 | 31 | 39.241 | -0.48465 | 0.6848 | 1.06 | 5 |
| MACD wave 2 + reversal + weekly / early | 26 | 10 | 38.462 | -0.10464 | 0.9333 | 1.493 | 5 |
| MACD wave 2 + reversal + weekly / late | 51 | 20 | 39.216 | -0.65174 | 0.5739 | 0.89 | 5 |

## Greek Stocks
Coverage: {"error":3,"ok":16}

| Method / period | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 / all | 114 | 56 | 49.123 | 0.18157 | 1.038 | 1.075 | 7.5 |
| Pivot wave 1 / early | 42 | 17 | 40.476 | -0.90679 | 0.8527 | 1.254 | 9 |
| Pivot wave 1 / late | 68 | 36 | 52.941 | 0.46943 | 1.1139 | 0.99 | 7 |
| MACD wave 1 / all | 112 | 57 | 50.893 | 0.89309 | 1.2043 | 1.162 | 8 |
| MACD wave 1 / early | 37 | 19 | 51.351 | 2.31897 | 1.5472 | 1.466 | 9 |
| MACD wave 1 / late | 72 | 36 | 50 | 0.15412 | 1.0336 | 1.034 | 8 |
| MACD wave 1 + ATR / all | 100 | 53 | 53 | 0.93653 | 1.2109 | 1.074 | 9 |
| MACD wave 1 + ATR / early | 31 | 16 | 51.613 | 2.15588 | 1.4728 | 1.381 | 11 |
| MACD wave 1 + ATR / late | 66 | 35 | 53.03 | 0.359 | 1.0789 | 0.956 | 8.5 |
| MACD wave 1 + EMA / all | 88 | 47 | 53.409 | 1.34663 | 1.3031 | 1.137 | 10 |
| MACD wave 1 + EMA / early | 26 | 14 | 53.846 | 3.13505 | 1.7168 | 1.472 | 13 |
| MACD wave 1 + EMA / late | 59 | 31 | 52.542 | 0.57398 | 1.1232 | 1.014 | 9 |
| MACD wave 1 + weekly MACD / all | 36 | 17 | 47.222 | -0.42687 | 0.9065 | 1.013 | 10 |
| MACD wave 1 + weekly MACD / early | 11 | 8 | 72.727 | 4.84178 | 3.0031 | 1.126 | 14 |
| MACD wave 1 + weekly MACD / late | 24 | 9 | 37.5 | -2.76461 | 0.5102 | 0.85 | 7.5 |
| Pivot wave 2 / all | 487 | 178 | 36.55 | -0.26564 | 0.9268 | 1.609 | 5 |
| Pivot wave 2 / early | 212 | 74 | 34.906 | -0.39198 | 0.9025 | 1.683 | 5 |
| Pivot wave 2 / late | 272 | 98 | 36.029 | -0.33907 | 0.8999 | 1.598 | 5 |
| Pivot wave 2 + reversal / all | 151 | 50 | 33.113 | -0.88053 | 0.7481 | 1.511 | 5 |
| Pivot wave 2 + reversal / early | 65 | 20 | 30.769 | -1.03678 | 0.7189 | 1.617 | 5 |
| Pivot wave 2 + reversal / late | 83 | 28 | 33.735 | -0.9096 | 0.7357 | 1.445 | 5 |
| MACD wave 2 / all | 301 | 116 | 38.538 | 0.14177 | 1.0323 | 1.646 | 5 |
| MACD wave 2 / early | 123 | 44 | 35.772 | -0.36512 | 0.9273 | 1.665 | 5 |
| MACD wave 2 / late | 174 | 71 | 40.805 | 0.53343 | 1.1352 | 1.647 | 6 |
| MACD wave 2 + reversal / all | 90 | 37 | 41.111 | 0.10282 | 1.0251 | 1.468 | 5 |
| MACD wave 2 + reversal / early | 32 | 12 | 37.5 | -0.09186 | 0.9792 | 1.632 | 5 |
| MACD wave 2 + reversal / late | 54 | 24 | 44.444 | 0.4508 | 1.1167 | 1.396 | 6 |
| MACD wave 2 + reversal + EMA / all | 64 | 31 | 48.438 | 1.11222 | 1.2976 | 1.381 | 5 |
| MACD wave 2 + reversal + EMA / early | 21 | 9 | 42.857 | -0.00622 | 0.9987 | 1.332 | 5 |
| MACD wave 2 + reversal + EMA / late | 42 | 22 | 52.381 | 1.79789 | 1.5666 | 1.424 | 6 |
| MACD wave 2 + reversal + weekly / all | 70 | 26 | 37.143 | -0.47941 | 0.8948 | 1.514 | 5 |
| MACD wave 2 + reversal + weekly / early | 24 | 9 | 37.5 | 0.01287 | 1.0025 | 1.671 | 5 |
| MACD wave 2 + reversal + weekly / late | 43 | 17 | 39.535 | -0.35802 | 0.9141 | 1.398 | 6 |

## US ETFs
Coverage: {"error":55,"ok":345}

| Method / period | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 / all | 2570 | 1101 | 42.84 | -0.16657 | 0.9525 | 1.271 | 8 |
| Pivot wave 1 / early | 933 | 437 | 46.838 | 0.11399 | 1.0318 | 1.171 | 8 |
| Pivot wave 1 / late | 1545 | 579 | 37.476 | -0.95277 | 0.7393 | 1.233 | 8 |
| MACD wave 1 / all | 2438 | 974 | 39.951 | -0.42747 | 0.8848 | 1.33 | 10 |
| MACD wave 1 / early | 806 | 325 | 40.323 | -1.10344 | 0.7367 | 1.09 | 11 |
| MACD wave 1 / late | 1485 | 507 | 34.141 | -1.10107 | 0.7104 | 1.37 | 9 |
| MACD wave 1 + ATR / all | 2250 | 921 | 40.933 | -0.40064 | 0.8926 | 1.288 | 10 |
| MACD wave 1 + ATR / early | 741 | 307 | 41.43 | -1.07669 | 0.7425 | 1.05 | 11 |
| MACD wave 1 + ATR / late | 1362 | 473 | 34.728 | -1.15609 | 0.7015 | 1.318 | 10 |
| MACD wave 1 + EMA / all | 1829 | 760 | 41.553 | -0.63099 | 0.838 | 1.179 | 12 |
| MACD wave 1 + EMA / early | 590 | 234 | 39.661 | -1.90277 | 0.5854 | 0.891 | 14 |
| MACD wave 1 + EMA / late | 1099 | 391 | 35.578 | -1.30838 | 0.673 | 1.219 | 11 |
| MACD wave 1 + weekly MACD / all | 844 | 270 | 31.991 | -2.4769 | 0.4463 | 0.949 | 13 |
| MACD wave 1 + weekly MACD / early | 309 | 105 | 33.981 | -3.34967 | 0.3603 | 0.7 | 18 |
| MACD wave 1 + weekly MACD / late | 524 | 157 | 29.962 | -1.99831 | 0.5069 | 1.185 | 10 |
| Pivot wave 2 / all | 8167 | 2895 | 35.448 | -0.61565 | 0.7968 | 1.451 | 5 |
| Pivot wave 2 / early | 3229 | 1003 | 31.062 | -1.21279 | 0.6438 | 1.429 | 5 |
| Pivot wave 2 / late | 4937 | 1860 | 37.675 | -0.28694 | 0.8971 | 1.484 | 5 |
| Pivot wave 2 + reversal / all | 2548 | 934 | 36.656 | -0.36386 | 0.8709 | 1.505 | 5 |
| Pivot wave 2 + reversal / early | 1077 | 382 | 35.469 | -0.54627 | 0.8157 | 1.484 | 5 |
| Pivot wave 2 + reversal / late | 1444 | 534 | 36.981 | -0.29497 | 0.8913 | 1.519 | 5 |
| MACD wave 2 / all | 5434 | 2023 | 37.229 | -0.96757 | 0.737 | 1.243 | 5 |
| MACD wave 2 / early | 1989 | 628 | 31.574 | -1.60705 | 0.6205 | 1.345 | 5 |
| MACD wave 2 / late | 3419 | 1385 | 40.509 | -0.58577 | 0.8249 | 1.212 | 5 |
| MACD wave 2 + reversal / all | 1743 | 636 | 36.489 | -0.82025 | 0.7714 | 1.343 | 5 |
| MACD wave 2 + reversal / early | 654 | 262 | 40.061 | -0.5425 | 0.8513 | 1.274 | 6 |
| MACD wave 2 + reversal / late | 1063 | 361 | 33.96 | -1.05969 | 0.7025 | 1.366 | 5 |
| MACD wave 2 + reversal + EMA / all | 1188 | 424 | 35.69 | -1.06934 | 0.7259 | 1.308 | 5 |
| MACD wave 2 + reversal + EMA / early | 449 | 158 | 35.189 | -1.20168 | 0.7074 | 1.303 | 5 |
| MACD wave 2 + reversal + EMA / late | 715 | 254 | 35.524 | -1.08806 | 0.713 | 1.294 | 5 |
| MACD wave 2 + reversal + weekly / all | 1383 | 513 | 37.093 | -0.72244 | 0.8017 | 1.36 | 5 |
| MACD wave 2 + reversal + weekly / early | 506 | 202 | 39.921 | -0.42085 | 0.8838 | 1.33 | 6 |
| MACD wave 2 + reversal + weekly / late | 852 | 299 | 35.094 | -0.97507 | 0.734 | 1.358 | 5 |

## US Stocks
Coverage: {"error":61,"ok":1139}

| Method / period | n | Wins | Win % | Mean net % | PF | Payoff | Median delay bars |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pivot wave 1 / all | 6834 | 2794 | 40.884 | -0.75124 | 0.8713 | 1.26 | 7 |
| Pivot wave 1 / early | 2806 | 1147 | 40.877 | -0.896 | 0.8515 | 1.232 | 8 |
| Pivot wave 1 / late | 3860 | 1517 | 39.301 | -1.08358 | 0.8157 | 1.26 | 7 |
| MACD wave 1 / all | 6191 | 2587 | 41.786 | -0.4031 | 0.9274 | 1.292 | 8 |
| MACD wave 1 / early | 2396 | 972 | 40.568 | -0.80265 | 0.8618 | 1.263 | 8 |
| MACD wave 1 / late | 3535 | 1409 | 39.859 | -0.84206 | 0.8516 | 1.285 | 8 |
| MACD wave 1 + ATR / all | 5566 | 2356 | 42.328 | -0.43388 | 0.922 | 1.256 | 9 |
| MACD wave 1 + ATR / early | 2193 | 900 | 41.04 | -0.85761 | 0.8523 | 1.225 | 9 |
| MACD wave 1 + ATR / late | 3113 | 1249 | 40.122 | -0.94327 | 0.8356 | 1.247 | 8 |
| MACD wave 1 + EMA / all | 4683 | 1996 | 42.622 | -0.4232 | 0.9243 | 1.244 | 10 |
| MACD wave 1 + EMA / early | 1835 | 734 | 40 | -1.33154 | 0.7776 | 1.166 | 11 |
| MACD wave 1 + EMA / late | 2624 | 1081 | 41.197 | -0.62687 | 0.8896 | 1.27 | 10 |
| MACD wave 1 + weekly MACD / all | 1925 | 737 | 38.286 | -1.34523 | 0.7743 | 1.248 | 9 |
| MACD wave 1 + weekly MACD / early | 759 | 290 | 38.208 | -1.78591 | 0.7167 | 1.159 | 10 |
| MACD wave 1 + weekly MACD / late | 1115 | 413 | 37.04 | -1.31524 | 0.7768 | 1.32 | 8 |
| Pivot wave 2 / all | 30766 | 10571 | 34.359 | -0.75219 | 0.8416 | 1.608 | 5 |
| Pivot wave 2 / early | 12206 | 3912 | 32.05 | -1.15712 | 0.7591 | 1.609 | 5 |
| Pivot wave 2 / late | 18465 | 6539 | 35.413 | -0.55008 | 0.8835 | 1.611 | 5 |
| Pivot wave 2 + reversal / all | 8668 | 2947 | 33.999 | -0.77506 | 0.8249 | 1.601 | 5 |
| Pivot wave 2 + reversal / early | 3574 | 1123 | 31.421 | -1.24861 | 0.7267 | 1.586 | 5 |
| Pivot wave 2 + reversal / late | 4995 | 1763 | 35.295 | -0.53505 | 0.8772 | 1.608 | 5 |
| MACD wave 2 / all | 18826 | 6828 | 36.269 | -0.85134 | 0.8485 | 1.491 | 5 |
| MACD wave 2 / early | 7336 | 2454 | 33.451 | -1.51721 | 0.7375 | 1.467 | 5 |
| MACD wave 2 / late | 11390 | 4285 | 37.621 | -0.4873 | 0.912 | 1.512 | 5 |
| MACD wave 2 + reversal / all | 5955 | 2106 | 35.365 | -0.95771 | 0.8216 | 1.502 | 5 |
| MACD wave 2 + reversal / early | 2351 | 754 | 32.071 | -1.84652 | 0.6716 | 1.422 | 5 |
| MACD wave 2 + reversal / late | 3511 | 1297 | 36.941 | -0.50343 | 0.9039 | 1.543 | 5 |
| MACD wave 2 + reversal + EMA / all | 4007 | 1448 | 36.137 | -0.99509 | 0.82 | 1.449 | 5 |
| MACD wave 2 + reversal + EMA / early | 1546 | 484 | 31.307 | -2.23233 | 0.6246 | 1.371 | 5 |
| MACD wave 2 + reversal + EMA / late | 2377 | 911 | 38.326 | -0.42314 | 0.9207 | 1.482 | 5 |
| MACD wave 2 + reversal + weekly / all | 4244 | 1477 | 34.802 | -1.11612 | 0.7972 | 1.493 | 5 |
| MACD wave 2 + reversal + weekly / early | 1661 | 517 | 31.126 | -2.06768 | 0.642 | 1.421 | 5 |
| MACD wave 2 + reversal + weekly / late | 2515 | 919 | 36.541 | -0.65191 | 0.8786 | 1.526 | 6 |

## Conclusion
None of the 11 variants has positive pooled mean return. Greek and crypto wave1 variants are interesting exploratory pockets but small samples and multiple comparisons preclude claiming robust edge. Do not deploy. The MACD method is useful as a structural description; test as a feature on frozen existing wave2 strategies in future independent data, before considering production changes.
