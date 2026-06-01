"""Tunable parameters for the ranking pipeline (METHODOLOGY.md §9).

All knobs live here so the methodology's "everything is tunable, no black box"
promise is literally true and greppable.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ClassifierConfig:
    """Thresholds for flagging uncopyable market-makers / arbs (§5.2)."""

    max_trades_per_market: float = 4.0   # higher turnover => inventory/MM style
    max_directional_imbalance: float = 0.25  # |buys-sells|/total below this => two-sided
    min_hold_seconds: float = 600.0      # median hold below this => rapid in/out
    min_realized_to_volume: float = 0.01  # realized PnL tiny vs gross volume => spread capture


@dataclass(frozen=True)
class ScoringConfig:
    """Sample floor, shrinkage, recency, and composite weights (§6)."""

    min_resolved_markets: int = 40       # §5.1 sample floor

    # Composite weights over standardized (z-scored) components.
    w_sortino: float = 1.0
    w_drawdown: float = 0.5              # penalty (subtracted)
    w_consistency: float = 0.5
    w_brier: float = 0.3                 # penalty (subtracted)

    # Confidence shrinkage toward the pool mean: factor = n / (n + k). §6.3
    shrinkage_k: float = 30.0

    # Recency weighting of per-resolution returns. §6.2
    recency_half_life_days: float = 180.0


@dataclass(frozen=True)
class Config:
    classifier: ClassifierConfig = field(default_factory=ClassifierConfig)
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    leaderboard_seed_limit: int = 100
