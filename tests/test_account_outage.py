"""A customer portal outage must not take the metering sensors down."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace

import aiohttp
import pytest

from custom_components.hep_metering import coordinator as coordinator_module
from custom_components.hep_metering.api import HepRateLimitedError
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

        async def fetch(self):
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
    assert await coordinator._async_fetch_account() == ACCOUNT

    monkeypatch.setattr(coordinator_module, client_name, _client_returning(error))
    with caplog.at_level(logging.WARNING):
        assert await coordinator._async_fetch_account() == ACCOUNT

    assert "customer portal" in caplog.text
    assert "user@example.com" not in caplog.text


async def test_portal_outage_before_first_success_gives_no_account_data(
    monkeypatch,
) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(
        coordinator_module, "HepAccountClient", _client_returning(asyncio.TimeoutError())
    )
    assert await coordinator._async_fetch_account() == {}


@pytest.mark.parametrize("status", [401, 403])
async def test_rejected_credentials_still_fail(monkeypatch, status) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(
        coordinator_module, "HepAccountClient", _client_returning(_response_error(status))
    )
    with pytest.raises(aiohttp.ClientResponseError):
        await coordinator._async_fetch_account()


async def test_rejected_login_body_still_asks_for_reauth(monkeypatch) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(
        coordinator_module, "HepAccountClient", _client_returning(RuntimeError("x"))
    )
    with pytest.raises(coordinator_module.ConfigEntryAuthFailed):
        await coordinator._async_fetch_account()


async def test_rate_limit_is_not_swallowed(monkeypatch) -> None:
    coordinator = _coordinator()
    monkeypatch.setattr(
        coordinator_module,
        "HepAccountClient",
        _client_returning(HepRateLimitedError(429, 60)),
    )
    with pytest.raises(HepRateLimitedError):
        await coordinator._async_fetch_account()
