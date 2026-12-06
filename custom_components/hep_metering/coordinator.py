from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    HepAccountClient,
    HepDataError,
    HepElektraAccountClient,
    HepiPriceListClient,
    HepLoginRejectedError,
    HepMeteringClient,
    HepRateLimitedError,
    MAX_RETRY_AFTER,
    add_months,
    configured_metering_api_url,
    is_trusted_metering_url,
    period_key,
    safe_url,
)
from .calculations import (
    FORECAST_HORIZON_MONTHS,
    calculate_bills,
    calculate_financial_projection,
    calculate_prepayment_forecast,
    compare_with_hep_kwh,
)
from .const import (
    ACCOUNT_PROVIDER_ELEKTRA,
    ACCOUNT_PROVIDER_HEPI,
    CONF_ACCOUNT_PASSWORD,
    CONF_ACCOUNT_PROVIDER,
    CONF_ACCOUNT_USERNAME,
    CONF_CUSTOM_METERING_API_URL,
    CONF_METERING_API_URL,
    CONF_METERING_API_VERSION,
    CONF_METERING_PASSWORD,
    CONF_METERING_USERNAME,
    CONF_OMM,
    CONF_PLANNED_MONTHLY_PAYMENT,
    DOMAIN,
)
from .session import create_isolated_session
from .tariffs import DEFAULT_TARIFF, HepTariff, elektra_tariff, hepi_tariff

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(hours=1)

# Account data that changes at most once a day (tariff model, monthly kWh
# from the portal); fetched daily and kept between the hourly updates.
_DAILY_ACCOUNT_KEYS = (
    "account_tariff_model",
    "account_tariff_count",
    "account_billed_kwh",
    "account_register_import_kwh",
    "account_register_export_kwh",
)

# After a customer portal rejects the login, it is tried again only this
# often until the login is updated: repeated wrong logins can lock the
# account, and the rejection may also be a passing fault of the portal.
ACCOUNT_LOGIN_RETRY = timedelta(hours=24)

# Rate-limit state per config entry. Kept outside the coordinator so that a
# pause also holds when Home Assistant retries the entry setup.
_RATE_LIMIT_KEY = f"{DOMAIN}_rate_limit"


def _local_now() -> datetime:
    """Home Assistant's local time, without offset (as HEP data uses).

    ``date.today()`` and ``datetime.now()`` use the system time zone, which
    is often UTC in a container: shortly after midnight that is still the
    previous day, and on the first of a month the previous month.
    """
    return dt_util.now().replace(tzinfo=None)


def _update_failed(message: str, retry_after: float | None = None) -> UpdateFailed:
    """Build UpdateFailed, with retry_after where Home Assistant supports it.

    ``retry_after`` was added to UpdateFailed after Home Assistant 2025.1;
    older versions retry at the normal interval, and the coordinator's own
    pause still keeps requests away from HEP until the wait is over.
    """
    if retry_after is not None:
        try:
            return UpdateFailed(message, retry_after=retry_after)
        except TypeError:
            pass
    return UpdateFailed(message)



class HepDataCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.entry = entry
        self.entry_data = dict(entry.data)
        self.websession: aiohttp.ClientSession = create_isolated_session(hass)
        # Totals for complete past months, keyed by YYYY-MM. Past months do not
        # change, so they are fetched once and kept for the forecast.
        self._monthly_history: dict[str, dict[str, Any]] = {}
        # Public price lists (HEP Elektra, HEPI) and the day each was
        # fetched; refreshed once a day.
        self._price_lists: dict[str, tuple[dict[str, Any], date]] = {}
        # Last account data fetched successfully; kept while the customer
        # portal is down so that metering sensors keep working.
        self._last_account: dict[str, Any] = {}
        self._account_last_success: str | None = None
        # When the customer portal last rejected the login (UTC).
        self._account_login_rejected_at: datetime | None = None
        # Tariff model and monthly kWh from the customer portal, which
        # change at most once a day; fetched daily and kept in between.
        self._account_consumption: dict[str, Any] = {}
        self._account_consumption_date: date | None = None
        # Set when HEP answers HTTP 429 (or 503 with Retry-After): no request
        # is sent before "paused_until". Consecutive limits double the wait.
        self._rate_limit: dict[str, Any] = hass.data.setdefault(
            _RATE_LIMIT_KEY, {}
        ).setdefault(entry.entry_id, {"paused_until": None, "strikes": 0})

    @property
    def metering_api_url(self) -> str:
        """Return the custom, detected, or default metering API URL."""
        return configured_metering_api_url(self.entry.options)

    def _metering_client(self, base_url: str | None = None) -> HepMeteringClient:
        return HepMeteringClient(
            self.websession,
            self.entry_data[CONF_METERING_USERNAME],
            self.entry_data[CONF_METERING_PASSWORD],
            self.entry_data[CONF_OMM],
            base_url or self.metering_api_url,
        )

    async def _async_fetch_metering(self) -> dict[str, Any]:
        """Fetch metering data and recover from a retired automatic endpoint."""
        try:
            return await self._metering_client().fetch(_local_now())
        except aiohttp.ClientResponseError as err:
            custom_url = self.entry.options.get(CONF_CUSTOM_METERING_API_URL)
            uses_custom_url = bool(custom_url) and is_trusted_metering_url(custom_url)
            if uses_custom_url or err.status not in (404, 405):
                raise

            _LOGGER.warning(
                "Configured HEP Metering API endpoint %s returned HTTP %s; "
                "running automatic endpoint detection",
                self.metering_api_url,
                err.status,
            )
            detected_url, detected_version = await HepMeteringClient.detect_base_url(
                self.websession,
                self.entry_data[CONF_METERING_USERNAME],
                self.entry_data[CONF_METERING_PASSWORD],
            )
            options = dict(self.entry.options)
            options.update(
                {
                    CONF_METERING_API_URL: detected_url,
                    CONF_METERING_API_VERSION: detected_version,
                }
            )
            self.hass.config_entries.async_update_entry(self.entry, options=options)
            return await self._metering_client(detected_url).fetch(_local_now())

    async def _async_monthly_history(self, today: date) -> dict[str, dict[str, Any]]:
        """Return cached monthly totals for the months the forecast needs.

        The forecast for the next ``FORECAST_HORIZON_MONTHS`` months uses the
        same months of the previous year (and the current month of last year
        on the first day of a month). The previous month comes from the
        regular fetch, so only the older months are requested here.
        """
        current_month = date(today.year, today.month, 1)
        needed = [
            add_months(current_month, offset)
            for offset in range(-FORECAST_HORIZON_MONTHS, -1)
        ]
        needed_periods = {period_key(month) for month in needed}
        self._monthly_history = {
            period: totals
            for period, totals in self._monthly_history.items()
            if period in needed_periods
        }

        missing = [
            month for month in needed if period_key(month) not in self._monthly_history
        ]
        if missing:
            try:
                fetched = await self._metering_client().fetch_monthly_totals(
                    missing, today=today
                )
            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                HepDataError,
                TypeError,
                ValueError,
                KeyError,
            ) as err:
                fetched = {}
                _LOGGER.warning(
                    "Could not fetch HEP monthly history for the prepayment "
                    "forecast: %s",
                    type(err).__name__,
                )
            self._monthly_history.update(fetched)
            still_missing = len(missing) - len(fetched)
            if still_missing:
                _LOGGER.debug(
                    "%s of %s HEP history months could not be fetched; "
                    "retrying on the next update",
                    still_missing,
                    len(missing),
                )

        return dict(self._monthly_history)

    @property
    def account_provider(self) -> str:
        return self.entry_data.get(CONF_ACCOUNT_PROVIDER) or ACCOUNT_PROVIDER_HEPI

    async def _async_fetch_account(self) -> dict[str, Any]:
        """Fetch balance and bills from the configured HEP customer portal."""
        username = self.entry_data.get(CONF_ACCOUNT_USERNAME)
        password = self.entry_data.get(CONF_ACCOUNT_PASSWORD)
        if not (username and password):
            return {}

        rejected_at = self._account_login_rejected_at
        if rejected_at is not None:
            if dt_util.utcnow() - rejected_at < ACCOUNT_LOGIN_RETRY:
                return {
                    **self._last_account,
                    **self._account_portal_status("login_rejected"),
                }
            self._account_login_rejected_at = None

        try:
            now = _local_now()
            with_consumption = self._account_consumption_date != now.date()
            client_class = (
                HepElektraAccountClient
                if self.account_provider == ACCOUNT_PROVIDER_ELEKTRA
                else HepAccountClient
            )
            account = await client_class(
                self.websession, username, password, self.entry_data.get(CONF_OMM)
            ).fetch(now, with_consumption=with_consumption)
            if with_consumption:
                # Also after a failure: tried again tomorrow, not hourly.
                self._account_consumption_date = now.date()
                if any(key in account for key in _DAILY_ACCOUNT_KEYS[2:]):
                    self._account_consumption = {
                        key: account[key]
                        for key in _DAILY_ACCOUNT_KEYS
                        if key in account
                    }
            account = {**self._account_consumption, **account}
        except HepLoginRejectedError:
            return self._account_login_rejected()
        except aiohttp.ClientResponseError as err:
            if err.status in (401, 403):
                return self._account_login_rejected()
            return self._account_unavailable(f"HTTP {err.status}")
        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
            HepDataError,
            TypeError,
            ValueError,
            KeyError,
        ) as err:
            return self._account_unavailable(type(err).__name__)

        self._last_account = account
        self._account_last_success = dt_util.now().isoformat(timespec="seconds")
        return {**account, **self._account_portal_status(None)}

    def _account_portal_status(self, error: str | None) -> dict[str, Any]:
        """Describe the last attempt to reach the customer portal."""
        return {
            "account_portal_available": error is None,
            "account_portal_error": error,
            "account_portal_checked": dt_util.now().isoformat(timespec="seconds"),
            "account_portal_last_success": self._account_last_success,
        }

    def _account_login_rejected(self) -> dict[str, Any]:
        """Ask for a new portal login without stopping the metering sensors.

        Raising ConfigEntryAuthFailed would make Home Assistant stop every
        update of the entry, metering included, although only the customer
        portal login is wrong.
        """
        self._account_login_rejected_at = dt_util.utcnow()
        _LOGGER.warning(
            "HEP customer portal (%s) rejected the login; metering data is "
            "updated, account data is kept from the last successful update. "
            "Update the login in the repair or reauthentication prompt",
            self.account_provider,
        )
        self.entry.async_start_reauth(self.hass)
        return {**self._last_account, **self._account_portal_status("login_rejected")}

    def _account_unavailable(self, reason: str) -> dict[str, Any]:
        """Keep metering going when only the customer portal is down.

        HEP Metering and the customer portals are separate services; one
        being down must not make every sensor unavailable. The last account
        data is kept: its ``account_last_update`` shows how old it is.
        """
        _LOGGER.warning(
            "HEP customer portal (%s) is not available (%s); metering data is "
            "updated, account data is kept from the last successful update",
            self.account_provider,
            reason,
        )
        return {**self._last_account, **self._account_portal_status(reason)}

    async def _async_price_list(
        self, name: str, fetch: Callable[[], Awaitable[dict[str, Any]]]
    ) -> tuple[dict[str, Any] | None, date | None]:
        """Return a public price list, fetched at most once a day.

        On a failed fetch the last list is kept and the fetch is retried on
        the next update; None means the built-in copy is used.
        """
        cached = self._price_lists.get(name)
        today = _local_now().date()
        if cached is None or cached[1] != today:
            try:
                cached = (await fetch(), today)
                self._price_lists[name] = cached
            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                HepDataError,
                TypeError,
                ValueError,
            ) as err:
                _LOGGER.warning(
                    "Could not fetch the %s price list; using the %s prices: %s",
                    name,
                    "last fetched" if cached else "built-in",
                    type(err).__name__,
                )
        return cached if cached else (None, None)

    async def _async_tariff(self, data: dict[str, Any]) -> HepTariff:
        """Return the tariff that matches the customer's supplier."""
        model = data.get("account_tariff_model")
        # Network charges, OIE and PDV come from the HEP Elektra price list
        # for every supplier: it carries the regulated HEP ODS values.
        network, network_date = await self._async_price_list(
            "HEP Elektra",
            HepElektraAccountClient(self.websession, "", "").get_cjenik,
        )

        if data.get("account_provider") == ACCOUNT_PROVIDER_ELEKTRA:
            try:
                return elektra_tariff(model, network, network_date)
            except (KeyError, TypeError, ValueError) as err:
                _LOGGER.warning(
                    "Unexpected HEP Elektra price list; using the built-in "
                    "prices: %s",
                    type(err).__name__,
                )
                return elektra_tariff(model)

        hepi, hepi_date = await self._async_price_list(
            "HEPI", HepiPriceListClient(self.websession).fetch
        )
        try:
            return hepi_tariff(model, hepi, hepi_date, network)
        except (KeyError, TypeError, ValueError) as err:
            _LOGGER.warning(
                "Unexpected HEP price list; using the built-in HEPI prices: %s",
                type(err).__name__,
            )
            return DEFAULT_TARIFF

    def _pause_after_rate_limit(self, err: HepRateLimitedError) -> float:
        """Remember to send nothing to HEP for a while; return the wait in s."""
        self._rate_limit["strikes"] += 1
        backoff = UPDATE_INTERVAL.total_seconds() * 2 ** (self._rate_limit["strikes"] - 1)
        wait = min(max(err.retry_after or 0.0, backoff), float(MAX_RETRY_AFTER))
        self._rate_limit["paused_until"] = dt_util.utcnow() + timedelta(seconds=wait)
        return wait

    async def _async_update_data(self) -> dict[str, Any]:
        paused_until: datetime | None = self._rate_limit["paused_until"]
        if paused_until is not None:
            remaining = (paused_until - dt_util.utcnow()).total_seconds()
            if remaining > 0:
                raise _update_failed(
                    f"Waiting {int(remaining)} s before contacting HEP again "
                    "(HEP asked to limit requests)",
                    remaining,
                )
            self._rate_limit["paused_until"] = None

        try:
            data = await self._async_update_from_hep()
        except HepRateLimitedError as err:
            wait = self._pause_after_rate_limit(err)
            raise _update_failed(
                f"HEP asked to limit requests (HTTP {err.status}); "
                f"next attempt in {int(wait)} s",
                wait,
            ) from err
        except aiohttp.ClientResponseError as err:
            if err.status in (401, 403):
                raise ConfigEntryAuthFailed from err
            # The error text holds the full URL with the metering point code.
            raise _update_failed(
                f"HEP returned HTTP {err.status} for "
                f"{safe_url(str(err.request_info.real_url))}"
            ) from err
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise _update_failed(f"Could not reach HEP: {type(err).__name__}") from err
        except HepDataError as err:
            # The message never holds response data.
            raise _update_failed(str(err)) from err

        self._rate_limit["strikes"] = 0
        return data

    async def _async_update_from_hep(self) -> dict[str, Any]:
        """Fetch everything from HEP and calculate the derived values."""
        data = await self._async_fetch_metering()

        data.update(await self._async_fetch_account())
        tariff = await self._async_tariff(data)
        data.update(calculate_financial_projection(data, tariff))
        data.update(calculate_bills(data, tariff))

        today = _local_now().date()
        history = await self._async_monthly_history(today)
        history[data["previous_month_period"]] = {
            "import_vt_kwh": data.get("previous_import_month_vt_kwh", 0),
            "import_nt_kwh": data.get("previous_import_month_nt_kwh", 0),
            "export_vt_kwh": data.get("previous_export_month_vt_kwh", 0),
            "export_nt_kwh": data.get("previous_export_month_nt_kwh", 0),
            "records": min(
                int(data.get("previous_import_month_records", 0) or 0),
                int(data.get("previous_export_month_records", 0) or 0),
            ),
        }
        data.update(
            calculate_prepayment_forecast(
                data,
                history,
                today,
                tariff,
                planned_monthly_payment=float(
                    self.entry.options.get(CONF_PLANNED_MONTHLY_PAYMENT, 0) or 0
                ),
            )
        )
        data["forecast_has_account_data"] = "balance" in data
        data["kwh_check"] = compare_with_hep_kwh(data, history, tariff)
        return data
