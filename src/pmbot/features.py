"""Turn raw Data API models into per-account features for scoring + classification.

Bridges the `Decimal`/datetime world of the API models into the plain floats the
metrics functions expect.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from pmbot.models import ClosedPosition, Trade


@dataclass
class AccountFeatures:
    wallet: str
    n_resolved: int

    # For scoring (chronological order preserved).
    returns: list[float]          # realized PnL per resolved position
    ages_days: list[float]        # age of each resolution, for recency weighting
    forecasts: list[tuple[float, int]]  # (entry price as implied prob, outcome 0/1)

    # For the strategy classifier.
    n_trades: int
    trades_per_market: float
    directional_imbalance: float  # |buys - sells| / total trades
    median_hold_seconds: float
    realized_to_volume: float     # |sum realized PnL| / gross traded volume


def _outcome_from_pnl(pos: ClosedPosition) -> int:
    """Infer win(1)/loss(0) from realized PnL sign. Closed position => resolved."""
    return 1 if (pos.realized_pnl is not None and pos.realized_pnl > 0) else 0


def build_features(
    wallet: str,
    closed: list[ClosedPosition],
    trades: list[Trade],
    *,
    now_ts: float,
) -> AccountFeatures:
    # --- scoring inputs from resolved positions, ordered chronologically ---
    resolved = sorted(
        [p for p in closed if p.realized_pnl is not None],
        key=lambda p: (p.timestamp.timestamp() if p.timestamp else 0.0),
    )
    returns = [float(p.realized_pnl) for p in resolved]  # type: ignore[arg-type]
    ages_days = [
        max(0.0, (now_ts - (p.timestamp.timestamp() if p.timestamp else now_ts)) / 86_400.0)
        for p in resolved
    ]
    forecasts: list[tuple[float, int]] = [
        (float(p.avg_price), _outcome_from_pnl(p))
        for p in resolved
        if p.avg_price is not None
    ]

    # --- classifier inputs from raw trades ---
    n_trades = len(trades)
    markets = {t.condition_id for t in trades}
    trades_per_market = n_trades / len(markets) if markets else 0.0

    buys = sum(1 for t in trades if t.side == "BUY")
    sells = sum(1 for t in trades if t.side == "SELL")
    directional_imbalance = abs(buys - sells) / n_trades if n_trades else 1.0

    median_hold_seconds = _median_hold(trades)

    gross_volume = sum(
        float(t.size) * float(t.price)
        for t in trades
        if t.size is not None and t.price is not None
    )
    realized_total = abs(sum(returns))
    realized_to_volume = realized_total / gross_volume if gross_volume > 0 else 0.0

    return AccountFeatures(
        wallet=wallet,
        n_resolved=len(resolved),
        returns=returns,
        ages_days=ages_days,
        forecasts=forecasts,
        n_trades=n_trades,
        trades_per_market=trades_per_market,
        directional_imbalance=directional_imbalance,
        median_hold_seconds=median_hold_seconds,
        realized_to_volume=realized_to_volume,
    )


def _median_hold(trades: list[Trade]) -> float:
    """Median seconds between first BUY and first SELL within each market.

    Crude proxy for holding time: pairs the earliest buy with the earliest sell per
    market. Markets without both sides are skipped. Returns a large value (long hold)
    when no pair exists, so hold-to-resolution accounts aren't mistaken for scalpers.
    """
    by_market: dict[str, list[Trade]] = {}
    for t in trades:
        by_market.setdefault(t.condition_id, []).append(t)

    holds: list[float] = []
    for ts in by_market.values():
        buys = sorted(
            (t for t in ts if t.side == "BUY" and t.timestamp), key=lambda t: t.timestamp  # type: ignore[arg-type,return-value]
        )
        sells = sorted(
            (t for t in ts if t.side == "SELL" and t.timestamp), key=lambda t: t.timestamp  # type: ignore[arg-type,return-value]
        )
        if buys and sells:
            holds.append(sells[0].timestamp.timestamp() - buys[0].timestamp.timestamp())  # type: ignore[union-attr]

    if not holds:
        return float("inf")
    return median(holds)
