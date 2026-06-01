"""Tests for the market-maker classifier and feature extraction."""

from datetime import datetime, timezone

from pmbot.classifier import classify
from pmbot.config import ClassifierConfig
from pmbot.features import AccountFeatures, build_features
from pmbot.models import ClosedPosition, Trade

CFG = ClassifierConfig()


def _feat(**kw) -> AccountFeatures:
    base = dict(
        wallet="0x1", n_resolved=60, returns=[1.0] * 60, ages_days=[0.0] * 60,
        forecasts=[(0.5, 1)] * 60, n_trades=120, trades_per_market=2.0,
        directional_imbalance=0.5, median_hold_seconds=10_000.0,
        realized_to_volume=0.05,
    )
    base.update(kw)
    return AccountFeatures(**base)


def test_directional_taker_not_flagged():
    assert classify(_feat(), CFG).is_market_maker is False


def test_market_maker_flagged_on_multiple_signals():
    feat = _feat(
        trades_per_market=10.0,        # high turnover
        directional_imbalance=0.05,    # two-sided
        median_hold_seconds=5.0,       # rapid
        realized_to_volume=0.0005,     # spread capture
    )
    c = classify(feat, CFG)
    assert c.is_market_maker is True
    assert len(c.reasons) >= 2


def test_single_signal_not_enough():
    # Only high turnover; everything else clearly directional.
    feat = _feat(
        trades_per_market=10.0,
        directional_imbalance=0.9,
        median_hold_seconds=50_000.0,
        realized_to_volume=0.1,
    )
    assert classify(feat, CFG).is_market_maker is False


def _ts(epoch: int) -> datetime:
    return datetime.fromtimestamp(epoch, tz=timezone.utc)


def test_build_features_outcomes_and_hold():
    closed = [
        ClosedPosition(proxyWallet="0x1", conditionId="0xc1", avgPrice="0.4",
                       realizedPnl="10.0", timestamp=_ts(1000)),
        ClosedPosition(proxyWallet="0x1", conditionId="0xc2", avgPrice="0.6",
                       realizedPnl="-5.0", timestamp=_ts(2000)),
    ]
    trades = [
        Trade(proxyWallet="0x1", conditionId="0xc1", side="BUY", size="100",
              price="0.4", timestamp=_ts(1000)),
        Trade(proxyWallet="0x1", conditionId="0xc1", side="SELL", size="100",
              price="0.5", timestamp=_ts(1000 + 3600)),
    ]
    feat = build_features("0x1", closed, trades, now_ts=100_000.0)

    assert feat.n_resolved == 2
    assert feat.returns == [10.0, -5.0]            # chronological
    assert feat.forecasts == [(0.4, 1), (0.6, 0)]  # win/loss from PnL sign
    assert feat.median_hold_seconds == 3600.0
    assert feat.directional_imbalance == 0.0       # 1 buy, 1 sell
