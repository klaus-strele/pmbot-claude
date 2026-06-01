"""CLI: rank Polymarket accounts for copytrading.

Offline (default): runs against bundled fixtures.
    uv run python -m pmbot

Live (when network access is available — the first-run verification milestone):
    uv run python -m pmbot --live

Diagnose one wallet against the live API (field-drift check, first-run spike):
    uv run python -m pmbot --wallet 0x...
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from pmbot.client import FixtureDataClient, LiveDataClient
from pmbot.config import Config
from pmbot.diagnostics import print_diagnostic
from pmbot.models import Category
from pmbot.pipeline import run_category, write_csv

CATEGORIES: tuple[Category, ...] = ("POLITICS", "SPORTS")
FIXTURE_ROOT = Path(__file__).parent / "fixtures"
# Fixed reference time for deterministic recency weighting on fixtures.
FIXTURE_NOW_TS = datetime(2024, 3, 1, tzinfo=timezone.utc).timestamp()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="hit the real Data API")
    ap.add_argument("--wallet", help="diagnose one wallet against the live API and exit")
    ap.add_argument("--out", default="out", help="output directory for CSVs")
    args = ap.parse_args()

    # Diagnostic mode: probe a single wallet live, report field drift, exit.
    if args.wallet:
        with LiveDataClient() as client:
            print_diagnostic(client, args.wallet,
                             now_ts=datetime.now(timezone.utc).timestamp())
        return

    cfg = Config()
    if args.live:
        client = LiveDataClient()
        now_ts = datetime.now(timezone.utc).timestamp()
    else:
        client = FixtureDataClient(FIXTURE_ROOT)
        now_ts = FIXTURE_NOW_TS

    for category in CATEGORIES:
        result = run_category(client, category, cfg, now_ts=now_ts)
        out_path = Path(args.out) / f"{category.lower()}_ranked.csv"
        write_csv(result, out_path)
        print(f"\n=== {category} ===")
        print(f"  ranked: {len(result.ranked)}  "
              f"excluded(MM): {len(result.excluded_market_maker)}  "
              f"excluded(low-sample): {len(result.excluded_low_sample)}")
        for i, s in enumerate(result.ranked, 1):
            print(f"  {i}. {s.wallet}  score={s.composite:+.3f}  "
                  f"sortino={s.sortino:.3f}  dd={s.max_drawdown:.1f}  "
                  f"consist={s.consistency:.2f}  brier={s.brier:.3f}  n={s.n_resolved}")
        print(f"  -> {out_path}")


if __name__ == "__main__":
    main()
