from __future__ import annotations

import asyncio
import logging
import re
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

import aiohttp

from .const import (
    ACCOUNT_BASE_URL,
    CONF_CUSTOM_METERING_API_URL,
    CONF_METERING_API_URL,
    ELEKTRA_BASE_URL,
    METERING_API_URLS,
    METERING_BASE_URL,
)
from .tariffs import HEPI_CJENIK_PAGE_URL, parse_hepi_cjenik_csv

_LOGGER = logging.getLogger(__name__)
_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


def normalize_api_base_url(value: str) -> str:
    """Normalize a configured API base URL."""
    return value.strip().rstrip("/")


METERING_API_HOST = "mjerenje.hep.hr"


def is_trusted_metering_url(value: str) -> bool:
    """Return True for an HTTPS URL on the HEP metering portal.

    The metering login is sent to this URL, so a custom URL may only point
    to the official portal (another API version), never to another host.
    """
    try:
        parsed = urlsplit(normalize_api_base_url(value))
        port = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.hostname == METERING_API_HOST
        and port in (None, 443)
        and not parsed.username
        and not parsed.password
    )


def configured_metering_api_url(options: Mapping[str, Any]) -> str:
    """Return the custom, detected, or default metering API URL.

    Only URLs on the official metering portal are used: the metering login
    is sent to this URL. An older version could store another URL.
    """
    for url in (
        options.get(CONF_CUSTOM_METERING_API_URL),
        options.get(CONF_METERING_API_URL),
    ):
        if url and is_trusted_metering_url(url):
            return normalize_api_base_url(url)
    return METERING_BASE_URL


def metering_api_version(base_url: str) -> str:
    """Return the version segment from a known metering API URL."""
    parts = normalize_api_base_url(base_url).split("/")
    try:
        api_index = len(parts) - 1 - parts[::-1].index("api")
    except ValueError:
        return "custom"
    return parts[api_index - 1] if api_index > 0 else "custom"


# Longest wait honoured from a Retry-After header.
MAX_RETRY_AFTER = 24 * 60 * 60

_ID_IN_PATH = re.compile(r"\d{5,}")


class HepRateLimitedError(Exception):
    """HEP asked the integration to slow down (HTTP 429, or 503 with Retry-After).

    ``retry_after`` is the wait in seconds that HEP asked for, or None.
    It is deliberately not an aiohttp error, so callers that retry on
    connection errors do not retry this one.
    """

    def __init__(self, status: int, retry_after: float | None) -> None:
        super().__init__(f"HEP returned HTTP {status}; retry after {retry_after} s")
        self.status = status
        self.retry_after = retry_after


class HepDataError(Exception):
    """HEP answered, but with data the integration cannot read.

    Usually a portal change or a temporary fault on HEP's side; the message
    never contains response data.
    """


class HepLoginRejectedError(RuntimeError):
    """A customer portal rejected the login in its response body.

    The portals answer a wrong password with HTTP 200 and an error body.
    """


def parse_retry_after(value: str | None, now: datetime | None = None) -> float | None:
    """Return the Retry-After wait in seconds (delta-seconds or HTTP date)."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        seconds = float(value)
    else:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        seconds = (when - (now or datetime.now(timezone.utc))).total_seconds()
    return min(max(seconds, 0.0), float(MAX_RETRY_AFTER))


def safe_url(url: str) -> str:
    """Return a URL fit for logs: no query, IDs in the path masked.

    Paths contain the metering point code (OMM) and customer IDs.
    """
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.hostname}{_ID_IN_PATH.sub('***', parts.path)}"


async def _request_json(
    session: aiohttp.ClientSession,
    method: str,
    url: str,
    *,
    log_errors: bool = True,
    **kwargs: Any,
) -> Any:
    """Request JSON and log HTTP diagnostics without personal data.

    Response bodies are never logged: they can contain names, addresses,
    customer IDs or tokens. Only the status, reason and content type are.
    """
    log = _LOGGER.error if log_errors else _LOGGER.debug
    try:
        async with session.request(
            method,
            url,
            timeout=_REQUEST_TIMEOUT,
            **kwargs,
        ) as resp:
            _check_response(resp, method, url, log)
            try:
                return await resp.json()
            except (aiohttp.ContentTypeError, ValueError):
                log(
                    "HEP API returned a non-JSON response: %s %s; content_type=%s",
                    method,
                    safe_url(url),
                    resp.headers.get("Content-Type"),
                )
                raise
    except (aiohttp.ClientConnectionError, asyncio.TimeoutError) as err:
        log(
            "HEP API request failed: %s %s: %s",
            method,
            safe_url(url),
            type(err).__name__,
        )
        raise


def _check_response(resp: Any, method: str, url: str, log: Any) -> None:
    """Raise for rate limits and HTTP errors, logging without the body."""
    retry_after = parse_retry_after(resp.headers.get("Retry-After"))
    if resp.status == 429 or (resp.status == 503 and retry_after is not None):
        _LOGGER.warning(
            "HEP is limiting requests: %s %s returned HTTP %s; "
            "pausing requests for %s s",
            method,
            safe_url(url),
            resp.status,
            retry_after if retry_after is not None else "a while",
        )
        raise HepRateLimitedError(resp.status, retry_after)

    if resp.status >= 400:
        log(
            "HEP API request failed: %s %s returned HTTP %s (%s)",
            method,
            safe_url(url),
            resp.status,
            resp.reason,
        )
        resp.raise_for_status()


async def _request_bytes(session: aiohttp.ClientSession, url: str) -> bytes:
    """GET a public page or file; failures are logged as warnings."""
    try:
        async with session.get(url, timeout=_REQUEST_TIMEOUT) as resp:
            _check_response(resp, "GET", url, _LOGGER.warning)
            return await resp.read()
    except (aiohttp.ClientConnectionError, asyncio.TimeoutError) as err:
        _LOGGER.warning(
            "HEP request failed: GET %s: %s", safe_url(url), type(err).__name__
        )
        raise


HEPI_HOST = "hepi.hep.hr"
_CSV_LINK = re.compile(r"""href=["']([^"']+?\.csv(?:\?[^"']*)?)["']""", re.IGNORECASE)


@dataclass
class HepiPriceListClient:
    """Reads the public HEPI household price list; no login is needed."""

    session: aiohttp.ClientSession
    page_url: str = HEPI_CJENIK_PAGE_URL

    def csv_url(self, page: str) -> str:
        """Return the price list CSV linked from the page, on the HEPI host."""
        for match in _CSV_LINK.finditer(page):
            url = urljoin(self.page_url, match.group(1).replace("&amp;", "&"))
            parsed = urlsplit(url)
            if parsed.scheme in ("http", "https") and parsed.hostname == HEPI_HOST:
                return parsed._replace(scheme="https").geturl()
        raise ValueError("No price list CSV link on the HEPI price list page")

    async def fetch(self) -> dict[str, Any]:
        page = (await _request_bytes(self.session, self.page_url)).decode(
            "utf-8", errors="replace"
        )
        data = await _request_bytes(self.session, self.csv_url(page))
        # The CSV is saved in Windows-1250; only ASCII labels and numbers
        # are read from it.
        return parse_hepi_cjenik_csv(data.decode("cp1250", errors="replace"))


# Quarter-hour readings in a day (92 or 100 on the clock change days).
READINGS_PER_DAY = 96
READING_INTERVAL = timedelta(minutes=15)


def interval_start(item: dict[str, Any]) -> datetime:
    """Return when the quarter hour of a metering reading started.

    HEP stamps each reading with the end of its interval: the reading at
    07:00 is the energy from 06:45 to 07:00, and the one at 00:00 belongs to
    the day before. A month's data runs from 00:15 on the 1st to 00:00 on
    the 1st of the next month. Tariff and day are taken from the start.
    """
    return datetime.fromisoformat(item["Datum"]) - READING_INTERVAL


def parse_value(value: Any) -> float:
    return float(str(value).replace(",", "."))


# HEP metering timestamps are local Croatian time without an offset.
CROATIA_TZ = ZoneInfo("Europe/Zagreb")


def is_high_tariff(dt: datetime) -> bool:
    """Return True when ``dt`` (Croatian local time) falls in the VT period.

    HEP ODS: VT is 07:00-21:00 in winter time and 08:00-22:00 in summer
    (daylight saving) time, the same hours on the CET clock. Summer time
    runs from the last Sunday of March to the last Sunday of October, so it
    is read from the time zone, not from the month. Sundays and holidays are
    not treated differently.
    """
    local = dt if dt.tzinfo else dt.replace(tzinfo=CROATIA_TZ)
    if local.dst():
        return 8 <= local.hour < 22
    return 7 <= local.hour < 21


def _now_or(now: datetime | None) -> datetime:
    """Return ``now`` or the system local time when it is not given.

    Home Assistant passes its own local time: the system time zone of a
    container is often UTC, which would move the day boundary.
    """
    return now if now is not None else datetime.now()


def first_day_of_month(value: date) -> date:
    return date(value.year, value.month, 1)


def previous_month(value: date) -> date:
    first_day = first_day_of_month(value)
    return first_day - timedelta(days=1)


def add_months(value: date, months: int) -> date:
    """Return the first day of the month ``months`` away from ``value``."""
    index = value.year * 12 + value.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


def period_key(value: date) -> str:
    return value.strftime("%Y-%m")


def parse_period_from_datetime(value: Any) -> str | None:
    if not value:
        return None

    try:
        return datetime.fromisoformat(str(value)).strftime("%Y-%m")
    except ValueError:
        return None


@dataclass
class HepMeteringClient:
    session: aiohttp.ClientSession
    username: str
    password: str
    omm: str
    base_url: str = METERING_BASE_URL
    log_http_errors: bool = True

    def __post_init__(self) -> None:
        self.base_url = normalize_api_base_url(self.base_url)

    @classmethod
    async def detect_base_url(
        cls,
        session: aiohttp.ClientSession,
        username: str,
        password: str,
        candidates: tuple[str, ...] = METERING_API_URLS,
    ) -> tuple[str, str]:
        """Find the first supported metering API endpoint."""
        last_error: Exception | None = None

        for candidate in candidates:
            candidate = normalize_api_base_url(candidate)
            client = cls(session, username, password, "", candidate, False)
            try:
                await client.login()
            except aiohttp.ClientResponseError as err:
                if err.status in (401, 403):
                    # The endpoint exists; credentials were rejected.
                    raise
                last_error = err
                _LOGGER.debug(
                    "HEP Metering API candidate %s is unavailable (HTTP %s)",
                    candidate,
                    err.status,
                )
            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                HepDataError,
                ValueError,
            ) as err:
                last_error = err
                _LOGGER.debug(
                    "HEP Metering API candidate %s could not be used: %s",
                    candidate,
                    err,
                )
            else:
                version = metering_api_version(candidate)
                _LOGGER.info("Detected HEP Metering API %s at %s", version, candidate)
                return candidate, version

        raise HepDataError(
            "No supported HEP Metering API endpoint found"
        ) from last_error

    async def login(self) -> list[dict[str, Any]]:
        data = await _request_json(
            self.session,
            "POST",
            f"{self.base_url}/user/login",
            log_errors=self.log_http_errors,
            json={"Username": self.username, "Password": self.password, "Token": ""},
        )
        if not isinstance(data, list):
            raise HepDataError("Unexpected HEP Metering login response")
        return data

    async def fetch_omm_list(self) -> list[dict[str, Any]]:
        login_data = await self.login()
        omm_list: list[dict[str, Any]] = []

        for account in login_data:
            account_name = account.get("Naziv")
            account_oib = account.get("Oib")

            for item in account.get("OmmList", []):
                omm_code = item.get("Sifra")
                if not omm_code:
                    continue

                omm_list.append(
                    {
                        "sifra": omm_code,
                        "adresa": item.get("Adresa"),
                        "oib": item.get("Oib") or account_oib,
                        "naziv": account_name,
                        "potrosac": item.get("Potrosac"),
                        "proizvodjac": item.get("Proizvodjac"),
                        "obracun": item.get("Obracun"),
                        "mjesec_od": item.get("MjesecOd"),
                        "mjesec_do": item.get("MjesecDo"),
                    }
                )

        return omm_list

    async def get_month_data(
        self, direction: str, target_date: date, *, log_errors: bool | None = None
    ) -> list[dict[str, Any]]:
        month = target_date.strftime("%m.%Y")
        url = f"{self.base_url}/data/omm/{self.omm}/krivulja/mjesec/{month}/smjer/{direction}"
        data = await _request_json(
            self.session,
            "POST",
            url,
            log_errors=self.log_http_errors if log_errors is None else log_errors,
        )
        if not isinstance(data, list):
            raise HepDataError("Unexpected HEP Metering data response")
        return data

    @staticmethod
    def group_by_day(items: list[dict[str, Any]]) -> dict[date, dict[str, float | int]]:
        result: dict[date, dict[str, float | int]] = defaultdict(
            lambda: {
                "kwh": 0.0,
                "vt_kwh": 0.0,
                "nt_kwh": 0.0,
                "records": 0,
                "nonzero_records": 0,
            }
        )
        for item in items:
            if item.get("Status") != "0":
                continue
            dt = interval_start(item)
            d = dt.date()
            power_kw = parse_value(item["Value"])
            energy_kwh = power_kw * 0.25
            result[d]["kwh"] = float(result[d]["kwh"]) + energy_kwh
            if is_high_tariff(dt):
                result[d]["vt_kwh"] = float(result[d]["vt_kwh"]) + energy_kwh
            else:
                result[d]["nt_kwh"] = float(result[d]["nt_kwh"]) + energy_kwh
            result[d]["records"] = int(result[d]["records"]) + 1
            if power_kw > 0:
                result[d]["nonzero_records"] = int(result[d]["nonzero_records"]) + 1
        return result

    @staticmethod
    def merge_day_groups(
        *groups: dict[date, dict[str, float | int]],
    ) -> dict[date, dict[str, float | int]]:
        merged: dict[date, dict[str, float | int]] = {}
        for group in groups:
            merged.update(group)
        return merged

    @staticmethod
    def sum_month(items: list[dict[str, Any]], today: date) -> dict[str, float | int]:
        total = vt = nt = 0.0
        records = nonzero = 0
        for item in items:
            if item.get("Status") != "0":
                continue
            dt = interval_start(item)
            if dt.date() >= today:
                continue
            power_kw = parse_value(item["Value"])
            energy_kwh = power_kw * 0.25
            total += energy_kwh
            if is_high_tariff(dt):
                vt += energy_kwh
            else:
                nt += energy_kwh
            records += 1
            if power_kw > 0:
                nonzero += 1
        return {
            "kwh": round(total, 3),
            "vt_kwh": round(vt, 3),
            "nt_kwh": round(nt, 3),
            "records": records,
            "nonzero_records": nonzero,
        }

    @staticmethod
    def complete_or_nearly_complete_days(
        import_days: dict[date, dict[str, float | int]],
        export_days: dict[date, dict[str, float | int]],
        today: date,
    ) -> list[date]:
        candidate_days = [
            d for d in set(import_days.keys()) & set(export_days.keys()) if d < today
        ]

        valid_days = [
            d
            for d in candidate_days
            if int(import_days[d]["records"]) >= 92
            and int(export_days[d]["records"]) >= 92
        ]

        if valid_days:
            return valid_days

        return candidate_days

    async def fetch_monthly_totals(
        self,
        months: list[date],
        max_concurrency: int = 4,
        *,
        today: date | None = None,
    ) -> dict[str, dict[str, float | int]]:
        """Fetch import/export VT/NT totals for complete past months.

        Returns a mapping of ``YYYY-MM`` to monthly totals. A month for which
        HEP has no data (HTTP 400, e.g. before the metering point existed) is
        returned with ``records`` set to 0. A month that fails for any other
        reason is left out, so the caller can retry it later.
        """
        if not months:
            return {}

        await self.login()
        today = today or _now_or(None).date()
        semaphore = asyncio.Semaphore(max_concurrency)

        rate_limited: list[HepRateLimitedError] = []

        async def _get(direction: str, month: date) -> list[dict[str, Any]]:
            async with semaphore:
                if rate_limited:
                    # HEP asked to slow down: send no further requests.
                    raise rate_limited[0]
                try:
                    return await self.get_month_data(
                        direction, month, log_errors=False
                    )
                except HepRateLimitedError as err:
                    rate_limited.append(err)
                    raise
                except aiohttp.ClientResponseError as err:
                    if err.status == 400:
                        return []
                    raise

        month_starts = [first_day_of_month(month) for month in months]
        responses = await asyncio.gather(
            *(
                _get(direction, month)
                for month in month_starts
                for direction in ("P", "R")
            ),
            return_exceptions=True,
        )
        if rate_limited:
            raise rate_limited[0]

        result: dict[str, dict[str, float | int]] = {}
        for index, month in enumerate(month_starts):
            import_data = responses[index * 2]
            export_data = responses[index * 2 + 1]
            failed = [r for r in (import_data, export_data) if isinstance(r, BaseException)]
            if failed:
                _LOGGER.debug(
                    "HEP monthly history for %s could not be fetched: %s",
                    period_key(month),
                    type(failed[0]).__name__,
                )
                continue

            try:
                import_month = self.sum_month(import_data, today)
                export_month = self.sum_month(export_data, today)
            except (KeyError, TypeError, ValueError, AttributeError) as err:
                _LOGGER.debug(
                    "HEP monthly history for %s could not be read: %s",
                    period_key(month),
                    type(err).__name__,
                )
                continue
            result[period_key(month)] = {
                "import_vt_kwh": import_month["vt_kwh"],
                "import_nt_kwh": import_month["nt_kwh"],
                "export_vt_kwh": export_month["vt_kwh"],
                "export_nt_kwh": export_month["nt_kwh"],
                "records": min(
                    int(import_month["records"]), int(export_month["records"])
                ),
            }
        return result

    async def fetch(self, now: datetime | None = None) -> dict[str, Any]:
        await self.login()

        now = _now_or(now)
        today = now.date()
        current_month_date = first_day_of_month(today)
        previous_month_date = first_day_of_month(previous_month(today))

        (
            current_import_data,
            current_export_data,
            previous_import_data,
            previous_export_data,
        ) = await asyncio.gather(
            self.get_month_data("P", current_month_date),
            self.get_month_data("R", current_month_date),
            self.get_month_data("P", previous_month_date),
            self.get_month_data("R", previous_month_date),
        )

        try:
            return self._summarize(
                now,
                current_import_data,
                current_export_data,
                previous_import_data,
                previous_export_data,
            )
        except (KeyError, TypeError, ValueError, AttributeError) as err:
            raise HepDataError(
                f"Unexpected HEP Metering data ({type(err).__name__})"
            ) from err

    def _summarize(
        self,
        now: datetime,
        current_import_data: list[dict[str, Any]],
        current_export_data: list[dict[str, Any]],
        previous_import_data: list[dict[str, Any]],
        previous_export_data: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Turn the current and previous month readings into sensor data."""
        today = now.date()
        previous_month_date = first_day_of_month(previous_month(today))

        current_import_days = self.group_by_day(current_import_data)
        current_export_days = self.group_by_day(current_export_data)
        previous_import_days = self.group_by_day(previous_import_data)
        previous_export_days = self.group_by_day(previous_export_data)

        import_days = self.merge_day_groups(previous_import_days, current_import_days)
        export_days = self.merge_day_groups(previous_export_days, current_export_days)

        valid_days = self.complete_or_nearly_complete_days(
            import_days, export_days, today
        )
        if not valid_days:
            raise HepDataError("No HEP metering data found")

        last_day = max(valid_days)
        imp_day = import_days[last_day]
        exp_day = export_days[last_day]

        current_valid_days = self.complete_or_nearly_complete_days(
            current_import_days,
            current_export_days,
            today,
        )

        current_import_month = self.sum_month(current_import_data, today)
        current_export_month = self.sum_month(current_export_data, today)
        previous_import_month = self.sum_month(previous_import_data, today)
        previous_export_month = self.sum_month(previous_export_data, today)

        completed_current_days_count = len(current_valid_days)
        import_month_kwh = float(current_import_month["kwh"])
        export_month_kwh = float(current_export_month["kwh"])
        previous_import_month_kwh = float(previous_import_month["kwh"])
        previous_export_month_kwh = float(previous_export_month["kwh"])

        complete_day = int(imp_day["records"]) == 96 and int(exp_day["records"]) == 96

        # Days the month totals cover, from their 15-minute readings. A day
        # HEP has only partly published counts as part of a day, so the
        # daily average (and the forecast's month extrapolation) uses the
        # same readings as the total it divides.
        import_days_covered = int(current_import_month["records"]) / READINGS_PER_DAY
        export_days_covered = int(current_export_month["records"]) / READINGS_PER_DAY

        return {
            "date": last_day.isoformat(),
            "import_kwh": round(float(imp_day["kwh"]), 3),
            "import_vt_kwh": round(float(imp_day["vt_kwh"]), 3),
            "import_nt_kwh": round(float(imp_day["nt_kwh"]), 3),
            "export_kwh": round(float(exp_day["kwh"]), 3),
            "export_vt_kwh": round(float(exp_day["vt_kwh"]), 3),
            "export_nt_kwh": round(float(exp_day["nt_kwh"]), 3),
            "net_kwh": round(float(imp_day["kwh"]) - float(exp_day["kwh"]), 3),
            "import_month_kwh": import_month_kwh,
            "import_month_vt_kwh": current_import_month["vt_kwh"],
            "import_month_nt_kwh": current_import_month["nt_kwh"],
            "export_month_kwh": export_month_kwh,
            "export_month_vt_kwh": current_export_month["vt_kwh"],
            "export_month_nt_kwh": current_export_month["nt_kwh"],
            "net_month_kwh": round(import_month_kwh - export_month_kwh, 3),
            "import_monthly_average": round(import_month_kwh / import_days_covered, 2)
            if import_days_covered
            else 0,
            "export_monthly_average": round(export_month_kwh / export_days_covered, 2)
            if export_days_covered
            else 0,
            "current_month_days_with_data": completed_current_days_count,
            "import_month_days_covered": round(import_days_covered, 3),
            "export_month_days_covered": round(export_days_covered, 3),
            "import_records": imp_day["records"],
            "export_records": exp_day["records"],
            "import_nonzero_records": imp_day["nonzero_records"],
            "export_nonzero_records": exp_day["nonzero_records"],
            "import_month_records": current_import_month["records"],
            "export_month_records": current_export_month["records"],
            "import_month_nonzero_records": current_import_month["nonzero_records"],
            "export_month_nonzero_records": current_export_month["nonzero_records"],
            "previous_month_period": period_key(previous_month_date),
            "previous_import_month_kwh": previous_import_month_kwh,
            "previous_import_month_vt_kwh": previous_import_month["vt_kwh"],
            "previous_import_month_nt_kwh": previous_import_month["nt_kwh"],
            "previous_export_month_kwh": previous_export_month_kwh,
            "previous_export_month_vt_kwh": previous_export_month["vt_kwh"],
            "previous_export_month_nt_kwh": previous_export_month["nt_kwh"],
            "previous_net_month_kwh": round(
                previous_import_month_kwh - previous_export_month_kwh, 3
            ),
            "previous_import_month_records": previous_import_month["records"],
            "previous_export_month_records": previous_export_month["records"],
            "complete_day": complete_day,
            "data_quality": "complete" if complete_day else "partial",
            "last_update": now.isoformat(timespec="seconds"),
        }


@dataclass
class HepAccountClient:
    """Client for the HEPI customer portal (mojracun.hep.hr/hepi)."""

    session: aiohttp.ClientSession
    username: str
    password: str
    omm: str | None = None

    async def login(self) -> tuple[str, int]:
        data = await _request_json(
            self.session,
            "POST",
            f"{ACCOUNT_BASE_URL}/korisnik/prijava",
            json={"username": self.username, "password": self.password},
        )
        if not isinstance(data, dict):
            raise HepDataError("Unexpected HEP account login response")
        if data.get("Status") != 1:
            # Never put the response into the message: it may hold account
            # details, and the message can end up in the log.
            raise HepLoginRejectedError(
                f"HEP account login failed (status {data.get('Status')!r})"
            )
        try:
            return data["Token"], int(data["Id"])
        except (KeyError, TypeError, ValueError) as err:
            raise HepDataError("Unexpected HEP account login response") from err

    async def get_balance(self, token: str, customer_id: int) -> dict[str, Any]:
        data = await _request_json(
            self.session,
            "GET",
            f"{ACCOUNT_BASE_URL}/promet/{customer_id}",
            headers={"Authorization": f"Bearer {token}"},
            params={"time": "0"},
        )
        if not isinstance(data, dict):
            raise HepDataError("Unexpected HEP account response")
        return data

    async def _get(self, token: str, path: str) -> Any:
        return await _request_json(
            self.session,
            "GET",
            f"{ACCOUNT_BASE_URL}/{path}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            params={"time": "0"},
        )

    @staticmethod
    def select_kupac(
        kupci: Any, omm: str | None, customer_id: int | None
    ) -> dict[str, Any] | None:
        """Pick this entry's customer from ``api/kupci``.

        The portal answers an object keyed by ``KupacId``. The customer is
        chosen by metering point (``Omm``), else by the login's customer ID,
        else the only one.
        """
        if isinstance(kupci, dict):
            rows = [row for row in kupci.values() if isinstance(row, dict)]
        elif isinstance(kupci, list):
            rows = [row for row in kupci if isinstance(row, dict)]
        else:
            return None
        if omm:
            for row in rows:
                if str(row.get("Omm") or "") == str(omm):
                    return row
        if customer_id is not None:
            for row in rows:
                if str(row.get("KupacId") or "") == str(customer_id):
                    return row
        return rows[0] if len(rows) == 1 else None

    @staticmethod
    def parse_potrosnja(data: dict[str, Any]) -> dict[str, Any]:
        """Turn ``api/potrosnja/{KupacId}`` into billed and register kWh.

        - ``Potrosnja``: billed kWh per month (``DatumOd`` is its first day)
          after self-supply netting: ``Tarifa1`` VT, ``Tarifa2`` NT,
          ``Tarifa3`` JT (single tariff).
        - ``Ocitanja``: import register readings (cumulative kWh). A month's
          import is the reading on its last day minus the one on its first
          day (10/2026: 13142 - 12832 = 310 kWh VT). Readings are dated with
          local midnight; readings within a month are ignored.
        """

        def _kwh(row: dict[str, Any]) -> dict[str, float]:
            return {
                "vt": float(row.get("Tarifa1") or 0),
                "nt": float(row.get("Tarifa2") or 0),
                "jt": float(row.get("Tarifa3") or 0),
            }

        billed: dict[str, dict[str, float]] = {}
        for row in data.get("Potrosnja") or []:
            start = datetime.fromisoformat(str(row["DatumOd"])).date()
            billed[period_key(start)] = _kwh(row)

        readings: dict[date, dict[str, float]] = {}
        for row in data.get("Ocitanja") or []:
            readings[datetime.fromisoformat(str(row["Datum"])).date()] = _kwh(row)

        register: dict[str, dict[str, float]] = {}
        for day, start in readings.items():
            if day.day != 1:
                continue
            next_month = add_months(day, 1)
            end = readings.get(next_month - timedelta(days=1)) or readings.get(next_month)
            if end is None:
                continue
            register[period_key(day)] = {
                part: round(end[part] - start[part], 3) for part in ("vt", "nt", "jt")
            }

        return {"account_billed_kwh": billed, "account_register_import_kwh": register}

    async def fetch_consumption(self, token: str, customer_id: int) -> dict[str, Any]:
        """Tariff model, billed kWh and register readings (once a day is enough).

        Only the tariff model and kWh are kept from the customer data; its
        name, address, OIB and e-mail are not.
        """
        kupac = self.select_kupac(
            await self._get(token, "kupci"), self.omm, customer_id
        )
        if kupac is None:
            raise HepDataError("HEPI customer for this metering point not found")
        result: dict[str, Any] = {
            "account_tariff_model": kupac.get("TarifniModel"),
            "account_tariff_count": kupac.get("BrojTarifa"),
        }
        data = await self._get(token, f"potrosnja/{int(kupac['KupacId'])}")
        if not isinstance(data, dict):
            raise HepDataError("Unexpected HEPI potrosnja response")
        result.update(self.parse_potrosnja(data))
        return result

    @staticmethod
    def parse_balance(total: dict[str, Any]) -> float:
        """Return the balance, positive for a prepayment, negative for debt.

        ``Labela`` ("Preplata" / "Dug") and ``DugPreplata`` (1 for a
        prepayment) say which it is, so the sign does not depend on whether
        ``Iznos`` is sent signed or as an absolute amount (as HEP Elektra
        does).
        """
        # Strict: a balance HEPI sends in an unexpected form must fail the
        # account update, not read as 0.
        amount = float(total.get("Iznos", 0))
        label = str(total.get("Labela") or "").lower()
        if "preplat" in label or total.get("DugPreplata") == 1:
            return abs(amount)
        if "dug" in label:
            return -abs(amount)
        return amount

    @staticmethod
    def parse_promet(data: dict[str, Any]) -> dict[str, Any]:
        """Turn a HEPI promet response into the integration's account data.

        - A bill row (``Racuni``) is dated with the first day of the billed
          period: the 10/2026 bill has ``Datum`` 2026-10-01 and is due on
          25.11.2026.
        - A bill row without ``Opis`` is the bill; "Višak proizvedene
          energije" is the surplus credit, with a negative ``Iznos``.
        - The latest bill, surplus and payment are taken by date, not by
          their place in the list.
        """
        total = data.get("Total") or {}
        bills = data.get("Racuni") or []
        payments = data.get("Uplate") or []

        def _latest(rows: list[dict[str, Any]]) -> dict[str, Any]:
            return max(rows, key=lambda row: str(row.get("Datum") or ""), default={})

        bill_periods = [
            period
            for period in (
                parse_period_from_datetime(item.get("Datum")) for item in bills
            )
            if period is not None
        ]

        last_bill = _latest(
            [x for x in bills if not x.get("Opis") and _amount(x.get("Iznos")) > 0]
        )
        surpluses = [x for x in bills if x.get("Opis") == "Višak proizvedene energije"]
        last_surplus = _latest(surpluses)
        # The surplus credit per billed period, dated like the bills; rows
        # of one period (a correction) are added up. A billed period
        # without a row had no surplus credit.
        surplus_by_period: dict[str, float] = {}
        for row in surpluses:
            period = parse_period_from_datetime(row.get("Datum"))
            if period is not None:
                surplus_by_period[period] = round(
                    surplus_by_period.get(period, 0.0) + _amount(row.get("Iznos")), 2
                )
        last_payment = _latest(payments)
        balance = HepAccountClient.parse_balance(total)

        return {
            "balance": round(balance, 2),
            "label": total.get("Labela"),
            "is_credit": balance > 0,
            "currency": total.get("Valuta", "€"),
            "account_last_billed_period": max(bill_periods) if bill_periods else None,
            "last_bill_amount": round(_amount(last_bill.get("Iznos")), 2),
            "last_bill_date": last_bill.get("Datum"),
            "last_bill_due": last_bill.get("Dospijeva"),
            "last_bill_status": last_bill.get("StatusText"),
            "last_surplus_amount": round(_amount(last_surplus.get("Iznos")), 2),
            "last_surplus_date": last_surplus.get("Datum"),
            "last_surplus_period": parse_period_from_datetime(last_surplus.get("Datum")),
            "account_surplus_by_period": surplus_by_period,
            "last_payment_amount": round(_amount(last_payment.get("Iznos")), 2),
            "last_payment_date": last_payment.get("Datum"),
        }

    async def fetch(
        self, now: datetime | None = None, *, with_consumption: bool = False
    ) -> dict[str, Any]:
        """Balance and bills; with ``with_consumption`` also the kWh data.

        The kWh data is optional: when it cannot be read, the balance and
        bills are still returned, without it.
        """
        token, customer_id = await self.login()
        data = await self.get_balance(token, customer_id)
        result = self.parse_promet(data)
        result.update(
            {
                "customer_id": (data.get("Total") or {}).get("KupacId", customer_id),
                "account_provider": "hepi",
                "account_last_update": _now_or(now).isoformat(timespec="seconds"),
            }
        )
        if with_consumption:
            try:
                result.update(await self.fetch_consumption(token, customer_id))
            except HepRateLimitedError:
                raise
            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                HepDataError,
                KeyError,
                TypeError,
                ValueError,
            ) as err:
                _LOGGER.warning(
                    "Could not read HEPI consumption data; balance and bills "
                    "are updated: %s",
                    type(err).__name__,
                )
        return result


def _amount(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


@dataclass
class HepElektraAccountClient:
    """Client for the HEP Elektra customer portal (mojracun.hep.hr/elektra).

    The portal keeps the login in a cookie, so the session must have its own
    cookie jar (see ``session.create_isolated_session``).
    """

    session: aiohttp.ClientSession
    username: str
    password: str
    omm: str | None = None
    base_url: str = ELEKTRA_BASE_URL

    async def login(self) -> dict[str, Any]:
        data = await _request_json(
            self.session,
            "POST",
            f"{self.base_url}/korisnik/prijava",
            json={"username": self.username, "password": self.password, "token": ""},
        )
        if not isinstance(data, dict):
            raise HepDataError("Unexpected HEP Elektra login response")
        if not data.get("kupci"):
            # A rejected login answers without customers.
            raise HepLoginRejectedError("HEP Elektra login returned no customers")
        return data

    async def get_promet(self, kupac_id: int) -> dict[str, Any]:
        data = await _request_json(
            self.session, "GET", f"{self.base_url}/promet/{kupac_id}"
        )
        if not isinstance(data, dict):
            raise HepDataError("Unexpected HEP Elektra promet response")
        return data

    @staticmethod
    def parse_potrosnja(rows: Any) -> dict[str, Any]:
        """Turn ``potrosnja/{kupacId}`` into monthly import and export kWh.

        Each row is one billing period ("01.10.2026 - 31.10.2026") with the
        import (``tarifa1`` VT, ``tarifa2`` NT, ``tarifa3`` JT) and export
        (``proizv1`` VT, ``proizv2`` NT) of the meter, in whole kWh. A
        period that is not a whole month (a meter change) is left out.
        """
        if not isinstance(rows, list):
            raise HepDataError("Unexpected HEP Elektra potrosnja response")

        def _date(text: str) -> date:
            return datetime.strptime(text.strip(), "%d.%m.%Y").date()

        imports: dict[str, dict[str, float]] = {}
        exports: dict[str, dict[str, float]] = {}
        for row in rows:
            start_text, end_text = str(row["razdoblje"]).split("-", 1)
            start, end = _date(start_text), _date(end_text)
            if start.day != 1 or end != add_months(start, 1) - timedelta(days=1):
                continue
            period = period_key(start)
            imports[period] = {
                "vt": float(row.get("tarifa1") or 0),
                "nt": float(row.get("tarifa2") or 0),
                "jt": float(row.get("tarifa3") or 0),
            }
            exports[period] = {
                "vt": float(row.get("proizv1") or 0),
                "nt": float(row.get("proizv2") or 0),
                "jt": 0.0,
            }
        return {
            "account_register_import_kwh": imports,
            "account_register_export_kwh": exports,
        }

    async def get_cjenik(self) -> dict[str, Any]:
        data = await _request_json(
            self.session, "GET", f"{self.base_url}/obracun/cjenik"
        )
        if not isinstance(data, dict):
            raise HepDataError("Unexpected HEP Elektra cjenik response")
        return data

    @staticmethod
    def select_kupac(kupci: list[dict[str, Any]], omm: str | None) -> dict[str, Any]:
        """Pick the customer for this OMM, else the main one, else the first."""
        if omm:
            for kupac in kupci:
                if any(str(value) == str(omm) for value in kupac.values()):
                    return kupac
        if len(kupci) == 1:
            return kupci[0]
        return next((k for k in kupci if k.get("master") == "Y"), kupci[0])

    @staticmethod
    def parse_promet(data: dict[str, Any]) -> dict[str, Any]:
        """Turn an Elektra promet response into the integration's account data.

        - ``saldo.iznos`` is an absolute amount; its ``opis`` says whether it
          is a prepayment ("Preplata ...") or a debt ("Dug ...").
        - Each bill row ("Račun") holds one net amount in ``duguje``: positive
          when the bill is payable, negative when the surplus credit is larger.
        - A bill row is dated with its due date, which falls in the month
          after the billed period (the 10/2026 bill is due 21.11.2026).
        """
        saldo = data.get("saldo") or {}
        saldo_amount = _amount(saldo.get("iznos"))
        saldo_label = str(saldo.get("opis") or "").lower()
        if "preplat" in saldo_label:
            balance = abs(saldo_amount)
        elif "dug" in saldo_label:
            balance = -abs(saldo_amount)
        else:
            # Portal header: "SALDO ... (DUG +, PREPLATA -)".
            balance = -saldo_amount

        rows = sorted(
            data.get("promet") or [],
            key=lambda row: str(row.get("datum") or ""),
            reverse=True,
        )

        def _opis(row: dict[str, Any]) -> str:
            return str(row.get("opis") or "").lower()

        bills = [r for r in rows if r.get("racun")]
        surpluses = [
            r
            for r in rows
            if not r.get("racun")
            and _amount(r.get("potrazuje")) > 0
            and ("višak" in _opis(r) or "visak" in _opis(r))
        ]
        payments = [
            r
            for r in rows
            if not r.get("racun")
            and _amount(r.get("potrazuje")) > 0
            and r not in surpluses
        ]

        def _billed_period(row: dict[str, Any]) -> str | None:
            due_period = parse_period_from_datetime(row.get("datum"))
            if due_period is None:
                return None
            year, month = (int(part) for part in due_period.split("-"))
            return period_key(add_months(date(year, month, 1), -1))

        bill_periods = [p for p in (_billed_period(r) for r in bills) if p]
        last_bill = bills[0] if bills else {}
        last_surplus = surpluses[0] if surpluses else {}
        last_payment = payments[0] if payments else {}

        return {
            "balance": round(balance, 2),
            "label": saldo.get("opis"),
            "is_credit": balance > 0,
            "currency": "€",
            "account_bill_is_net": True,
            "account_last_billed_period": max(bill_periods) if bill_periods else None,
            "last_bill_amount": round(_amount(last_bill.get("duguje")), 2),
            "last_bill_period": _billed_period(last_bill) if last_bill else None,
            "last_bill_date": last_bill.get("datum"),
            "last_bill_due": last_bill.get("dospijeva") or last_bill.get("datum"),
            "last_bill_status": last_bill.get("statusText"),
            "last_surplus_amount": round(_amount(last_surplus.get("potrazuje")), 2),
            "last_surplus_date": last_surplus.get("datum"),
            "last_payment_amount": round(_amount(last_payment.get("potrazuje")), 2),
            "last_payment_date": last_payment.get("datum"),
            # Kept to verify the bill/payment detection against the portal.
            "account_recent_transactions": [
                {
                    "datum": r.get("datum"),
                    "opis": r.get("opis"),
                    "duguje": r.get("duguje"),
                    "potrazuje": r.get("potrazuje"),
                    "racun": bool(r.get("racun")),
                    "status": r.get("statusText"),
                }
                for r in rows[:8]
            ],
        }

    async def fetch(
        self, now: datetime | None = None, *, with_consumption: bool = False
    ) -> dict[str, Any]:
        """Balance and bills; with ``with_consumption`` also the monthly kWh.

        The kWh data is optional: when it cannot be read, the balance and
        bills are still returned, without it.
        """
        korisnik = await self.login()
        kupac = self.select_kupac(korisnik["kupci"], self.omm)
        kupac_id = int(kupac["kupacId"])
        data = self.parse_promet(await self.get_promet(kupac_id))
        data.update(
            {
                "account_provider": "elektra",
                "customer_id": kupac_id,
                "account_tariff_model": kupac.get("tarifniModel"),
                "account_supply_address": kupac.get("pogAdresa"),
                "account_last_update": _now_or(now).isoformat(timespec="seconds"),
            }
        )
        if with_consumption:
            try:
                data.update(
                    self.parse_potrosnja(
                        await _request_json(
                            self.session, "GET", f"{self.base_url}/potrosnja/{kupac_id}"
                        )
                    )
                )
            except HepRateLimitedError:
                raise
            except (
                aiohttp.ClientError,
                asyncio.TimeoutError,
                HepDataError,
                KeyError,
                TypeError,
                ValueError,
            ) as err:
                _LOGGER.warning(
                    "Could not read HEP Elektra consumption data; balance and "
                    "bills are updated: %s",
                    type(err).__name__,
                )
        return data
