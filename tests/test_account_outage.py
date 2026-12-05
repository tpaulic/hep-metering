"""A customer portal outage must not take the metering sensors down."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace

import aiohttp
import pytest

from custom_components.hep_metering import coordinator as coordinator_module
from custom_components.hep_metering.api import (
    HepLoginRejectedError,
    HepRateLimitedError,
)
from custom_components.hep_metering.calculations import calculate_financial_projection
from custom_components.hep_metering.const import (
    ACCOUNT_PROVIDER_ELEKTRA,
    ACCOUNT_PROVIDER_HEPI,
    CONF_ACCOUNT_PASSWORD,
    CONF_ACCOUNT_PROVIDER,
    CONF_ACCOUNT_USERNAME,
    CONF_OMM,
)
from custom_components.hep_metering.coordinator import HepDataCoordinator

ACCOUNT = {"balance": -2.14, "account_last_update": "2026-12-03T08:08:00"}


def _client_returning(outcome):
    """Build a fake account client class whose fetch() returns or raises."""

    class _Client:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def fetch(self, *args, **kwargs):
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

    return _Client


def _coordinator(provider: str = ACCOUNT_PROVIDER_HEPI) -> HepDataCoordinator:
    coordinator = HepDataCoordinator.__new__(HepDataCoordinator)
    coordinator.entry_data = {
        CONF_ACCOUNT_USERNAME: "user@example.com",
        CONF_ACCOUNT_PASSWORD: "secret",
        CONF_ACCOUNT_PROVIDER: provider,
        CONF_OMM: "0123456789",
    }
    coordinator.websession = None
    coordinator._last_account = {}
    coordinator._account_last_success = None
    coordinator._account_login_rejected_at = None
    coordinator._account_consumption = {}
    coordinator._account_consumption_date = None
    coordinator.hass = None
    coordinator.reauth_requests = 0

    def _start_reauth(hass) -> None:
        coordinator.reauth_requests += 1

    coordinator.entry = SimpleNamespace(async_start_reauth=_start_reauth)
    return coordinator


def _response_error(status: int) -> aiohttp.ClientResponseError:
    return aiohttp.ClientResponseError(
        request_info=SimpleNamespace(real_url="https://mojracun.hep.hr/hepi/api"),
        history=(),
        status=status,
    )


@pytest.mark.parametrize("provider", [ACCOUNT_PROVIDER_HEPI, ACCOUNT_PROVIDER_ELEKTRA])
@pytest.mark.parametrize(
    "error",
    [
        asyncio.TimeoutError(),
        aiohttp.ClientConnectionError(),
        _response_error(404),
        _response_error(500),
        ValueError("not JSON"),
        coordinator_module.HepDataError("Unexpected HEP account response"),
    ],
)
async def test_portal_outage_keeps_last_account_data(
    monkeypatch, caplog, provider, error
) -> None:
    coordinator = _coordinator(provider)
    client_name = (
        "HepElektraAccountClient"
        if provider == ACCOUNT_PROVIDER_ELEKTRA
        else "HepAccountClient"
    )

    monkeypatch.setattr(coordinator_module, client_name, _client_returning(ACCOUNT))
    ok = await coordinator._async_fetch_account()
    assert ok.items() >= ACCOUNT.items()
    assert ok["account_portal_available"] is True
    assert ok["account_portal_error"] is None
    last_success = ok["account_portal_last_success"]
    assert last_success is not None

    monkeypatch.setattr(coordinator_module, client_name, _client_returning(error))
    with caplog.at_level(logging.WARNING):
        down = await coordinator._async_fetch_account()
    assert down.items() >= ACCOUNT.items()
    assert down["account_portal_available"] is False
    assert down["account_portal_error"]
    assert down["account_portal_last_success"] == last_success

    assert "customer portal" in caplog.text
    assert "user@example.com" not in caplog.text


async def test_portal_outage_before_first_success_gives_no_account_data(
    monkeypatch,
) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(
        coordinator_module, "HepAccountClient", _client_returning(asyncio.TimeoutError())
    )
    data = await coordinator._async_fetch_account()
    assert "balance" not in data
    assert data["account_portal_available"] is False
    assert data["account_portal_last_success"] is None


async def test_no_portal_login_means_no_portal_status() -> None:
    coordinator = _coordinator()
    coordinator.entry_data = {CONF_OMM: "0123456789"}
    assert await coordinator._async_fetch_account() == {}


def test_projection_needs_the_account_balance() -> None:
    month = {
        "import_month_vt_kwh": 100,
        "import_month_nt_kwh": 50,
        "previous_month_period": "2026-11",
    }
    unknown = calculate_financial_projection(month)
    assert unknown["projected_account_balance"] is None
    assert unknown["projection_base_balance"] is None
    # The month estimate does not need the balance.
    assert unknown["estimated_month_result"] is not None

    known = calculate_financial_projection({**month, "balance": 0})
    assert known["projected_account_balance"] is not None
    assert known["projection_base_balance"] == 0


@pytest.mark.parametrize(
    "rejection",
    [
        _response_error(401),
        _response_error(403),
        HepLoginRejectedError("HEP account login failed (status 0)"),
    ],
)
async def test_rejected_portal_login_asks_for_reauth_but_keeps_metering(
    monkeypatch, rejection
) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(coordinator_module, "HepAccountClient", _client_returning(ACCOUNT))
    await coordinator._async_fetch_account()

    monkeypatch.setattr(coordinator_module, "HepAccountClient", _client_returning(rejection))
    # No ConfigEntryAuthFailed: it would stop the metering updates as well.
    data = await coordinator._async_fetch_account()

    assert data.items() >= ACCOUNT.items()
    assert data["account_portal_available"] is False
    assert data["account_portal_error"] == "login_rejected"
    assert coordinator.reauth_requests == 1


async def test_rejected_portal_login_is_not_retried_for_a_day(monkeypatch) -> None:
    coordinator = _coordinator()
    calls: list[int] = []

    class _Rejecting:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def fetch(self, *args, **kwargs):
            calls.append(1)
            raise HepLoginRejectedError("rejected")

    monkeypatch.setattr(coordinator_module, "HepAccountClient", _Rejecting)
    await coordinator._async_fetch_account()
    again = await coordinator._async_fetch_account()
    assert len(calls) == 1
    assert again["account_portal_error"] == "login_rejected"

    coordinator._account_login_rejected_at -= coordinator_module.ACCOUNT_LOGIN_RETRY
    await coordinator._async_fetch_account()
    assert len(calls) == 2


async def test_rate_limit_is_not_swallowed(monkeypatch) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(
        coordinator_module,
        "HepAccountClient",
        _client_returning(HepRateLimitedError(429, 60)),
    )
    with pytest.raises(HepRateLimitedError):
        await coordinator._async_fetch_account()
