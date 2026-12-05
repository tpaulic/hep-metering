from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.hep_metering import config_flow
from custom_components.hep_metering.api import HepMeteringClient
from custom_components.hep_metering.config_flow import async_credential_updates
from custom_components.hep_metering.const import (
    CONF_ACCOUNT_PASSWORD,
    CONF_ACCOUNT_PROVIDER,
    CONF_ACCOUNT_USERNAME,
    CONF_METERING_PASSWORD,
    CONF_METERING_USERNAME,
    CONF_OMM,
)

OMM = "0123456789"

ENTRY_DATA = {
    CONF_METERING_USERNAME: "user",
    CONF_METERING_PASSWORD: "old-password",
    CONF_OMM: OMM,
    CONF_ACCOUNT_PROVIDER: "elektra",
    CONF_ACCOUNT_USERNAME: "account-user",
    CONF_ACCOUNT_PASSWORD: "old-account-password",
}


@pytest.fixture
def logins(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Fake HEP portals; records the logins that were tried."""
    state: dict[str, Any] = {
        "metering_password": "new-password",
        "omm_list": [{"sifra": OMM}],
        "metering_tried": [],
        "account_tried": [],
        "account_error": None,
    }

    @asynccontextmanager
    async def _session(hass: Any):
        yield AsyncMock()

    async def _fetch_omm_list(client: HepMeteringClient) -> list[dict[str, Any]]:
        state["metering_tried"].append((client.username, client.password))
        if client.password != state["metering_password"]:
            raise aiohttp.ClientResponseError(
                request_info=AsyncMock(), history=(), status=401
            )
        return state["omm_list"]

    async def _validate_account(
        hass: Any, provider: str, username: str, password: str
    ) -> None:
        state["account_tried"].append((provider, username, password))
        if state["account_error"]:
            raise state["account_error"]

    monkeypatch.setattr(config_flow, "temporary_isolated_session", _session)
    monkeypatch.setattr(HepMeteringClient, "fetch_omm_list", _fetch_omm_list)
    monkeypatch.setattr(config_flow, "_validate_account", _validate_account)
    return state


async def test_new_metering_password_is_saved(logins: dict[str, Any]) -> None:
    error, updates = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {CONF_METERING_USERNAME: "user", CONF_METERING_PASSWORD: "new-password"},
    )

    assert error is None
    assert updates == {
        CONF_METERING_USERNAME: "user",
        CONF_METERING_PASSWORD: "new-password",
    }
    assert logins["account_tried"] == []


async def test_wrong_metering_password_is_rejected(logins: dict[str, Any]) -> None:
    error, updates = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {CONF_METERING_USERNAME: "user", CONF_METERING_PASSWORD: "typo"},
    )

    assert error == "auth_failed"
    assert updates == {}


async def test_empty_password_keeps_stored_one_and_changes_account(
    logins: dict[str, Any],
) -> None:
    logins["metering_password"] = "old-password"

    error, updates = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {
            CONF_METERING_USERNAME: "user",
            CONF_METERING_PASSWORD: "",
            CONF_ACCOUNT_PASSWORD: "new-account-password",
        },
    )

    assert error is None
    assert logins["metering_tried"] == [("user", "old-password")]
    assert logins["account_tried"] == [
        ("elektra", "account-user", "new-account-password")
    ]
    assert updates[CONF_ACCOUNT_PASSWORD] == "new-account-password"


async def test_new_username_requires_a_password(logins: dict[str, Any]) -> None:
    error, _ = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {CONF_METERING_USERNAME: "other-user", CONF_METERING_PASSWORD: ""},
    )

    assert error == "missing_credentials"
    assert logins["metering_tried"] == []


async def test_account_without_the_entry_omm_is_rejected(
    logins: dict[str, Any],
) -> None:
    logins["omm_list"] = [{"sifra": "9999999999"}]

    error, _ = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {CONF_METERING_USERNAME: "other-user", CONF_METERING_PASSWORD: "new-password"},
    )

    assert error == "omm_not_on_account"


async def test_wrong_account_password_is_rejected(logins: dict[str, Any]) -> None:
    logins["account_error"] = RuntimeError("login failed")

    error, updates = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {
            CONF_METERING_USERNAME: "user",
            CONF_METERING_PASSWORD: "new-password",
            CONF_ACCOUNT_PASSWORD: "typo",
        },
    )

    assert error == "account_auth_failed"
    assert updates == {}


@pytest.mark.parametrize(
    ("account_error", "expected"),
    [
        ("rejected", "account_auth_failed"),
        ("data", "account_cannot_connect"),
        (ValueError("not JSON"), "account_cannot_connect"),
        (KeyError("Id"), "account_cannot_connect"),
    ],
)
async def test_account_errors_are_shown_in_the_form(
    logins: dict[str, Any], account_error, expected
) -> None:
    from custom_components.hep_metering.api import HepDataError, HepLoginRejectedError

    logins["account_error"] = {
        "rejected": HepLoginRejectedError("status 0"),
        "data": HepDataError("Unexpected HEP account login response"),
    }.get(account_error, account_error)

    error, _ = await async_credential_updates(
        None,
        ENTRY_DATA,
        {},
        {
            CONF_METERING_USERNAME: "user",
            CONF_METERING_PASSWORD: "new-password",
            CONF_ACCOUNT_PASSWORD: "new",
        },
    )

    assert error == expected
