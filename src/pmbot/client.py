"""Data-access seam: all Polymarket I/O lives behind `DataClient`.

Two implementations:
  - `LiveDataClient`    — httpx against https://data-api.polymarket.com (no auth).
  - `FixtureDataClient` — reads local JSON. Lets the whole pipeline run offline.

Swapping one for the other is the only change needed to go from offline dev to a
live run (METHODOLOGY.md §"data-access seam"). The live client is unverified against
the real API until the network block is lifted — treat the first live run as the spike.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Protocol

import httpx

from pmbot.models import (
    Category,
    ClosedPosition,
    LeaderboardEntry,
    Trade,
    TradedMarketCount,
)

DATA_API_BASE = "https://data-api.polymarket.com"


class DataClient(Protocol):
    """Everything the pipeline needs from Polymarket. Keep this surface minimal."""

    def leaderboard(self, category: Category, limit: int) -> list[LeaderboardEntry]: ...

    def traded_count(self, wallet: str) -> TradedMarketCount: ...

    def closed_positions(self, wallet: str) -> list[ClosedPosition]: ...

    def trades(self, wallet: str) -> list[Trade]: ...


# --------------------------------------------------------------------------- live


class LiveDataClient:
    """Thin client over the public Data API. Handles offset pagination.

    UNVERIFIED against the live API (see module docstring). Field names come from
    the SDK; rate limits and pagination ceilings are unknown until first run.
    """

    def __init__(self, base_url: str = DATA_API_BASE, *, page_size: int = 100, timeout: float = 30.0):
        self._base = base_url.rstrip("/")
        self._page_size = page_size
        self._http = httpx.Client(base_url=self._base, timeout=timeout)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "LiveDataClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _get(self, path: str, params: dict) -> list[dict]:
        resp = self._http.get(path, params=params)
        resp.raise_for_status()
        data = resp.json()
        # Data API list endpoints return a bare JSON array; tolerate {"data": [...]}.
        if isinstance(data, dict):
            data = data.get("data", [])
        return data

    def raw_get(self, path: str, params: dict) -> object:
        """Return the unparsed JSON for one request (no pagination, no model coercion).

        Used by diagnostics to inspect the live response shape and detect field-name
        drift between the real API and our doc-derived models.
        """
        resp = self._http.get(path, params={**params, "limit": self._page_size})
        resp.raise_for_status()
        return resp.json()

    def _paginate(self, path: str, params: dict) -> Iterable[dict]:
        offset = 0
        while True:
            page = self._get(path, {**params, "limit": self._page_size, "offset": offset})
            if not page:
                return
            yield from page
            if len(page) < self._page_size:
                return
            offset += self._page_size

    def leaderboard(self, category: Category, limit: int) -> list[LeaderboardEntry]:
        rows = self._get(
            "/v1/leaderboard",
            {"category": category, "timePeriod": "ALL", "orderBy": "PNL", "limit": limit},
        )
        return [LeaderboardEntry.model_validate(r) for r in rows]

    def traded_count(self, wallet: str) -> TradedMarketCount:
        rows = self._get("/traded", {"user": wallet})
        # /traded returns a single object, not a list.
        row = rows[0] if isinstance(rows, list) and rows else {"user": wallet, "traded": 0}
        return TradedMarketCount.model_validate(row)

    def closed_positions(self, wallet: str) -> list[ClosedPosition]:
        rows = self._paginate("/closed-positions", {"user": wallet, "sortBy": "TIMESTAMP"})
        return [ClosedPosition.model_validate(r) for r in rows]

    def trades(self, wallet: str) -> list[Trade]:
        # Fetch each side separately and tag direction ourselves — the response
        # model does not reliably carry `side` (see models.Trade note).
        out: list[Trade] = []
        for side in ("BUY", "SELL"):
            for r in self._paginate("/trades", {"user": wallet, "side": side}):
                t = Trade.model_validate(r)
                if t.side is None:
                    t.side = side  # type: ignore[assignment]
                out.append(t)
        return out


# ------------------------------------------------------------------------ fixture


class FixtureDataClient:
    """Serves canned JSON from a directory. Layout:

        <root>/leaderboard_<category>.json     list[LeaderboardEntry]
        <root>/wallets/<wallet>/traded.json     TradedMarketCount
        <root>/wallets/<wallet>/closed.json     list[ClosedPosition]
        <root>/wallets/<wallet>/trades.json     list[Trade]
    """

    def __init__(self, root: str | Path):
        self._root = Path(root)

    def _load(self, rel: str) -> object:
        path = self._root / rel
        if not path.exists():
            return []
        return json.loads(path.read_text())

    def leaderboard(self, category: Category, limit: int) -> list[LeaderboardEntry]:
        rows = self._load(f"leaderboard_{category}.json") or []
        return [LeaderboardEntry.model_validate(r) for r in rows[:limit]]

    def traded_count(self, wallet: str) -> TradedMarketCount:
        row = self._load(f"wallets/{wallet}/traded.json")
        if not row:
            return TradedMarketCount(user=wallet, traded=0)
        return TradedMarketCount.model_validate(row)

    def closed_positions(self, wallet: str) -> list[ClosedPosition]:
        rows = self._load(f"wallets/{wallet}/closed.json") or []
        return [ClosedPosition.model_validate(r) for r in rows]

    def trades(self, wallet: str) -> list[Trade]:
        rows = self._load(f"wallets/{wallet}/trades.json") or []
        return [Trade.model_validate(r) for r in rows]
