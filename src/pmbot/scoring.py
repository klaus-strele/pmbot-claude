"""Compose per-account metrics into one per-category ranking score (§6).

Cross-account steps (z-scoring, shrinkage toward the pool mean) happen here because
they need the whole pool at once; single-account math lives in metrics.py.
"""

from __future__ import annotations

from dataclasses import dataclass

from pmbot import metrics
from pmbot.config import ScoringConfig
from pmbot.features import AccountFeatures


@dataclass
class AccountScore:
    wallet: str
    composite: float
    sortino: float
    max_drawdown: float
    consistency: float
    brier: float
    n_resolved: int


def _raw_components(feat: AccountFeatures, cfg: ScoringConfig) -> dict[str, float]:
    weights = metrics.recency_weights(feat.ages_days, cfg.recency_half_life_days)

    # Recency-weight the return series by scaling each return by its weight before
    # the risk metrics see it — recent performance counts more (§6.2).
    wr = [r * w for r, w in zip(feat.returns, weights)]

    return {
        "sortino": metrics.sortino_ratio(wr),
        "drawdown": metrics.max_drawdown(feat.returns),
        "consistency": metrics.consistency(feat.returns),
        "brier": metrics.brier_score(feat.forecasts),
    }


def score_pool(feats: list[AccountFeatures], cfg: ScoringConfig) -> list[AccountScore]:
    """Score a single category's pool. Assumes sample-floor + classifier already applied.

    Steps: raw components per account -> shrink each toward the pool mean by sample
    size -> z-score each component across the pool -> weighted composite.
    """
    if not feats:
        return []

    raw = [_raw_components(f, cfg) for f in feats]
    keys = ["sortino", "drawdown", "consistency", "brier"]

    # Shrink each component toward its pool mean, weighted by sample size (§6.3).
    pool_mean = {k: sum(r[k] for r in raw) / len(raw) for k in keys}
    shrunk = [
        {k: metrics.shrink(r[k], pool_mean[k], f.n_resolved, cfg.shrinkage_k) for k in keys}
        for r, f in zip(raw, feats)
    ]

    # Standardize across the pool so components are comparable before weighting.
    z = {k: metrics.zscore([s[k] for s in shrunk]) for k in keys}

    scores: list[AccountScore] = []
    for i, f in enumerate(feats):
        composite = (
            cfg.w_sortino * z["sortino"][i]
            - cfg.w_drawdown * z["drawdown"][i]
            + cfg.w_consistency * z["consistency"][i]
            - cfg.w_brier * z["brier"][i]
        )
        scores.append(
            AccountScore(
                wallet=f.wallet,
                composite=composite,
                sortino=raw[i]["sortino"],
                max_drawdown=raw[i]["drawdown"],
                consistency=raw[i]["consistency"],
                brier=raw[i]["brier"],
                n_resolved=f.n_resolved,
            )
        )

    scores.sort(key=lambda s: s.composite, reverse=True)
    return scores
