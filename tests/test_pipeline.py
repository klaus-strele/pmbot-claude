"""End-to-end pipeline run on bundled fixtures."""

from pathlib import Path

from pmbot.client import FixtureDataClient
from pmbot.config import Config
from pmbot.pipeline import run_category

FIXTURES = Path(__file__).resolve().parent.parent / "src" / "pmbot" / "fixtures"
NOW_TS = 1_709_251_200.0  # 2024-03-01 UTC, matches __main__ fixture clock


def _client() -> FixtureDataClient:
    return FixtureDataClient(FIXTURES)


def test_politics_ranking_demotes_lucky_streak():
    result = run_category(_client(), "POLITICS", Config(), now_ts=NOW_TS)

    wallets = [s.wallet for s in result.ranked]
    # Consistent winner beats the lucky-streak account despite LUCK topping raw PnL.
    assert wallets[0] == "0xWIN0"
    assert "0xLUCK" in wallets
    assert wallets.index("0xWIN0") < wallets.index("0xLUCK")


def test_market_maker_excluded():
    result = run_category(_client(), "POLITICS", Config(), now_ts=NOW_TS)
    assert "0xMMMM" in result.excluded_market_maker
    assert "0xMMMM" not in [s.wallet for s in result.ranked]


def test_low_sample_excluded():
    result = run_category(_client(), "POLITICS", Config(), now_ts=NOW_TS)
    assert "0xLOWS" in result.excluded_low_sample
    assert "0xLOWS" not in [s.wallet for s in result.ranked]


def test_categories_are_separate():
    sports = run_category(_client(), "SPORTS", Config(), now_ts=NOW_TS)
    assert [s.wallet for s in sports.ranked] == ["0xSPRT"]


def test_winner_has_lower_drawdown_than_lucky():
    result = run_category(_client(), "POLITICS", Config(), now_ts=NOW_TS)
    by_wallet = {s.wallet: s for s in result.ranked}
    assert by_wallet["0xWIN0"].max_drawdown < by_wallet["0xLUCK"].max_drawdown
    assert by_wallet["0xWIN0"].consistency > by_wallet["0xLUCK"].consistency
