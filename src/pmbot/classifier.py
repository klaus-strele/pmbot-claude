"""Stage-3 strategy classifier (METHODOLOGY.md §5.2).

Flags accounts that are likely market-makers / arbitrageurs — uncopyable because
their directional positions are noise, not a view. Excluded regardless of capital.
"""

from __future__ import annotations

from dataclasses import dataclass

from pmbot.config import ClassifierConfig
from pmbot.features import AccountFeatures


@dataclass
class Classification:
    is_market_maker: bool
    reasons: list[str]


def classify(feat: AccountFeatures, cfg: ClassifierConfig) -> Classification:
    """Flag as market-maker only when MULTIPLE signals agree.

    Each signal is weak alone (a high-volume directional trader could trip one), so we
    require >=2 of the four to fire before excluding — keeps genuine takers in.
    """
    reasons: list[str] = []

    if feat.trades_per_market > cfg.max_trades_per_market:
        reasons.append(
            f"high turnover ({feat.trades_per_market:.1f} trades/market "
            f"> {cfg.max_trades_per_market})"
        )
    if feat.directional_imbalance < cfg.max_directional_imbalance:
        reasons.append(
            f"two-sided (imbalance {feat.directional_imbalance:.2f} "
            f"< {cfg.max_directional_imbalance})"
        )
    if feat.median_hold_seconds < cfg.min_hold_seconds:
        reasons.append(
            f"rapid in/out (median hold {feat.median_hold_seconds:.0f}s "
            f"< {cfg.min_hold_seconds:.0f}s)"
        )
    if 0.0 < feat.realized_to_volume < cfg.min_realized_to_volume:
        reasons.append(
            f"spread capture (realized/volume {feat.realized_to_volume:.4f} "
            f"< {cfg.min_realized_to_volume})"
        )

    return Classification(is_market_maker=len(reasons) >= 2, reasons=reasons)
