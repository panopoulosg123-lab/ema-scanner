from research.roblox_rule import entries as signals
from research.unified_backtest_metrics import evaluate

def run(frame, asset, group, cost_bps):
    return evaluate(frame, signals(frame, asset, group), cost_bps=cost_bps)
