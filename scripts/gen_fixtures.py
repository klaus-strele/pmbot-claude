"""Generate deterministic fixture JSON for offline pipeline runs.

Synthetic wallets, each designed to exercise one part of the ranking logic:

  consistent_winner  — many resolved markets, steady positive realized PnL, low
                       drawdown. Should rank TOP.
  lucky_streak       — one huge win dominates; rest mediocre/negative. High raw PnL
                       but poor consistency + deep drawdown. Should rank BELOW winner.
  market_maker       — huge two-sided trade count, near-zero net direction, tiny
                       holding times, volume >> realized PnL. Should be FILTERED OUT.
  low_sample         — only a handful of resolved markets. Should be FILTERED by the
                       ~40-market sample floor.

Run: uv run python scripts/gen_fixtures.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "src" / "pmbot" / "fixtures"
BASE_TS = 1_700_000_000  # fixed epoch so output is deterministic
DAY = 86_400


def _wallet_dir(wallet: str) -> Path:
    d = ROOT / "wallets" / wallet
    d.mkdir(parents=True, exist_ok=True)
    return d


def _closed(wallet: str, i: int, avg_price: float, realized: float, category: str) -> dict:
    return {
        "proxyWallet": wallet,
        "conditionId": f"0x{wallet[-4:]}{i:04d}",
        "asset": f"tok_{i}",
        "avgPrice": f"{avg_price:.4f}",
        "totalBought": "100.0",
        "realizedPnl": f"{realized:.4f}",
        "timestamp": BASE_TS + i * DAY,
        "title": f"{category} market {i}",
        "outcome": "Yes",
        "endDate": "2024-01-01",
    }


def _trade(wallet: str, i: int, side: str, price: float, size: float, ts: int) -> dict:
    return {
        "proxyWallet": wallet,
        "conditionId": f"0x{wallet[-4:]}{i:04d}",
        "asset": f"tok_{i}",
        "size": f"{size:.2f}",
        "price": f"{price:.4f}",
        "timestamp": ts,
        "outcome": "Yes",
        "transactionHash": f"0xtx{wallet[-4:]}{i:05d}{side[0]}",
        "side": side,
    }


def write(wallet: str, traded: int, closed: list[dict], trades: list[dict]) -> None:
    d = _wallet_dir(wallet)
    (d / "traded.json").write_text(json.dumps({"user": wallet, "traded": traded}, indent=2))
    (d / "closed.json").write_text(json.dumps(closed, indent=2))
    (d / "trades.json").write_text(json.dumps(trades, indent=2))


def gen_consistent_winner(wallet: str, category: str, n: int = 60) -> None:
    closed, trades = [], []
    for i in range(n):
        # Steady edge: small positive PnL most of the time, occasional small loss.
        realized = 8.0 if i % 5 else -3.0
        avg = 0.45
        closed.append(_closed(wallet, i, avg, realized, category))
        # One buy (entry) + one sell (exit) per market, hours apart -> directional taker.
        ts = BASE_TS + i * DAY
        trades.append(_trade(wallet, i, "BUY", avg, 100, ts))
        trades.append(_trade(wallet, i, "SELL", avg + 0.08, 100, ts + 6 * 3600))
    write(wallet, n, closed, trades)


def gen_lucky_streak(wallet: str, category: str, n: int = 60) -> None:
    closed, trades = [], []
    for i in range(n):
        # One monster win, the rest a noisy money-loser -> high total, awful consistency.
        realized = 600.0 if i == 7 else (-6.0 if i % 2 else 4.0)
        avg = 0.5
        closed.append(_closed(wallet, i, avg, realized, category))
        ts = BASE_TS + i * DAY
        trades.append(_trade(wallet, i, "BUY", avg, 100, ts))
        trades.append(_trade(wallet, i, "SELL", avg + 0.02, 100, ts + 6 * 3600))
    write(wallet, n, closed, trades)


def gen_market_maker(wallet: str, category: str, n: int = 80) -> None:
    closed, trades = [], []
    for i in range(n):
        # Spread capture: tiny realized PnL relative to volume.
        realized = 1.5 if i % 2 else -1.0
        closed.append(_closed(wallet, i, 0.5, realized, category))
        # Many rapid two-sided fills per market, seconds apart, balanced buy/sell.
        ts = BASE_TS + i * DAY
        for k in range(10):
            side = "BUY" if k % 2 == 0 else "SELL"
            trades.append(_trade(wallet, i, side, 0.5, 500, ts + k * 5))
    write(wallet, n, closed, trades)


def gen_low_sample(wallet: str, category: str, n: int = 8) -> None:
    closed, trades = [], []
    for i in range(n):
        closed.append(_closed(wallet, i, 0.4, 12.0, category))
        ts = BASE_TS + i * DAY
        trades.append(_trade(wallet, i, "BUY", 0.4, 100, ts))
        trades.append(_trade(wallet, i, "SELL", 0.5, 100, ts + 6 * 3600))
    write(wallet, n, closed, trades)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)

    wallets = {
        "0xWIN0": ("consistent_winner", "POLITICS"),
        "0xLUCK": ("lucky_streak", "POLITICS"),
        "0xMMMM": ("market_maker", "POLITICS"),
        "0xLOWS": ("low_sample", "POLITICS"),
        "0xSPRT": ("consistent_winner", "SPORTS"),
    }
    gen_consistent_winner("0xWIN0", "POLITICS")
    gen_lucky_streak("0xLUCK", "POLITICS")
    gen_market_maker("0xMMMM", "POLITICS")
    gen_low_sample("0xLOWS", "POLITICS")
    gen_consistent_winner("0xSPRT", "SPORTS")

    # Leaderboards: order by raw PnL (as the real API does) so the pipeline must
    # re-rank. lucky_streak tops raw PnL; market_maker present to be filtered.
    politics = [
        {"proxyWallet": "0xLUCK", "userName": "lucky", "pnl": "780.0", "vol": "6000"},
        {"proxyWallet": "0xWIN0", "userName": "winner", "pnl": "372.0", "vol": "12000"},
        {"proxyWallet": "0xMMMM", "userName": "mm", "pnl": "20.0", "vol": "400000"},
        {"proxyWallet": "0xLOWS", "userName": "newbie", "pnl": "96.0", "vol": "800"},
    ]
    sports = [
        {"proxyWallet": "0xSPRT", "userName": "sporty", "pnl": "372.0", "vol": "12000"},
    ]
    (ROOT / "leaderboard_POLITICS.json").write_text(json.dumps(politics, indent=2))
    (ROOT / "leaderboard_SPORTS.json").write_text(json.dumps(sports, indent=2))

    print(f"Fixtures written to {ROOT}")
    for w, (kind, cat) in wallets.items():
        print(f"  {w}  {kind:18s} {cat}")


if __name__ == "__main__":
    main()
