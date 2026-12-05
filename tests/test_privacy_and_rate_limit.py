from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.hep_metering import coordinator as coordinator_module
from custom_components.hep_metering.api import (
    HepAccountClient,
    HepMeteringClient,
    HepRateLimitedError,
    MAX_RETRY_AFTER,
    _request_json,
    parse_retry_after,
    safe_url,
)
from custom_components.hep_metering.coordinator import HepDataCoordinator

OMM = "0123456789"
SECRET_BODY = '{"Ime": "Ana Anić", "Adresa": "Primjer 1", "Token": "abc123"}'


class _FakeResponse:
    def __init__(self, status: int, body: str = "", headers: dict | None = None) -> None:
        self.status = status
        self.reason = "Reason"
        self.headers = headers or {}
        self._body = body

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None

    async def text(self) -> str:
        return self._body

    async def json(self) -> object:
        raise aiohttp.ContentTypeError(AsyncMock(), ())

    def raise_for_status(self) -> None:
        raise aiohttp.ClientResponseError(
            request_info=AsyncMock(), history=(), status=self.status
        )


def _session(response: _FakeResponse) -> SimpleNamespace:
    return SimpleNamespace(request=lambda *args, **kwargs: response)


# --- Logging without personal data -------------------------------------------


def test_safe_url_masks_ids_and_drops_query() -> None:
    url = f"https://mjerenje.hep.hr/mjerenja/v1.1/api/data/omm/{OMM}/krivulja/mjesec/07.2026/smjer/P?token=x"
    assert safe_url(url) == (
        "https://mjerenje.hep.hr/mjerenja/v1.1/api/data/omm/***/krivulja/mjesec/07.2026/smjer/P"
    )
    assert safe_url("https://mojracun.hep.hr/elektra/v1/api/promet/1234567") == (
        "https://mojracun.hep.hr/elektra/v1/api/promet/***"
    )


@pytest.mark.parametrize("status", [400, 500])
async def test_error_responses_are_logged_without_body_or_ids(
    status: int, caplog: pytest.LogCaptureFixture
) -> None:
    url = f"https://mjerenje.hep.hr/mjerenja/v1.1/api/data/omm/{OMM}/x"
    with caplog.at_level(logging.DEBUG), pytest.raises(aiohttp.ClientResponseError):
        await _request_json(_session(_FakeResponse(status, SECRET_BODY)), "GET", url)

    assert f"HTTP {status}" in caplog.text
    for secret in ("Ana", "Primjer", "abc123", OMM):
        assert secret not in caplog.text


async def test_non_json_response_is_logged_without_body(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG), pytest.raises(aiohttp.ContentTypeError):
        await _request_json(
            _session(_FakeResponse(200, SECRET_BODY, {"Content-Type": "text/html"})),
            "GET",
            "https://mojracun.hep.hr/hepi/api/x",
        )

    assert "text/html" in caplog.text
    assert "Ana" not in caplog.text and "abc123" not in caplog.text


async def test_failed_hepi_login_message_has_no_response_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _fake_request(*args: object, **kwargs: object) -> dict:
        return {"Status": 0, "Poruka": "Ana Anić", "Token": "abc123"}

    monkeypatch.setattr("custom_components.hep_metering.api._request_json", _fake_request)

    with pytest.raises(RuntimeError) as err:
        await HepAccountClient(AsyncMock(), "user", "secret").login()

    assert str(err.value) == "HEP account login failed (status 0)"


# --- Rate limiting -----------------------------------------------------------


def test_parse_retry_after() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    assert parse_retry_after(None) is None
    assert parse_retry_after("120") == 120
    assert parse_retry_after("Tue, 01 Dec 2026 12:10:00 GMT", now) == 600
    assert parse_retry_after("Tue, 01 Dec 2026 11:00:00 GMT", now) == 0
    assert parse_retry_after("999999999") == MAX_RETRY_AFTER
    assert parse_retry_after("soon") is None


@pytest.mark.parametrize(
    ("status", "headers", "retry_after"),
    [(429, {"Retry-After": "300"}, 300), (429, {}, None), (503, {"Retry-After": "60"}, 60)],
)
async def test_rate_limit_responses_raise(
    status: int, headers: dict, retry_after: float | None
) -> None:
    with pytest.raises(HepRateLimitedError) as err:
        await _request_json(
            _session(_FakeResponse(status, "", headers)), "GET", "https://mjerenje.hep.hr/x"
        )
    assert err.value.retry_after == retry_after


async def test_503_without_retry_after_is_a_normal_error() -> None:
    with pytest.raises(aiohttp.ClientResponseError):
        await _request_json(_session(_FakeResponse(503)), "GET", "https://mjerenje.hep.hr/x")


async def test_monthly_history_stops_at_first_rate_limit() -> None:
    client = HepMeteringClient(AsyncMock(), "user", "pass", OMM)
    client.login = AsyncMock(return_value=[])
    calls: list[tuple[str, date]] = []

    async def _get_month_data(direction: str, month: date, **_: object) -> list:
        calls.append((direction, month))
        raise HepRateLimitedError(429, 600)

    client.get_month_data = _get_month_data
    months = [date(2026, m, 1) for m in range(1, 11)]

    with pytest.raises(HepRateLimitedError):
        await client.fetch_monthly_totals(months, max_concurrency=1)

    # One request was rate limited; no further requests were sent.
    assert len(calls) == 1


def _coordinator(rate_limit: dict) -> HepDataCoordinator:
    coordinator = HepDataCoordinator.__new__(HepDataCoordinator)
    coordinator._rate_limit = rate_limit
    return coordinator


def test_rate_limit_pause_doubles_and_honours_retry_after() -> None:
    state = {"paused_until": None, "strikes": 0}
    coordinator = _coordinator(state)

    assert coordinator._pause_after_rate_limit(HepRateLimitedError(429, None)) == 3600
    assert coordinator._pause_after_rate_limit(HepRateLimitedError(429, None)) == 7200
    assert coordinator._pause_after_rate_limit(HepRateLimitedError(429, 30000)) == 30000
    for _ in range(10):
        wait = coordinator._pause_after_rate_limit(HepRateLimitedError(429, None))
    assert wait == MAX_RETRY_AFTER
    assert state["paused_until"] is not None


async def test_no_request_is_sent_while_paused() -> None:
    state = {
        "paused_until": datetime.now(timezone.utc) + timedelta(minutes=30),
        "strikes": 1,
    }
    coordinator = _coordinator(state)
    coordinator._async_update_from_hep = AsyncMock()

    with pytest.raises(coordinator_module.UpdateFailed):
        await coordinator._async_update_data()

    coordinator._async_update_from_hep.assert_not_awaited()


async def test_rate_limit_pauses_and_success_resets() -> None:
    state = {"paused_until": None, "strikes": 0}
    coordinator = _coordinator(state)
    coordinator._async_update_from_hep = AsyncMock(
        side_effect=HepRateLimitedError(429, 120)
    )

    with pytest.raises(coordinator_module.UpdateFailed):
        await coordinator._async_update_data()
    assert state["strikes"] == 1 and state["paused_until"] is not None

    # After the pause, a successful update clears the strikes.
    state["paused_until"] = datetime.now(timezone.utc) - timedelta(seconds=1)
    coordinator._async_update_from_hep = AsyncMock(return_value={"ok": True})
    assert await coordinator._async_update_data() == {"ok": True}
    assert state == {"paused_until": None, "strikes": 0}


async def test_http_errors_do_not_leak_the_metering_point_into_update_errors() -> None:
    coordinator = _coordinator({"paused_until": None, "strikes": 0})
    request_info = SimpleNamespace(
        real_url=f"https://mjerenje.hep.hr/mjerenja/v1.1/api/data/omm/{OMM}/x"
    )
    coordinator._async_update_from_hep = AsyncMock(
        side_effect=aiohttp.ClientResponseError(
            request_info=request_info, history=(), status=500
        )
    )

    with pytest.raises(coordinator_module.UpdateFailed) as err:
        await coordinator._async_update_data()

    assert "HTTP 500" in str(err.value)
    assert OMM not in str(err.value)


async def test_unreadable_hep_data_fails_the_update_cleanly() -> None:
    from custom_components.hep_metering.api import HepDataError

    coordinator = _coordinator({"paused_until": None, "strikes": 0})
    coordinator._async_update_from_hep = AsyncMock(
        side_effect=HepDataError("No HEP metering data found")
    )

    with pytest.raises(coordinator_module.UpdateFailed) as err:
        await coordinator._async_update_data()
    assert "No HEP metering data found" in str(err.value)
