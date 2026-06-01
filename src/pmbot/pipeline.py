"""Orchestration: discover -> reconstruct -> filter -> score -> CSV (§3,4,7).

Category-by-category so politics and sports get separate leaderboards. Pure given a
DataClient and a reference timestamp, so fixture runs are fully reproducible.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from pmbot.classifier import classify
from pmbot.client import DataClient
from pmbot.config import Config
from pmbot.features import AccountFeatures, build_features
from pmbot.models import Category
from pmbot.scoring import AccountScore, score_pool


@dataclass
class CategoryResult:
    category: Category
    ranked: list[AccountScore]
    excluded_market_maker: list[str] = field(default_factory=list)
    excluded_low_sample: list[str] = field(default_factory=list)


def discover_wallets(client: DataClient, category: Category, cfg: Config) -> list[str]:
    """Stage 1 (seed). Leaderboard seed; hybrid expansion is a documented TODO.

    The activity-crawl expansion (METHODOLOGY.md §3 step 2) needs a per-market wallet
    listing endpoint; we seed from the leaderboard here and crawl in a later pass.
    """
    seeds = client.leaderboard(category, cfg.leaderboard_seed_limit)
    return [e.wallet for e in seeds]


def run_category(
    client: DataClient,
    category: Category,
    cfg: Config,
    *,
    now_ts: float,
) -> CategoryResult:
    wallets = discover_wallets(client, category, cfg)

    kept: list[AccountFeatures] = []
    excluded_mm: list[str] = []
    excluded_low: list[str] = []

    for wallet in wallets:
        # Cheap pre-filter before pulling full history (§5.1, GET /traded).
        if client.traded_count(wallet).traded < cfg.scoring.min_resolved_markets:
            excluded_low.append(wallet)
            continue

        closed = client.closed_positions(wallet)
        trades = client.trades(wallet)
        feat = build_features(wallet, closed, trades, now_ts=now_ts)

        # Re-check the floor on actually-resolved positions (traded count includes
        # unresolved markets, so it's only an upper-bound pre-filter).
        if feat.n_resolved < cfg.scoring.min_resolved_markets:
            excluded_low.append(wallet)
            continue

        if classify(feat, cfg.classifier).is_market_maker:
            excluded_mm.append(wallet)
            continue

        kept.append(feat)

    ranked = score_pool(kept, cfg.scoring)
    return CategoryResult(
        category=category,
        ranked=ranked,
        excluded_market_maker=excluded_mm,
        excluded_low_sample=excluded_low,
    )


def write_csv(result: CategoryResult, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(
            ["rank", "wallet", "composite_score", "sortino", "max_drawdown",
             "consistency", "brier", "n_resolved"]
        )
        for i, s in enumerate(result.ranked, start=1):
            w.writerow(
                [i, s.wallet, f"{s.composite:.4f}", f"{s.sortino:.4f}",
                 f"{s.max_drawdown:.2f}", f"{s.consistency:.3f}",
                 f"{s.brier:.4f}", s.n_resolved]
            )
