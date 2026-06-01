"""Tests for the single-wallet field-drift diagnostic."""

from pmbot.diagnostics import _check, _expected_aliases
from pmbot.models import ClosedPosition, Trade, TradedMarketCount


def test_expected_aliases_uses_json_keys():
    aliases = _expected_aliases(ClosedPosition)
    assert "proxyWallet" in aliases   # alias, not the python name `wallet`
    assert "realizedPnl" in aliases
    assert "wallet" not in aliases


class _Stub:
    def __init__(self, payload):
        self._payload = payload

    def raw_get(self, path, params):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_check_detects_missing_and_unmapped_keys():
    stub = _Stub([{"proxyWallet": "0x1", "conditionId": "0xc", "SURPRISE": 1}])
    r = _check(stub, "/closed-positions", {"user": "0x1"}, ClosedPosition)
    assert r.ok
    assert "SURPRISE" in r.unmapped_keys
    assert "realizedPnl" in r.missing_keys
    assert "proxyWallet" not in r.missing_keys


def test_check_clean_response_no_drift():
    stub = _Stub([{"user": "0x1", "traded": 42}])
    r = _check(stub, "/traded", {"user": "0x1"}, TradedMarketCount)
    assert r.ok
    assert r.missing_keys == set()
    assert r.unmapped_keys == set()


def test_check_handles_dict_wrapped_payload():
    stub = _Stub({"data": [{"proxyWallet": "0x1", "conditionId": "0xc", "size": "1",
                            "price": "0.5"}]})
    r = _check(stub, "/trades", {"user": "0x1"}, Trade)
    assert r.ok
    assert r.n_rows == 1


def test_check_catches_network_error():
    stub = _Stub(ConnectionError("blocked"))
    r = _check(stub, "/trades", {"user": "0x1"}, Trade)
    assert r.ok is False
    assert "ConnectionError" in r.error
