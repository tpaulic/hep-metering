from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .api import (
    HepAccountClient,
    HepDataError,
    HepElektraAccountClient,
    HepMeteringClient,
    HepRateLimitedError,
    is_trusted_metering_url,
    metering_api_version,
    normalize_api_base_url,
)
from .const import (
    ACCOUNT_PROVIDER_ELEKTRA,
    ACCOUNT_PROVIDER_HEPI,
    ACCOUNT_PROVIDERS,
    CONF_ACCOUNT_PASSWORD,
    CONF_ACCOUNT_PROVIDER,
    CONF_ACCOUNT_USERNAME,
    CONF_CUSTOM_METERING_API_URL,
    CONF_METERING_API_URL,
    CONF_METERING_API_VERSION,
    CONF_METERING_PASSWORD,
    CONF_METERING_USERNAME,
    CONF_OMM,
    CONF_OMM_ADDRESS,
    CONF_OMM_IS_CONSUMER,
    CONF_OMM_IS_PRODUCER,
    CONF_PLANNED_MONTHLY_PAYMENT,
    DOMAIN,
    METERING_BASE_URL,
)
from .session import temporary_isolated_session

_LOGGER = logging.getLogger(__name__)

ACCOUNT_PROVIDER_NONE = "none"

# Errors of a customer portal login that are reported in the form.
_ACCOUNT_ERRORS = (
    aiohttp.ClientError,
    TimeoutError,
    RuntimeError,
    HepDataError,
    HepRateLimitedError,
    KeyError,
    TypeError,
    ValueError,
)


async def _validate_account(
    hass: Any, provider: str, username: str, password: str
) -> None:
    """Log in to the selected HEP customer portal; raises on failure."""
    async with temporary_isolated_session(hass) as session:
        if provider == ACCOUNT_PROVIDER_ELEKTRA:
            await HepElektraAccountClient(session, username, password).login()
        else:
            await HepAccountClient(session, username, password).login()


def _account_error(err: Exception) -> str:
    if isinstance(err, HepRateLimitedError):
        return "rate_limited"
    if isinstance(err, aiohttp.ClientResponseError) and err.status in (400, 401, 403):
        return "account_auth_failed"
    # HepLoginRejectedError: the portal answered the login with an error.
    if isinstance(err, RuntimeError):
        return "account_auth_failed"
    return "account_cannot_connect"


def _metering_api_url(options: Mapping[str, Any]) -> str:
    """Return the custom, detected, or default metering API URL."""
    return (
        options.get(CONF_CUSTOM_METERING_API_URL)
        or options.get(CONF_METERING_API_URL)
        or METERING_BASE_URL
    )


async def _validate_metering(
    hass: Any, username: str, password: str, base_url: str, omm: str
) -> str | None:
    """Log in to the metering portal; return an error key or None.

    The metering point of the entry must still be on the account, so a login
    of a different HEP account cannot take over an existing entry.
    """
    try:
        async with temporary_isolated_session(hass) as session:
            omm_list = await HepMeteringClient(
                session, username, password, "", base_url
            ).fetch_omm_list()
    except HepRateLimitedError:
        return "rate_limited"
    except aiohttp.ClientResponseError as err:
        return "auth_failed" if err.status in (401, 403) else "cannot_connect"
    except (aiohttp.ClientError, TimeoutError, HepDataError):
        return "cannot_connect"
    except Exception:
        _LOGGER.exception("Unexpected error while checking HEP Metering login")
        return "unknown"

    if not any(str(item.get("sifra")) == str(omm) for item in omm_list):
        return "omm_not_on_account"
    return None


async def async_credential_updates(
    hass: Any,
    data: Mapping[str, Any],
    options: Mapping[str, Any],
    user_input: Mapping[str, Any],
) -> tuple[str | None, dict[str, Any]]:
    """Validate new logins for an existing entry.

    Returns an error key, or the config entry data to update. An empty
    password keeps the stored one (for the same username), so only the login
    that changed has to be entered.
    """
    username = (user_input.get(CONF_METERING_USERNAME) or "").strip()
    password = user_input.get(CONF_METERING_PASSWORD) or (
        data.get(CONF_METERING_PASSWORD)
        if username == data.get(CONF_METERING_USERNAME)
        else ""
    )
    if not username or not password:
        return "missing_credentials", {}

    error = await _validate_metering(
        hass, username, password, _metering_api_url(options), data[CONF_OMM]
    )
    if error:
        return error, {}

    updates: dict[str, Any] = {
        CONF_METERING_USERNAME: username,
        CONF_METERING_PASSWORD: password,
    }

    account_password = user_input.get(CONF_ACCOUNT_PASSWORD)
    if account_password and data.get(CONF_ACCOUNT_USERNAME):
        try:
            await _validate_account(
                hass,
                data.get(CONF_ACCOUNT_PROVIDER) or ACCOUNT_PROVIDER_HEPI,
                data[CONF_ACCOUNT_USERNAME],
                account_password,
            )
        except _ACCOUNT_ERRORS as err:
            return _account_error(err), {}
        updates[CONF_ACCOUNT_PASSWORD] = account_password

    return None, updates


def _credentials_schema(data: Mapping[str, Any]) -> vol.Schema:
    """Form for changing logins; passwords may be left empty to keep them."""
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_METERING_USERNAME, default=data.get(CONF_METERING_USERNAME, "")
        ): str,
        vol.Optional(CONF_METERING_PASSWORD, default=""): str,
    }
    if data.get(CONF_ACCOUNT_USERNAME):
        fields[vol.Optional(CONF_ACCOUNT_PASSWORD, default="")] = str
    return vol.Schema(fields)


class HepMeteringConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._metering_username: str | None = None
        self._metering_password: str | None = None
        self._account_username: str | None = None
        self._account_password: str | None = None
        self._account_provider: str = ACCOUNT_PROVIDER_HEPI
        self._omm_list: list[dict[str, Any]] = []
        self._metering_api_url: str | None = None
        self._metering_api_version: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return HepMeteringOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            self._metering_username = user_input[CONF_METERING_USERNAME]
            self._metering_password = user_input[CONF_METERING_PASSWORD]
            self._account_username = user_input.get(CONF_ACCOUNT_USERNAME)
            self._account_password = user_input.get(CONF_ACCOUNT_PASSWORD)
            self._account_provider = user_input.get(
                CONF_ACCOUNT_PROVIDER, ACCOUNT_PROVIDER_HEPI
            )

            try:
                async with temporary_isolated_session(self.hass) as session:
                    (
                        self._metering_api_url,
                        self._metering_api_version,
                    ) = await HepMeteringClient.detect_base_url(
                        session,
                        self._metering_username,
                        self._metering_password,
                    )
                    client = HepMeteringClient(
                        session=session,
                        username=self._metering_username,
                        password=self._metering_password,
                        omm="",
                        base_url=self._metering_api_url,
                    )
                    self._omm_list = await client.fetch_omm_list()
            except HepRateLimitedError:
                errors["base"] = "rate_limited"
            except aiohttp.ClientResponseError as err:
                if err.status in (401, 403):
                    errors["base"] = "auth_failed"
                else:
                    errors["base"] = "cannot_connect"
            except (aiohttp.ClientError, TimeoutError, HepDataError):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error while configuring HEP Metering")
                errors["base"] = "unknown"
            else:
                if not self._omm_list:
                    errors["base"] = "no_omm_found"
                elif self._account_username and self._account_password:
                    try:
                        await _validate_account(
                            self.hass,
                            self._account_provider,
                            self._account_username,
                            self._account_password,
                        )
                    except _ACCOUNT_ERRORS as err:
                        errors["base"] = _account_error(err)
                if not errors:
                    return await self.async_step_omm()

        schema = vol.Schema(
            {
                vol.Required(CONF_METERING_USERNAME): str,
                vol.Required(CONF_METERING_PASSWORD): str,
                vol.Optional(
                    CONF_ACCOUNT_PROVIDER, default=ACCOUNT_PROVIDER_HEPI
                ): vol.In(ACCOUNT_PROVIDERS),
                vol.Optional(CONF_ACCOUNT_USERNAME): str,
                vol.Optional(CONF_ACCOUNT_PASSWORD): str,
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_omm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        omm_options = {
            item["sifra"]: self._format_omm_label(item)
            for item in self._omm_list
            if item.get("sifra")
        }

        if user_input is not None:
            selected_omm = user_input[CONF_OMM]
            selected_item = next(
                item for item in self._omm_list if item.get("sifra") == selected_omm
            )

            await self.async_set_unique_id(selected_omm)
            self._abort_if_unique_id_configured()

            data: dict[str, Any] = {
                CONF_METERING_USERNAME: self._metering_username,
                CONF_METERING_PASSWORD: self._metering_password,
                CONF_OMM: selected_omm,
                CONF_OMM_ADDRESS: selected_item.get("adresa"),
                CONF_OMM_IS_CONSUMER: selected_item.get("potrosac"),
                CONF_OMM_IS_PRODUCER: selected_item.get("proizvodjac"),
            }

            if self._account_username and self._account_password:
                data[CONF_ACCOUNT_USERNAME] = self._account_username
                data[CONF_ACCOUNT_PASSWORD] = self._account_password
                data[CONF_ACCOUNT_PROVIDER] = self._account_provider

            return self.async_create_entry(
                title=f"HEP {self._format_omm_label(selected_item)}",
                data=data,
                options={
                    CONF_METERING_API_URL: self._metering_api_url,
                    CONF_METERING_API_VERSION: self._metering_api_version,
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_OMM): vol.In(omm_options),
            }
        )

        return self.async_show_form(step_id="omm", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> FlowResult:
        """Start reauthentication after HEP rejected a stored login."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            error, updates = await async_credential_updates(
                self.hass, entry.data, entry.options, user_input
            )
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data_updates=updates)

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_credentials_schema(entry.data),
            errors=errors,
            description_placeholders={"title": entry.title},
        )

    @staticmethod
    def _format_omm_label(item: dict[str, Any]) -> str:
        sifra = item.get("sifra") or "Unknown OMM"
        adresa = (item.get("adresa") or "").strip()

        if adresa:
            return f"{sifra} - {adresa}"

        return str(sifra)


class HepMeteringOptionsFlow(config_entries.OptionsFlow):
    """Options for HEP Metering: customer portal account and API settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        return self.async_show_menu(
            step_id="init", menu_options=["metering", "account", "forecast", "api"]
        )

    async def async_step_metering(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Change the mjerenje.hep.hr login (e.g. after a password change)."""
        errors: dict[str, str] = {}
        data = self.config_entry.data

        if user_input is not None:
            error, updates = await async_credential_updates(
                self.hass, data, self.config_entry.options, user_input
            )
            if error:
                errors["base"] = error
            else:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data={**data, **updates}
                )
                # Saving options reloads the entry with the new login.
                return self.async_create_entry(
                    title="", data=dict(self.config_entry.options)
                )

        return self.async_show_form(
            step_id="metering", data_schema=_credentials_schema(data), errors=errors
        )

    async def async_step_forecast(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Set the planned monthly payment used by the prepayment forecast."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    **self.config_entry.options,
                    CONF_PLANNED_MONTHLY_PAYMENT: round(
                        float(user_input[CONF_PLANNED_MONTHLY_PAYMENT]), 2
                    ),
                },
            )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_PLANNED_MONTHLY_PAYMENT,
                    default=float(
                        self.config_entry.options.get(CONF_PLANNED_MONTHLY_PAYMENT, 0)
                    ),
                ): vol.All(vol.Coerce(float), vol.Range(min=0, max=10000)),
            }
        )
        return self.async_show_form(step_id="forecast", data_schema=schema)

    async def async_step_account(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Set or change the HEP customer portal (HEPI or Elektra) login."""
        errors: dict[str, str] = {}
        current = self.config_entry.data
        current_provider = (
            current.get(CONF_ACCOUNT_PROVIDER, ACCOUNT_PROVIDER_HEPI)
            if current.get(CONF_ACCOUNT_USERNAME)
            else ACCOUNT_PROVIDER_NONE
        )

        if user_input is not None:
            provider = user_input[CONF_ACCOUNT_PROVIDER]
            data = dict(current)

            if provider == ACCOUNT_PROVIDER_NONE:
                for key in (CONF_ACCOUNT_PROVIDER, CONF_ACCOUNT_USERNAME, CONF_ACCOUNT_PASSWORD):
                    data.pop(key, None)
            else:
                username = (user_input.get(CONF_ACCOUNT_USERNAME) or "").strip()
                # An empty password keeps the stored one for the same login.
                password = user_input.get(CONF_ACCOUNT_PASSWORD) or (
                    current.get(CONF_ACCOUNT_PASSWORD)
                    if username == current.get(CONF_ACCOUNT_USERNAME)
                    and provider == current_provider
                    else ""
                )
                if not username or not password:
                    errors["base"] = "account_missing_credentials"
                else:
                    try:
                        await _validate_account(self.hass, provider, username, password)
                    except _ACCOUNT_ERRORS as err:
                        errors["base"] = _account_error(err)
                    else:
                        data.update(
                            {
                                CONF_ACCOUNT_PROVIDER: provider,
                                CONF_ACCOUNT_USERNAME: username,
                                CONF_ACCOUNT_PASSWORD: password,
                            }
                        )

            if not errors:
                self.hass.config_entries.async_update_entry(self.config_entry, data=data)
                # Saving options reloads the entry with the new account.
                return self.async_create_entry(title="", data=dict(self.config_entry.options))

        schema = vol.Schema(
            {
                vol.Required(CONF_ACCOUNT_PROVIDER, default=current_provider): vol.In(
                    (ACCOUNT_PROVIDER_NONE, *ACCOUNT_PROVIDERS)
                ),
                vol.Optional(
                    CONF_ACCOUNT_USERNAME,
                    default=current.get(CONF_ACCOUNT_USERNAME, ""),
                ): str,
                vol.Optional(CONF_ACCOUNT_PASSWORD, default=""): str,
            }
        )
        return self.async_show_form(step_id="account", data_schema=schema, errors=errors)

    async def async_step_api(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            custom_url = normalize_api_base_url(
                user_input.get(CONF_CUSTOM_METERING_API_URL, "")
            )
            if custom_url and not is_trusted_metering_url(custom_url):
                # The metering login would be sent to this URL.
                errors["base"] = "untrusted_api_url"
        if user_input is not None and not errors:
            try:
                async with temporary_isolated_session(self.hass) as session:
                    if custom_url:
                        client = HepMeteringClient(
                            session,
                            self.config_entry.data[CONF_METERING_USERNAME],
                            self.config_entry.data[CONF_METERING_PASSWORD],
                            "",
                            custom_url,
                        )
                        await client.login()
                        selected_url = custom_url
                        selected_version = metering_api_version(custom_url)
                    else:
                        (
                            selected_url,
                            selected_version,
                        ) = await HepMeteringClient.detect_base_url(
                            session,
                            self.config_entry.data[CONF_METERING_USERNAME],
                            self.config_entry.data[CONF_METERING_PASSWORD],
                        )
            except HepRateLimitedError:
                errors["base"] = "rate_limited"
            except aiohttp.ClientResponseError as err:
                if err.status in (401, 403):
                    errors["base"] = "auth_failed"
                else:
                    errors["base"] = "invalid_api_url"
            except (
                aiohttp.ClientError,
                TimeoutError,
                HepDataError,
                ValueError,
            ):
                errors["base"] = "invalid_api_url"
            else:
                return self.async_create_entry(
                    title="",
                    data={
                        **self.config_entry.options,
                        CONF_CUSTOM_METERING_API_URL: custom_url,
                        CONF_METERING_API_URL: selected_url,
                        CONF_METERING_API_VERSION: selected_version,
                    },
                )

        current_custom_url = self.config_entry.options.get(
            CONF_CUSTOM_METERING_API_URL, ""
        )
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_CUSTOM_METERING_API_URL,
                    default=current_custom_url,
                ): str,
            }
        )
        return self.async_show_form(
            step_id="api",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "detected_url": self.config_entry.options.get(
                    CONF_METERING_API_URL, "Not detected"
                ),
                "detected_version": self.config_entry.options.get(
                    CONF_METERING_API_VERSION, "unknown"
                ),
            },
        )
