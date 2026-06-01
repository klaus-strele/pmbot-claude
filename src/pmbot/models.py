"""Typed data contract for the Polymarket Data API.

Field names and aliases mirror the official `Polymarket/py-sdk` pydantic models
(see METHODOLOGY.md §8). Only the fields the ranking pipeline consumes are kept.

Verified from docs/SDK on 2026-06-01 but NOT yet validated against live JSON —
the first live run is the verification milestone.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["POLITICS", "SPORTS"]
TradeSide = Literal["BUY", "SELL"]


class _ApiModel(BaseModel):
    # Accept API JSON (camelCase aliases) while exposing snake_case attributes.
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class LeaderboardEntry(_ApiModel):
    """One row of GET /v1/leaderboard (category=POLITICS|SPORTS)."""

    wallet: str = Field(validation_alias="proxyWallet")
    user_name: str | None = Field(default=None, validation_alias="userName")
    vol: Decimal | None = None
    pnl: Decimal | None = None


class TradedMarketCount(_ApiModel):
    """GET /traded — cheap distinct-market count for the sample-floor pre-filter."""

    user: str | None = None
    traded: int = 0


class ClosedPosition(_ApiModel):
    """GET /closed-positions — one resolved position with realized P&L exposed."""

    wallet: str = Field(validation_alias="proxyWallet")
    condition_id: str = Field(validation_alias="conditionId")
    token_id: str | None = Field(default=None, validation_alias="asset")
    avg_price: Decimal | None = Field(default=None, validation_alias="avgPrice")
    total_bought: Decimal | None = Field(default=None, validation_alias="totalBought")
    realized_pnl: Decimal | None = Field(default=None, validation_alias="realizedPnl")
    timestamp: datetime | None = None
    title: str | None = None
    outcome: str | None = None
    end_date: date | None = Field(default=None, validation_alias="endDate")


class Trade(_ApiModel):
    """GET /trades?user=… — a single fill. Drives the strategy classifier."""

    wallet: str = Field(validation_alias="proxyWallet")
    condition_id: str = Field(validation_alias="conditionId")
    token_id: str | None = Field(default=None, validation_alias="asset")
    size: Decimal | None = None
    price: Decimal | None = None
    timestamp: datetime | None = None
    outcome: str | None = None
    transaction_hash: str | None = Field(default=None, validation_alias="transactionHash")

    # NOTE: `side` (BUY/SELL) is a documented *query-param filter* on /trades but was
    # NOT observed as a field on the returned Trade model in the SDK. The classifier
    # needs direction, so the client fetches per-side (side=BUY / side=SELL) and tags
    # each trade itself rather than trusting a response field. Kept optional so a
    # client-assigned value (or a live response that does include it) round-trips.
    side: TradeSide | None = None
