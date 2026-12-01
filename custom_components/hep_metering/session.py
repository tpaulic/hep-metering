from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_create_clientsession


def create_isolated_session(hass: HomeAssistant) -> aiohttp.ClientSession:
    """Create a session with its own cookie jar.

    The HEP portals keep the login in a cookie. Home Assistant's shared
    session has one cookie jar for every integration and config entry, so
    entries that log in with different HEP accounts would overwrite each
    other's login and fetch data as the wrong user.

    Created during config entry setup, the session is detached on unload.
    """
    return async_create_clientsession(hass, cookie_jar=aiohttp.CookieJar())


@asynccontextmanager
async def temporary_isolated_session(
    hass: HomeAssistant,
) -> AsyncIterator[aiohttp.ClientSession]:
    """Yield an isolated session for a single flow step and detach it after."""
    session = async_create_clientsession(
        hass, auto_cleanup=False, cookie_jar=aiohttp.CookieJar()
    )
    try:
        yield session
    finally:
        session.detach()
