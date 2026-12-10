# Nested Elliott subwave research — 2026-12-10

Run: https://github.com/panopoulosg123-lab/ema-scanner/actions/runs/48646317671

## Results
- Matched 2260065 of 2307083 frozen candidate observations (97.962%). Unmatched observations excluded due to differing/retrieved history, not treated as failure or success.
- 153532 configurations with minimum development sample; 7232 qualified on train/validation; 58 finalists after non-overlap checks.
- No finalist met 75% in all periods with net profitability, profit factor >=1.2 and realized payoff >=1.5.
- Exact five-wave proxy: 150734 observations; ABC: 941177; score >=85: 21339. Score is a heuristic, not a probability.
- Costs: hypothetical 0.3% round trip; entry next open; structural stops/targets from prior research. Same-bar stop first. Train 2007–2015, validation 2016–2020, retrospective assessment 2021–2026. Data set based on current symbol universe; survivorship bias and repeated historical research remain.

## Non-overlapping final assessment (0.3% costs)
| Configuration | N | Win % | Net mean % | Actual payoff | PF |
|---|---:|---:|---:|---:|---:|
| Previous Greek control, matched subset | 154 | 52.597 | 4.03691 | 1.945 | 2.1581 |
| Previous US LONG control, matched subset | 1737 | 49.453 | 1.0228 | 1.252 | 1.2249 |
| Best new by developmental win rate: ETF LONG, fib tight + EMA cross | 203 | 45.32 | 0.45334 | 1.394 | 1.1554 |
| Best new by developmental expectancy: US LONG, exact five waves + EMA cross | 459 | 38.78 | 0.50889 | 1.7305 | 1.0962 |
| Best new structural win: LONG, ABC zigzag + EMA cross | 797 | 52.698 | 0.4121 | 1.0264 | 1.1434 |

The matched controls are not new strategies or improvements: the event sample changed. No evidence that newly added strict counting improves sufficiently. Existing paper policies and production Telegram scanner unchanged. The five-wave and ABC rules are heuristic algorithmic structure approximations, not a guarantee of valid Elliott counts. The held-out historical period has already been used in prior research; only prospective evaluation can provide genuinely new evidence.
