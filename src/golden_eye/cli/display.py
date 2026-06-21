"""
Display: formats PatternReading and simulation results for terminal
output. Kept separate from the business logic in patterns/ and
simulation/ so the CLI can change without touching the engine.
"""

from __future__ import annotations

from golden_eye.patterns.scanner import PatternReading


def print_pattern_reading(reading: PatternReading, asset_name: str = "ASSET") -> None:
    print(f"\n{'=' * 60}")
    print(f"  GOLDEN EYE PATTERN READ -- {asset_name}")
    print(f"{'=' * 60}")
    print(f"  Historical analogues found:   {reading.confidence_sample_size}")
    print(f"  Probability of UP move:       {reading.probability_up * 100:.1f}%")
    print(f"  Forecast horizon:             {reading.horizon_candles} candles")
    print(f"  Expected move (mean):         {reading.expected_move_pct:+.2f}%")
    print(f"  Median move:                  {reading.median_move_pct:+.2f}%")
    print(f"  Best case (90th pct):         {reading.best_case_pct:+.2f}%")
    print(f"  Worst case (10th pct):        {reading.worst_case_pct:+.2f}%")
    print(f"{'=' * 60}")
    if reading.is_low_confidence:
        print("  WARNING: LOW SAMPLE SIZE -- treat this read with skepticism.")
    print()


def print_validation_summary(summary: dict) -> None:
    print(f"\n{'=' * 60}")
    print("  WALK-FORWARD VALIDATION RESULT")
    print(f"{'=' * 60}")
    print(f"  Total out-of-sample tests:    {summary['n_tests']}")
    if summary["accuracy"] is not None:
        print(f"  Directional accuracy:         {summary['accuracy'] * 100:.1f}%")
        print("  (50% = no better than a coin flip)")
    print(f"  Verdict:                       {summary['verdict']}")
    print(f"{'=' * 60}\n")

    if summary["verdict"] == "LIKELY_NOISE":
        print("  This is at or near coin-flip accuracy. The pattern-matching")
        print("  approach has NOT found a meaningful edge for this asset /")
        print("  timeframe / window. Try different parameters, or treat any")
        print("  live reading below with real skepticism.\n")


def print_position_simulation(sim: dict) -> None:
    print(f"\n{'-' * 60}")
    print(f"  SIMULATED POSITION: ${sim['position_size_usd']:.2f} "
          f"(leverage {sim['leverage']}x)")
    print(f"{'-' * 60}")
    print(f"  Based on:                {sim['num_historical_analogues']} historical analogues")
    print(f"  Historical win rate:     {sim['historical_win_rate']}%")
    print(f"  Avg profit if win:       ${sim['avg_profit_if_win_usd']:+.2f}")
    print(f"  Avg loss if lose:        ${sim['avg_loss_if_lose_usd']:+.2f}")
    print(f"  Best case seen:          ${sim['best_case_usd']:+.2f}")
    print(f"  Worst case seen:         ${sim['worst_case_usd']:+.2f}")
    print(f"  Median outcome:          ${sim['median_outcome_usd']:+.2f}")
    print(f"  Expected value:          ${sim['expected_value_usd']:+.2f}")
    print(f"{'-' * 60}")
    print("  This is a historical distribution, NOT a guarantee.")
    print("  Past analogues do not assure future results.\n")
