"""Single-wallet diagnostic for the first live run (field-drift detection).

Our models are doc-derived and never tested against live JSON. For one wallet this
fetches each endpoint's raw response, reports which expected keys are present/missing
and which live keys we don't map, then shows the parsed features so you can compare
them against the wallet's public Polymarket profile.
"""

from __future__ import annotations

from dataclasses import dataclass

from pmbot.client import LiveDataClient
from pmbot.features import build_features
from pmbot.models import ClosedPosition, Trade, TradedMarketCount


def _expected_aliases(model: type) -> set[str]:
    """The JSON keys a pydantic model reads (validation alias if set, else name)."""
    out: set[str] = set()
    for name, fld in model.model_fields.items():
        out.add(fld.validation_alias if isinstance(fld.validation_alias, str) else name)
    return out


@dataclass
class EndpointReport:
    path: str
    ok: bool
    n_rows: int
    missing_keys: set[str]      # model expects, live response lacks
    unmapped_keys: set[str]     # live response has, model ignores
    error: str | None = None


def _check(client: LiveDataClient, path: str, params: dict, model: type) -> EndpointReport:
    try:
        payload = client.raw_get(path, params)
    except Exception as exc:  # network/HTTP/JSON — report, don't crash the whole run
        return EndpointReport(path, ok=False, n_rows=0, missing_keys=set(),
                              unmapped_keys=set(), error=f"{type(exc).__name__}: {exc}")

    rows = payload.get("data", payload) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        rows = [rows]

    expected = _expected_aliases(model)
    live_keys: set[str] = set()
    for row in rows:
        if isinstance(row, dict):
            live_keys |= row.keys()

    return EndpointReport(
        path=path,
        ok=True,
        n_rows=len(rows),
        missing_keys=expected - live_keys if live_keys else set(),
        unmapped_keys=live_keys - expected,
    )


def run_wallet_diagnostic(client: LiveDataClient, wallet: str) -> list[EndpointReport]:
    """Probe each per-wallet endpoint and report field drift."""
    return [
        _check(client, "/traded", {"user": wallet}, TradedMarketCount),
        _check(client, "/closed-positions", {"user": wallet}, ClosedPosition),
        _check(client, "/trades", {"user": wallet}, Trade),
    ]


def print_diagnostic(client: LiveDataClient, wallet: str, *, now_ts: float) -> None:
    print(f"\n=== Wallet diagnostic: {wallet} ===\n")

    reports = run_wallet_diagnostic(client, wallet)
    for r in reports:
        if not r.ok:
            print(f"  [FAIL] {r.path}: {r.error}")
            continue
        status = "OK" if not r.missing_keys else "DRIFT"
        print(f"  [{status}] {r.path}  ({r.n_rows} rows)")
        if r.missing_keys:
            print(f"      MISSING expected keys: {sorted(r.missing_keys)}")
        if r.unmapped_keys:
            print(f"      unmapped live keys:    {sorted(r.unmapped_keys)}")

    # Only attempt parsing/feature-building if the core endpoints returned cleanly.
    if any(not r.ok for r in reports):
        print("\n  Skipping feature preview — an endpoint failed above.")
        return

    closed = client.closed_positions(wallet)
    trades = client.trades(wallet)
    feat = build_features(wallet, closed, trades, now_ts=now_ts)

    print("\n  Parsed features (compare against the public profile):")
    print(f"    resolved positions : {feat.n_resolved}")
    print(f"    total realized PnL : {sum(feat.returns):+.2f}")
    print(f"    trades             : {feat.n_trades}")
    print(f"    trades/market      : {feat.trades_per_market:.2f}")
    print(f"    directional imbal. : {feat.directional_imbalance:.2f}")
    hold = feat.median_hold_seconds
    print(f"    median hold (s)    : {hold:.0f}" if hold != float("inf") else
          "    median hold (s)    : n/a (no buy+sell pairs)")
    print(f"    realized/volume    : {feat.realized_to_volume:.4f}")
