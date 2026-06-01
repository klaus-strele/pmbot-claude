"""Stage-4 scoring math (METHODOLOGY.md §6). Pure functions over plain floats.

Each metric takes simple inputs and returns a float, so every one is unit-testable
with known inputs -> known outputs. No I/O, no pydantic, no pandas here.
"""

from __future__ import annotations

import math


def sortino_ratio(returns: list[float], target: float = 0.0) -> float:
    """Mean excess return divided by downside deviation.

    Downside deviation uses only returns below `target`. Returns 0.0 if there is no
    downside (no negative variance to normalize by) to avoid a misleading +inf.
    """
    if not returns:
        return 0.0
    mean_excess = sum(r - target for r in returns) / len(returns)
    downside = [min(r - target, 0.0) for r in returns]
    dd = math.sqrt(sum(d * d for d in downside) / len(returns))
    if dd == 0.0:
        return 0.0
    return mean_excess / dd


def max_drawdown(returns: list[float]) -> float:
    """Largest peak-to-trough drop of the cumulative return curve.

    Returned as a non-negative magnitude (0.0 = no drawdown). Built from a running
    sum of per-resolution returns (i.e. a cumulative PnL curve).
    """
    if not returns:
        return 0.0
    cum = 0.0
    peak = 0.0
    worst = 0.0
    for r in returns:
        cum += r
        peak = max(peak, cum)
        worst = min(worst, cum - peak)
    return -worst


def consistency(returns: list[float], n_buckets: int = 5) -> float:
    """Fraction of time-ordered buckets that are net positive.

    Splits the (chronological) return series into `n_buckets` contiguous chunks and
    measures how many are profitable. A single lucky bucket scores ~1/n; steady
    performance scores ~1.0. Penalizes one-streak accounts as intended by §6.1.
    """
    if not returns:
        return 0.0
    n_buckets = max(1, min(n_buckets, len(returns)))
    size = math.ceil(len(returns) / n_buckets)
    buckets = [returns[i : i + size] for i in range(0, len(returns), size)]
    positive = sum(1 for b in buckets if sum(b) > 0)
    return positive / len(buckets)


def brier_score(forecasts: list[tuple[float, int]]) -> float:
    """Mean squared error of probabilistic forecasts. Lower is better (0 = perfect).

    `forecasts` is a list of (predicted_prob, outcome in {0,1}). For Polymarket we use
    entry price as the implied probability and resolution as the outcome.
    """
    if not forecasts:
        return 0.0
    return sum((p - o) ** 2 for p, o in forecasts) / len(forecasts)


def recency_weights(ages_days: list[float], half_life_days: float) -> list[float]:
    """Exponential-decay weights from age in days. weight = 0.5 ** (age/half_life)."""
    if half_life_days <= 0:
        return [1.0] * len(ages_days)
    return [0.5 ** (age / half_life_days) for age in ages_days]


def weighted_mean(values: list[float], weights: list[float]) -> float:
    total_w = sum(weights)
    if total_w == 0.0:
        return 0.0
    return sum(v * w for v, w in zip(values, weights)) / total_w


def shrink(value: float, pool_mean: float, n: int, k: float) -> float:
    """Empirical-Bayes shrinkage of `value` toward `pool_mean`.

    factor = n / (n + k): small samples pull strongly toward the pool mean, large
    samples keep their own estimate. §6.3.
    """
    factor = n / (n + k)
    return factor * value + (1.0 - factor) * pool_mean


def zscore(values: list[float]) -> list[float]:
    """Standardize a list to mean 0 / std 1. All-equal input -> all zeros."""
    if not values:
        return []
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    std = math.sqrt(var)
    if std == 0.0:
        return [0.0] * len(values)
    return [(v - mean) / std for v in values]
