"""
Position simulator: answers "what if I put $X on this trade" honestly,
by applying the dollar amount to EVERY historical analogue outcome and
reporting the full range -- not a single confident number.
"""

from __future__ import annotations

import numpy as np

from golden_eye.patterns.scanner import PatternReading


def simulate_position(
    reading: PatternReading, dollar_amount: float, leverage: float = 1.0
) -> dict:
    """
    Apply a dollar position size to the historical outcome distribution
    in `reading`, and summarize the realistic range of results.
    """
    if dollar_amount <= 0:
        raise ValueError("dollar_amount must be positive")
    if leverage <= 0:
        raise ValueError("leverage must be positive")

    outcomes = reading.raw_outcomes * leverage
    dollar_outcomes = dollar_amount * outcomes

    win_outcomes = dollar_outcomes[dollar_outcomes > 0]
    loss_outcomes = dollar_outcomes[dollar_outcomes <= 0]

    win_rate = len(win_outcomes) / len(dollar_outcomes) if len(dollar_outcomes) else 0

    return {
        "position_size_usd": dollar_amount,
        "leverage": leverage,
        "num_historical_analogues": len(dollar_outcomes),
        "historical_win_rate": round(win_rate * 100, 1),
        "avg_profit_if_win_usd": round(float(np.mean(win_outcomes)), 2) if len(win_outcomes) else 0.0,
        "avg_loss_if_lose_usd": round(float(np.mean(loss_outcomes)), 2) if len(loss_outcomes) else 0.0,
        "best_case_usd": round(float(np.max(dollar_outcomes)), 2),
        "worst_case_usd": round(float(np.min(dollar_outcomes)), 2),
        "median_outcome_usd": round(float(np.median(dollar_outcomes)), 2),
        "expected_value_usd": round(float(np.mean(dollar_outcomes)), 2),
    }
