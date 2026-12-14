import json

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.security import RunGate, client_key
from app.services.spend import SpendTracker


def req(xff: str | None = None, host: str = "10.0.0.1") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    return Request({"type": "http", "headers": headers, "client": (host, 1234)})


def test_without_a_trusted_proxy_the_forwarded_header_is_ignored():
    assert client_key(req("1.2.3.4"), proxy_hops=0) == "10.0.0.1"


def test_behind_one_proxy_the_address_it_appended_is_used_not_a_forged_one():
    assert client_key(req("6.6.6.6, 203.0.113.9"), proxy_hops=1) == "203.0.113.9"


def test_missing_forwarded_header_falls_back_to_the_socket_address():
    assert client_key(req(None), proxy_hops=1) == "10.0.0.1"


def test_run_gate_limits_then_frees_slots_and_expires_leaked_ones():
    gate = RunGate(1, ttl_s=0.05)
    gate.acquire()
    with pytest.raises(HTTPException):
        gate.acquire()
    gate.release()
    gate.acquire()  # freed
    import time

    time.sleep(0.06)
    gate.acquire()  # the previous slot was never released, but it has expired


def test_spend_counter_never_starts_below_its_seed(tmp_path):
    t = SpendTracker(tmp_path / "s.json", 1.6, already_used_usd=0.9)
    assert t.total_usd == pytest.approx(0.9)
    (tmp_path / "s.json").write_text(
        json.dumps({"total_usd": 1.2, "calls": 3, "by_model": {}}), encoding="utf-8"
    )
    assert SpendTracker(tmp_path / "s.json", 1.6, already_used_usd=0.9).total_usd == pytest.approx(
        1.2
    )
