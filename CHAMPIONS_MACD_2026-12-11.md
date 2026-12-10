# Frozen champions + classical MACD — 2026-12-11

Run [48662438137](https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48662438137) succeeded 17/17 jobs. Artifact champion-macd-results includes rows, coverage, metrics and report. 8477 candidate rows across frozen highest historical and risk-qualified policies; 8433 matched geometries. All 11 policy baselines exactly reproduced N and wins in all three periods. No production changes.

Old profile and subwave artifacts from runs 48652425241 and 48646317671; frozen returns, signal date, entry, exit, risk and prior flags unchanged. MACD(12,26,9) daily on re-downloaded prices only for extra flags, original geometry matched. Completed phases only; phase match within 3 bars and 0.5 ATR. Hist direction is MACD versus signal aligned with direction; cross5 is directional crossover within five bars; phase_wave2 is last confirmed MACD extreme matching old W2; phase_wave12 matches all three anchors; phase_reversal checks prior opposing trend and break. All gates applied before per-ticker nonoverlap. Original baseline exact; matched_original controls for missing MACD geometry. Trade costs and splits unchanged. Selection retrospective; historical figures from final 2021–2026 period are not future probability. No portfolio simulation or borrow/funding.

## Aggregate historical max policies

| Gate | Period | n | Wins | Win % | Mean net % |
|---|---|---:|---:|---:|---:|
| original | train | 457 | 237 | 51.860 | 0.83385 |
| original | validation | 352 | 179 | 50.852 | 0.56464 |
| original | test | 553 | 362 | 65.461 | 3.05983 |
| matched_original | train | 457 | 237 | 51.860 | 0.83385 |
| matched_original | validation | 350 | 178 | 50.857 | 0.56764 |
| matched_original | test | 551 | 360 | 65.336 | 3.05121 |
| hist_direction | train | 400 | 214 | 53.500 | 1.12722 |
| hist_direction | validation | 305 | 156 | 51.148 | 0.62848 |
| hist_direction | test | 499 | 329 | 65.932 | 3.25430 |
| cross5 | train | 334 | 181 | 54.192 | 1.16651 |
| cross5 | validation | 242 | 123 | 50.826 | 0.49154 |
| cross5 | test | 348 | 226 | 64.943 | 2.77367 |
| phase_wave2 | train | 350 | 191 | 54.571 | 1.08272 |
| phase_wave2 | validation | 255 | 129 | 50.588 | 0.48897 |
| phase_wave2 | test | 361 | 239 | 66.205 | 2.68151 |
| phase_wave12 | train | 217 | 126 | 58.065 | 1.74124 |
| phase_wave12 | validation | 147 | 78 | 53.061 | 0.91884 |
| phase_wave12 | test | 172 | 99 | 57.558 | 1.38071 |
| phase_reversal | train | 44 | 24 | 54.545 | 1.01527 |
| phase_reversal | validation | 34 | 22 | 64.706 | 1.96259 |
| phase_reversal | test | 74 | 52 | 70.270 | 2.83071 |
| phase_wave2_hist | train | 350 | 191 | 54.571 | 1.08272 |
| phase_wave2_hist | validation | 255 | 129 | 50.588 | 0.48897 |
| phase_wave2_hist | test | 361 | 239 | 66.205 | 2.68151 |

## US Stocks — historical_max
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 202 | 111 | 54.95 | 0.53716 | 1.2242 | 1.0036 |
| original | validation | 128 | 73 | 57.031 | 0.8894 | 1.4678 | 1.1059 |
| original | test | 145 | 90 | 62.069 | 1.90112 | 1.8825 | 1.1504 |
| matched_original | train | 202 | 111 | 54.95 | 0.53716 | 1.2242 | 1.0036 |
| matched_original | validation | 128 | 73 | 57.031 | 0.8894 | 1.4678 | 1.1059 |
| matched_original | test | 145 | 90 | 62.069 | 1.90112 | 1.8825 | 1.1504 |
| hist_direction | train | 199 | 111 | 55.779 | 0.60672 | 1.2559 | 0.9957 |
| hist_direction | validation | 127 | 73 | 57.48 | 0.90407 | 1.4737 | 1.0901 |
| hist_direction | test | 145 | 90 | 62.069 | 1.90112 | 1.8825 | 1.1504 |
| cross5 | train | 179 | 96 | 53.631 | 0.30241 | 1.1218 | 0.9699 |
| cross5 | validation | 120 | 69 | 57.5 | 0.9473 | 1.5064 | 1.1134 |
| cross5 | test | 133 | 81 | 60.902 | 1.81907 | 1.8256 | 1.172 |
| phase_wave2 | train | 189 | 103 | 54.497 | 0.41692 | 1.1726 | 0.9791 |
| phase_wave2 | validation | 126 | 72 | 57.143 | 0.9034 | 1.4696 | 1.1022 |
| phase_wave2 | test | 142 | 88 | 61.972 | 1.89981 | 1.8778 | 1.1523 |
| phase_wave12 | train | 124 | 70 | 56.452 | 1.09591 | 1.5139 | 1.1679 |
| phase_wave12 | validation | 71 | 43 | 60.563 | 1.50007 | 1.8819 | 1.2255 |
| phase_wave12 | test | 83 | 47 | 56.627 | 1.16834 | 1.4117 | 1.0813 |
| phase_reversal | train | 26 | 15 | 57.692 | 0.53308 | 1.2395 | 0.909 |
| phase_reversal | validation | 16 | 10 | 62.5 | 1.88637 | 2.5724 | 1.5434 |
| phase_reversal | test | 14 | 7 | 50 | -0.87726 | 0.7874 | 0.7874 |
| phase_wave2_hist | train | 189 | 103 | 54.497 | 0.41692 | 1.1726 | 0.9791 |
| phase_wave2_hist | validation | 126 | 72 | 57.143 | 0.9034 | 1.4696 | 1.1022 |
| phase_wave2_hist | test | 142 | 88 | 61.972 | 1.89981 | 1.8778 | 1.1523 |

## US Stocks — risk_qualified
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 261 | 122 | 46.743 | 1.4506 | 1.3956 | 1.59 |
| original | validation | 198 | 93 | 46.97 | 1.95094 | 1.5145 | 1.7099 |
| original | test | 203 | 100 | 49.261 | 3.21609 | 1.7887 | 1.8424 |
| matched_original | train | 254 | 117 | 46.063 | 1.40009 | 1.378 | 1.6136 |
| matched_original | validation | 196 | 93 | 47.449 | 1.99275 | 1.5232 | 1.687 |
| matched_original | test | 202 | 100 | 49.505 | 3.24493 | 1.7944 | 1.8303 |
| hist_direction | train | 177 | 82 | 46.328 | 1.32776 | 1.3266 | 1.5369 |
| hist_direction | validation | 139 | 64 | 46.043 | 1.17728 | 1.2877 | 1.509 |
| hist_direction | test | 127 | 56 | 44.094 | 1.02399 | 1.214 | 1.5392 |
| cross5 | train | 155 | 73 | 47.097 | 1.56297 | 1.3989 | 1.5714 |
| cross5 | validation | 122 | 58 | 47.541 | 1.65078 | 1.4084 | 1.5541 |
| cross5 | test | 120 | 51 | 42.5 | 0.64401 | 1.1319 | 1.5313 |
| phase_wave2 | train | 148 | 72 | 48.649 | 1.25735 | 1.3053 | 1.3778 |
| phase_wave2 | validation | 123 | 56 | 45.528 | 0.84405 | 1.2004 | 1.4362 |
| phase_wave2 | test | 113 | 50 | 44.248 | 0.97956 | 1.2081 | 1.5222 |
| phase_wave12 | train | 67 | 38 | 56.716 | 2.53694 | 1.7518 | 1.3369 |
| phase_wave12 | validation | 53 | 25 | 47.17 | 1.1095 | 1.292 | 1.447 |
| phase_wave12 | test | 56 | 25 | 44.643 | 2.28381 | 1.4869 | 1.8437 |
| phase_reversal | train | 18 | 8 | 44.444 | 3.18649 | 2.2141 | 2.7677 |
| phase_reversal | validation | 15 | 6 | 40 | 4.51041 | 1.9472 | 2.9208 |
| phase_reversal | test | 17 | 9 | 52.941 | 7.1963 | 2.5496 | 2.2663 |
| phase_wave2_hist | train | 148 | 72 | 48.649 | 1.25735 | 1.3053 | 1.3778 |
| phase_wave2_hist | validation | 123 | 56 | 45.528 | 0.84405 | 1.2004 | 1.4362 |
| phase_wave2_hist | test | 113 | 50 | 44.248 | 0.97956 | 1.2081 | 1.5222 |

## Greek Stocks — historical_max
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 31 | 15 | 48.387 | 2.70497 | 1.4717 | 1.5699 |
| original | validation | 51 | 26 | 50.98 | 1.03112 | 1.2495 | 1.2015 |
| original | test | 113 | 77 | 68.142 | 4.82232 | 2.9226 | 1.3664 |
| matched_original | train | 31 | 15 | 48.387 | 2.70497 | 1.4717 | 1.5699 |
| matched_original | validation | 49 | 25 | 51.02 | 1.07161 | 1.2561 | 1.2058 |
| matched_original | test | 112 | 76 | 67.857 | 4.7719 | 2.8857 | 1.3669 |
| hist_direction | train | 31 | 15 | 48.387 | 2.70497 | 1.4717 | 1.5699 |
| hist_direction | validation | 42 | 22 | 52.381 | 1.55906 | 1.4074 | 1.2795 |
| hist_direction | test | 99 | 68 | 68.687 | 5.04796 | 3.0464 | 1.3888 |
| cross5 | train | 18 | 11 | 61.111 | 5.92698 | 2.3271 | 1.4809 |
| cross5 | validation | 20 | 12 | 60 | 2.67045 | 1.7619 | 1.1746 |
| cross5 | test | 57 | 35 | 61.404 | 4.18609 | 2.3111 | 1.4527 |
| phase_wave2 | train | 16 | 10 | 62.5 | 6.75614 | 2.5775 | 1.5465 |
| phase_wave2 | validation | 18 | 10 | 55.556 | 2.5324 | 1.756 | 1.4048 |
| phase_wave2 | test | 47 | 29 | 61.702 | 4.4831 | 2.405 | 1.4928 |
| phase_wave12 | train | 10 | 6 | 60 | 6.89345 | 2.7727 | 1.8485 |
| phase_wave12 | validation | 9 | 6 | 66.667 | 4.71942 | 4.4042 | 2.2021 |
| phase_wave12 | test | 27 | 17 | 62.963 | 5.26468 | 2.7129 | 1.5958 |
| phase_reversal | train | 2 | 1 | 50 | 4.11259 | 1.5465 | 1.5465 |
| phase_reversal | validation | 0 | 0 |  |  |  |  |
| phase_reversal | test | 10 | 9 | 90 | 10.2605 | 14.2142 | 1.5794 |
| phase_wave2_hist | train | 16 | 10 | 62.5 | 6.75614 | 2.5775 | 1.5465 |
| phase_wave2_hist | validation | 18 | 10 | 55.556 | 2.5324 | 1.756 | 1.4048 |
| phase_wave2_hist | test | 47 | 29 | 61.702 | 4.4831 | 2.405 | 1.4928 |

## Greek Stocks — risk_qualified
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 51 | 22 | 43.137 | 2.55571 | 1.5227 | 2.0072 |
| original | validation | 48 | 22 | 45.833 | 2.52176 | 1.5815 | 1.869 |
| original | test | 108 | 68 | 62.963 | 6.85276 | 3.3465 | 1.9685 |
| matched_original | train | 51 | 22 | 43.137 | 2.55571 | 1.5227 | 2.0072 |
| matched_original | validation | 47 | 22 | 46.809 | 2.66793 | 1.6152 | 1.8355 |
| matched_original | test | 108 | 67 | 62.037 | 6.65293 | 3.2755 | 2.0044 |
| hist_direction | train | 48 | 21 | 43.75 | 2.5653 | 1.5146 | 1.9474 |
| hist_direction | validation | 40 | 19 | 47.5 | 3.01635 | 1.7402 | 1.9233 |
| hist_direction | test | 98 | 61 | 62.245 | 6.93164 | 3.3892 | 2.0557 |
| cross5 | train | 27 | 12 | 44.444 | 3.44549 | 1.6869 | 2.1086 |
| cross5 | validation | 23 | 13 | 56.522 | 4.7096 | 2.2703 | 1.7464 |
| cross5 | test | 63 | 35 | 55.556 | 5.57387 | 2.5597 | 2.0477 |
| phase_wave2 | train | 22 | 10 | 45.455 | 3.73646 | 1.7822 | 2.1386 |
| phase_wave2 | validation | 19 | 10 | 52.632 | 3.97119 | 2.081 | 1.8729 |
| phase_wave2 | test | 54 | 28 | 51.852 | 4.55813 | 2.1728 | 2.0176 |
| phase_wave12 | train | 13 | 4 | 30.769 | 1.18152 | 1.2191 | 2.743 |
| phase_wave12 | validation | 12 | 7 | 58.333 | 5.03555 | 2.6806 | 1.9147 |
| phase_wave12 | test | 30 | 17 | 56.667 | 6.56295 | 2.8672 | 2.1925 |
| phase_reversal | train | 2 | 1 | 50 | 2.74094 | 1.3642 | 1.3642 |
| phase_reversal | validation | 0 | 0 |  |  |  |  |
| phase_reversal | test | 11 | 8 | 72.727 | 10.1424 | 6.3875 | 2.3953 |
| phase_wave2_hist | train | 22 | 10 | 45.455 | 3.73646 | 1.7822 | 2.1386 |
| phase_wave2_hist | validation | 19 | 10 | 52.632 | 3.97119 | 2.081 | 1.8729 |
| phase_wave2_hist | test | 54 | 28 | 51.852 | 4.55813 | 2.1728 | 2.0176 |

## US ETFs — historical_max
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 88 | 38 | 43.182 | 0.29933 | 1.1032 | 1.4516 |
| original | validation | 87 | 44 | 50.575 | 0.47374 | 1.161 | 1.1346 |
| original | test | 135 | 95 | 70.37 | 2.66171 | 2.6102 | 1.099 |
| matched_original | train | 88 | 38 | 43.182 | 0.29933 | 1.1032 | 1.4516 |
| matched_original | validation | 87 | 44 | 50.575 | 0.47374 | 1.161 | 1.1346 |
| matched_original | test | 134 | 94 | 70.149 | 2.67855 | 2.6084 | 1.11 |
| hist_direction | train | 65 | 29 | 44.615 | 1.25713 | 1.4664 | 1.8203 |
| hist_direction | validation | 64 | 30 | 46.875 | -0.13029 | 0.96 | 1.088 |
| hist_direction | test | 117 | 83 | 70.94 | 2.8359 | 2.7656 | 1.1329 |
| cross5 | train | 48 | 23 | 47.917 | 1.90391 | 1.7487 | 1.9007 |
| cross5 | validation | 46 | 19 | 41.304 | -0.44722 | 0.8629 | 1.2262 |
| cross5 | test | 86 | 65 | 75.581 | 3.32279 | 3.2789 | 1.0593 |
| phase_wave2 | train | 58 | 27 | 46.552 | 1.16992 | 1.4347 | 1.6472 |
| phase_wave2 | validation | 58 | 25 | 43.103 | -0.44222 | 0.8749 | 1.1549 |
| phase_wave2 | test | 106 | 80 | 75.472 | 3.07254 | 3.126 | 1.016 |
| phase_wave12 | train | 31 | 17 | 54.839 | 2.94409 | 2.3861 | 1.965 |
| phase_wave12 | validation | 27 | 11 | 40.741 | -0.41122 | 0.9001 | 1.3092 |
| phase_wave12 | test | 25 | 13 | 52 | -0.90436 | 0.7598 | 0.7014 |
| phase_reversal | train | 11 | 6 | 54.545 | 2.06679 | 1.8205 | 1.5171 |
| phase_reversal | validation | 5 | 3 | 60 | -1.20416 | 0.4597 | 0.3064 |
| phase_reversal | test | 39 | 28 | 71.795 | 2.93955 | 3.194 | 1.2548 |
| phase_wave2_hist | train | 58 | 27 | 46.552 | 1.16992 | 1.4347 | 1.6472 |
| phase_wave2_hist | validation | 58 | 25 | 43.103 | -0.44222 | 0.8749 | 1.1549 |
| phase_wave2_hist | test | 106 | 80 | 75.472 | 3.07254 | 3.126 | 1.016 |

## US ETFs — risk_qualified
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 1442 | 623 | 43.204 | 0.45693 | 1.2322 | 1.6198 |
| original | validation | 897 | 412 | 45.931 | 0.73258 | 1.5105 | 1.7781 |
| original | test | 1473 | 733 | 49.762 | 0.82354 | 1.5346 | 1.5493 |
| matched_original | train | 1442 | 623 | 43.204 | 0.45773 | 1.2327 | 1.6205 |
| matched_original | validation | 892 | 410 | 45.964 | 0.72994 | 1.5098 | 1.7749 |
| matched_original | test | 1464 | 729 | 49.795 | 0.83326 | 1.5416 | 1.5543 |
| hist_direction | train | 859 | 398 | 46.333 | 0.66757 | 1.323 | 1.5324 |
| hist_direction | validation | 508 | 263 | 51.772 | 1.26596 | 1.8735 | 1.7452 |
| hist_direction | test | 944 | 499 | 52.86 | 1.07982 | 1.6741 | 1.4929 |
| cross5 | train | 673 | 300 | 44.577 | 0.65243 | 1.3241 | 1.6464 |
| cross5 | validation | 429 | 225 | 52.448 | 1.1046 | 1.7478 | 1.5846 |
| cross5 | test | 780 | 416 | 53.333 | 1.06249 | 1.6783 | 1.4685 |
| phase_wave2 | train | 619 | 284 | 45.88 | 0.76102 | 1.3687 | 1.6145 |
| phase_wave2 | validation | 346 | 171 | 49.422 | 1.09859 | 1.6909 | 1.7305 |
| phase_wave2 | test | 685 | 375 | 54.745 | 1.15286 | 1.7228 | 1.4242 |
| phase_wave12 | train | 485 | 211 | 43.505 | 0.66393 | 1.3056 | 1.6954 |
| phase_wave12 | validation | 244 | 118 | 48.361 | 0.51044 | 1.2992 | 1.3873 |
| phase_wave12 | test | 492 | 273 | 55.488 | 1.14414 | 1.7137 | 1.3747 |
| phase_reversal | train | 143 | 72 | 50.35 | 1.55279 | 1.9842 | 1.9567 |
| phase_reversal | validation | 63 | 31 | 49.206 | 0.69037 | 1.5628 | 1.6133 |
| phase_reversal | test | 136 | 68 | 50 | 1.08122 | 1.6878 | 1.6878 |
| phase_wave2_hist | train | 619 | 284 | 45.88 | 0.76102 | 1.3687 | 1.6145 |
| phase_wave2_hist | validation | 346 | 171 | 49.422 | 1.09859 | 1.6909 | 1.7305 |
| phase_wave2_hist | test | 685 | 375 | 54.745 | 1.15286 | 1.7228 | 1.4242 |

## Commodities — historical_max
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 61 | 38 | 62.295 | 2.30971 | 2.0753 | 1.2561 |
| original | validation | 45 | 20 | 44.444 | 0.00554 | 1.002 | 1.2525 |
| original | test | 51 | 33 | 64.706 | 3.86351 | 2.5861 | 1.4106 |
| matched_original | train | 61 | 38 | 62.295 | 2.30971 | 2.0753 | 1.2561 |
| matched_original | validation | 45 | 20 | 44.444 | 0.00554 | 1.002 | 1.2525 |
| matched_original | test | 51 | 33 | 64.706 | 3.86351 | 2.5861 | 1.4106 |
| hist_direction | train | 54 | 35 | 64.815 | 2.75838 | 2.3825 | 1.2934 |
| hist_direction | validation | 40 | 19 | 47.5 | 0.45301 | 1.1832 | 1.3077 |
| hist_direction | test | 49 | 32 | 65.306 | 4.15102 | 2.7509 | 1.4614 |
| cross5 | train | 44 | 30 | 68.182 | 3.29872 | 2.9008 | 1.3537 |
| cross5 | validation | 31 | 15 | 48.387 | -0.18503 | 0.9259 | 0.9876 |
| cross5 | test | 36 | 23 | 63.889 | 4.08236 | 2.4122 | 1.3634 |
| phase_wave2 | train | 45 | 30 | 66.667 | 2.97987 | 2.6533 | 1.3267 |
| phase_wave2 | validation | 30 | 15 | 50 | 0.41072 | 1.159 | 1.159 |
| phase_wave2 | test | 32 | 21 | 65.625 | 3.81321 | 2.3565 | 1.2344 |
| phase_wave12 | train | 26 | 19 | 73.077 | 3.1796 | 2.624 | 0.9667 |
| phase_wave12 | validation | 23 | 12 | 52.174 | 0.53957 | 1.2125 | 1.1114 |
| phase_wave12 | test | 17 | 9 | 52.941 | 0.94097 | 1.248 | 1.1093 |
| phase_reversal | train | 2 | 1 | 50 | 1.88557 | 1.4194 | 1.4194 |
| phase_reversal | validation | 9 | 7 | 77.778 | 3.98836 | 10.9846 | 3.1384 |
| phase_reversal | test | 6 | 4 | 66.667 | -1.18674 | 0.5973 | 0.2987 |
| phase_wave2_hist | train | 45 | 30 | 66.667 | 2.97987 | 2.6533 | 1.3267 |
| phase_wave2_hist | validation | 30 | 15 | 50 | 0.41072 | 1.159 | 1.159 |
| phase_wave2_hist | test | 32 | 21 | 65.625 | 3.81321 | 2.3565 | 1.2344 |

## Commodities — risk_qualified
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 88 | 43 | 48.864 | 2.93301 | 1.8399 | 1.9255 |
| original | validation | 44 | 19 | 43.182 | 1.31261 | 1.3065 | 1.719 |
| original | test | 63 | 34 | 53.968 | 5.04039 | 2.4103 | 2.0559 |
| matched_original | train | 88 | 43 | 48.864 | 2.93301 | 1.8399 | 1.9255 |
| matched_original | validation | 44 | 19 | 43.182 | 1.31261 | 1.3065 | 1.719 |
| matched_original | test | 63 | 34 | 53.968 | 5.04039 | 2.4103 | 2.0559 |
| hist_direction | train | 76 | 35 | 46.053 | 1.651 | 1.4319 | 1.6774 |
| hist_direction | validation | 41 | 18 | 43.902 | 1.51781 | 1.3569 | 1.7339 |
| hist_direction | test | 58 | 33 | 56.897 | 5.60971 | 2.6577 | 2.0134 |
| cross5 | train | 44 | 23 | 52.273 | 3.66809 | 2.1164 | 1.9323 |
| cross5 | validation | 25 | 13 | 52 | 4.18489 | 2.1156 | 1.9529 |
| cross5 | test | 41 | 25 | 60.976 | 5.54202 | 2.7544 | 1.7628 |
| phase_wave2 | train | 29 | 15 | 51.724 | 3.10679 | 1.852 | 1.7286 |
| phase_wave2 | validation | 22 | 12 | 54.545 | 4.74681 | 2.3423 | 1.9519 |
| phase_wave2 | test | 29 | 15 | 51.724 | 4.40841 | 2.1223 | 1.9808 |
| phase_wave12 | train | 13 | 9 | 69.231 | 5.30691 | 3.0759 | 1.3671 |
| phase_wave12 | validation | 12 | 6 | 50 | 3.02414 | 1.9319 | 1.9319 |
| phase_wave12 | test | 19 | 8 | 42.105 | 2.11794 | 1.4712 | 2.023 |
| phase_reversal | train | 3 | 0 | 0 | -6.60203 | 0 |  |
| phase_reversal | validation | 5 | 3 | 60 | 5.36686 | 4.39 | 2.9267 |
| phase_reversal | test | 0 | 0 |  |  |  |  |
| phase_wave2_hist | train | 29 | 15 | 51.724 | 3.10679 | 1.852 | 1.7286 |
| phase_wave2_hist | validation | 22 | 12 | 54.545 | 4.74681 | 2.3423 | 1.9519 |
| phase_wave2_hist | test | 29 | 15 | 51.724 | 4.40841 | 2.1223 | 1.9808 |

## Crypto — historical_max
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 7 | 4 | 57.143 | 3.12682 | 1.6728 | 1.2546 |
| original | validation | 7 | 4 | 57.143 | 3.34718 | 1.6726 | 1.2545 |
| original | test | 55 | 34 | 61.818 | 4.94424 | 2.0326 | 1.2554 |
| matched_original | train | 7 | 4 | 57.143 | 3.12682 | 1.6728 | 1.2546 |
| matched_original | validation | 7 | 4 | 57.143 | 3.34718 | 1.6726 | 1.2545 |
| matched_original | test | 55 | 34 | 61.818 | 4.94424 | 2.0326 | 1.2554 |
| hist_direction | train | 6 | 3 | 50 | 1.4204 | 1.262 | 1.262 |
| hist_direction | validation | 7 | 4 | 57.143 | 3.34718 | 1.6726 | 1.2545 |
| hist_direction | test | 54 | 34 | 62.963 | 5.14044 | 2.0772 | 1.2219 |
| cross5 | train | 3 | 1 | 33.333 | -5.95433 | 0.3456 | 0.6913 |
| cross5 | validation | 0 | 0 |  |  |  |  |
| cross5 | test | 4 | 2 | 50 | 3.93457 | 1.8164 | 1.8164 |
| phase_wave2 | train | 3 | 1 | 33.333 | -5.95433 | 0.3456 | 0.6913 |
| phase_wave2 | validation | 0 | 0 |  |  |  |  |
| phase_wave2 | test | 2 | 1 | 50 | 4.27408 | 1.7273 | 1.7273 |
| phase_wave12 | train | 1 | 0 | 0 | -14.25749 | 0 |  |
| phase_wave12 | validation | 0 | 0 |  |  |  |  |
| phase_wave12 | test | 1 | 0 | 0 | -11.75374 | 0 |  |
| phase_reversal | train | 0 | 0 |  |  |  |  |
| phase_reversal | validation | 1 | 1 | 100 | 8.65805 |  |  |
| phase_reversal | test | 4 | 3 | 75 | 2.7441 | 1.6629 | 0.5543 |
| phase_wave2_hist | train | 3 | 1 | 33.333 | -5.95433 | 0.3456 | 0.6913 |
| phase_wave2_hist | validation | 0 | 0 |  |  |  |  |
| phase_wave2_hist | test | 2 | 1 | 50 | 4.27408 | 1.7273 | 1.7273 |

## Crypto — risk_qualified
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 81 | 36 | 44.444 | 0.98279 | 1.2008 | 1.5009 |
| original | validation | 142 | 63 | 44.366 | 1.93651 | 1.5281 | 1.9162 |
| original | test | 670 | 278 | 41.493 | 1.01968 | 1.2108 | 1.7074 |
| matched_original | train | 81 | 36 | 44.444 | 0.98279 | 1.2008 | 1.5009 |
| matched_original | validation | 142 | 63 | 44.366 | 1.93651 | 1.5281 | 1.9162 |
| matched_original | test | 670 | 278 | 41.493 | 1.01968 | 1.2108 | 1.7074 |
| hist_direction | train | 48 | 19 | 39.583 | 0.09031 | 1.0165 | 1.5515 |
| hist_direction | validation | 91 | 44 | 48.352 | 2.49767 | 1.7242 | 1.8417 |
| hist_direction | test | 517 | 210 | 40.619 | 1.09893 | 1.2255 | 1.7916 |
| cross5 | train | 7 | 2 | 28.571 | -3.66055 | 0.403 | 1.0076 |
| cross5 | validation | 17 | 12 | 70.588 | 5.4971 | 3.4781 | 1.4492 |
| cross5 | test | 90 | 46 | 51.111 | 3.81905 | 1.8972 | 1.8147 |
| phase_wave2 | train | 4 | 2 | 50 | 1.24111 | 1.4025 | 1.4025 |
| phase_wave2 | validation | 6 | 5 | 83.333 | 10.21413 | 9.6973 | 1.9395 |
| phase_wave2 | test | 45 | 25 | 55.556 | 5.19881 | 2.3518 | 1.8815 |
| phase_wave12 | train | 2 | 1 | 50 | 2.85032 | 3.209 | 3.209 |
| phase_wave12 | validation | 3 | 2 | 66.667 | 3.48131 | 2.4822 | 1.2411 |
| phase_wave12 | test | 15 | 8 | 53.333 | 0.59201 | 1.1345 | 0.9926 |
| phase_reversal | train | 0 | 0 |  |  |  |  |
| phase_reversal | validation | 4 | 2 | 50 | 5.99444 | 3.3601 | 3.3601 |
| phase_reversal | test | 29 | 11 | 37.931 | -0.44511 | 0.9261 | 1.5155 |
| phase_wave2_hist | train | 4 | 2 | 50 | 1.24111 | 1.4025 | 1.4025 |
| phase_wave2_hist | validation | 6 | 5 | 83.333 | 10.21413 | 9.6973 | 1.9395 |
| phase_wave2_hist | test | 45 | 25 | 55.556 | 5.19881 | 2.3518 | 1.8815 |

## Forex — historical_max
Baseline exact: true

| Gate | Period | N | Wins | Win % | Mean net % | PF | Payoff |
|---|---|---:|---:|---:|---:|---:|---:|
| original | train | 68 | 31 | 45.588 | -0.00609 | 0.9957 | 1.1885 |
| original | validation | 34 | 12 | 35.294 | -0.958 | 0.364 | 0.6674 |
| original | test | 54 | 33 | 61.111 | 0.80002 | 1.9497 | 1.2407 |
| matched_original | train | 68 | 31 | 45.588 | -0.00609 | 0.9957 | 1.1885 |
| matched_original | validation | 34 | 12 | 35.294 | -0.958 | 0.364 | 0.6674 |
| matched_original | test | 54 | 33 | 61.111 | 0.80002 | 1.9497 | 1.2407 |
| hist_direction | train | 45 | 21 | 46.667 | 0.15793 | 1.1173 | 1.2769 |
| hist_direction | validation | 25 | 8 | 32 | -0.87294 | 0.3854 | 0.819 |
| hist_direction | test | 35 | 22 | 62.857 | 1.01997 | 2.3458 | 1.3862 |
| cross5 | train | 42 | 20 | 47.619 | 0.24118 | 1.1813 | 1.2994 |
| cross5 | validation | 25 | 8 | 32 | -0.87294 | 0.3854 | 0.819 |
| cross5 | test | 32 | 20 | 62.5 | 1.13223 | 2.6301 | 1.578 |
| phase_wave2 | train | 39 | 20 | 51.282 | 0.20436 | 1.1553 | 1.0975 |
| phase_wave2 | validation | 23 | 7 | 30.435 | -0.9303 | 0.3767 | 0.861 |
| phase_wave2 | test | 32 | 20 | 62.5 | 0.97767 | 2.25 | 1.35 |
| phase_wave12 | train | 25 | 14 | 56 | 0.53375 | 1.4162 | 1.1127 |
| phase_wave12 | validation | 17 | 6 | 35.294 | -0.89514 | 0.3899 | 0.7148 |
| phase_wave12 | test | 19 | 13 | 68.421 | 0.88051 | 2.298 | 1.0606 |
| phase_reversal | train | 3 | 1 | 33.333 | -1.30647 | 0.3005 | 0.6011 |
| phase_reversal | validation | 3 | 1 | 33.333 | -0.6621 | 0.0916 | 0.1831 |
| phase_reversal | test | 1 | 1 | 100 | 0.65103 |  |  |
| phase_wave2_hist | train | 39 | 20 | 51.282 | 0.20436 | 1.1553 | 1.0975 |
| phase_wave2_hist | validation | 23 | 7 | 30.435 | -0.9303 | 0.3767 | 0.861 |
| phase_wave2_hist | test | 32 | 20 | 62.5 | 0.97767 | 2.25 | 1.35 |

Conclusion: directional histogram gate preserves 499 of 553 final-period positions, pooled win 65.932% vs 65.461%; weighted mean return 3.2543% vs 3.0598%. Phase W2 66.205%/361 but lower mean return. ETF cross5 75.581%/86, weak earlier periods; strict reversal 70.270%/74 pooled, small and unstable, no independent validation. No approval for live use. 
