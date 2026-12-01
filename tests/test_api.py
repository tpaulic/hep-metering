from __future__ import annotations

from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.hep_metering.api import (
    HepMeteringClient,
    is_trusted_metering_url,
    metering_api_version,
    normalize_api_base_url,
)
from custom_components.hep_metering.config_flow import HepMeteringOptionsFlow
from custom_components.hep_metering.const import (
    DEFAULT_METERING_API_VERSION,
    METERING_API_URLS,
    METERING_BASE_URL,
)


def test_default_metering_api_is_v1_1() -> None:
    assert DEFAULT_METERING_API_VERSION == "v1.1"
    assert METERING_BASE_URL.endswith("/v1.1/api")


def test_metering_api_candidates_are_ordered() -> None:
    assert tuple(metering_api_version(url) for url in METERING_API_URLS) == (
        "v1.2",
        "v1.1",
        "v1",
    )


def test_normalize_custom_api_url() -> None:
    assert normalize_api_base_url(" https://example.test/v2/api/ ") == (
        "https://example.test/v2/api"
    )


def test_options_flow_can_be_created() -> None:
    assert isinstance(HepMeteringOptionsFlow(), HepMeteringOptionsFlow)


@pytest.mark.asyncio
async def test_detect_base_url_falls_back_after_method_not_allowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def login(client: HepMeteringClient) -> list[dict]:
        if client.base_url.endswith("/v1.2/api"):
            request_info = AsyncMock()
            request_info.real_url = f"{client.base_url}/user/login"
            raise aiohttp.ClientResponseError(
                request_info=request_info,
                history=(),
                status=405,
                message="Method Not Allowed",
            )
        return []

    monkeypatch.setattr(HepMeteringClient, "login", login)

    url, version = await HepMeteringClient.detect_base_url(
        AsyncMock(),
        "user",
        "password",
    )

    assert url.endswith("/v1.1/api")
    assert version == "v1.1"


async def test_fetch_monthly_totals_sums_import_and_export_per_month() -> None:
    from datetime import date

    client = HepMeteringClient(AsyncMock(), "user", "pass", "123")
    client.login = AsyncMock(return_value=[])

    def _rows(month: date, value: str) -> list[dict[str, str]]:
        # 12:00 is VT and 23:00 is NT in both summer and winter time.
        return [
            {"Datum": f"{month:%Y-%m}-05T12:00:00", "Value": value, "Status": "0"},
            {"Datum": f"{month:%Y-%m}-05T23:00:00", "Value": value, "Status": "0"},
            {"Datum": f"{month:%Y-%m}-06T12:00:00", "Value": "99", "Status": "1"},
        ]

    async def _get_month_data(
        direction: str, month: date, **_: object
    ) -> list[dict[str, str]]:
        return _rows(month, "4" if direction == "P" else "8")

    client.get_month_data = _get_month_data

    result = await client.fetch_monthly_totals([date(2025, 12, 1), date(2026, 1, 1)])

    assert set(result) == {"2025-12", "2026-01"}
    assert result["2025-12"] == {
        "import_vt_kwh": 1.0,
        "import_nt_kwh": 1.0,
        "export_vt_kwh": 2.0,
        "export_nt_kwh": 2.0,
        "records": 2,
    }
    client.login.assert_awaited_once()


async def test_fetch_monthly_totals_treats_http_400_as_empty_month() -> None:
    from datetime import date

    client = HepMeteringClient(AsyncMock(), "user", "pass", "123")
    client.login = AsyncMock(return_value=[])

    def _error(status: int) -> aiohttp.ClientResponseError:
        return aiohttp.ClientResponseError(
            request_info=AsyncMock(), history=(), status=status
        )

    async def _get_month_data(direction: str, month: date, **_: object) -> list:
        if month.month == 7:
            raise _error(400)  # "Mjerno mjesto ne sadrži podatke za datum"
        if month.month == 8:
            raise _error(503)
        return []

    client.get_month_data = _get_month_data

    result = await client.fetch_monthly_totals(
        [date(2026, 7, 1), date(2026, 8, 1), date(2026, 9, 1)]
    )

    # 400: no data for that month, cached as empty. 503: left out for a retry.
    assert result["2026-07"]["records"] == 0
    assert "2026-08" not in result
    assert result["2026-09"]["records"] == 0


@pytest.mark.parametrize(
    ("url", "trusted"),
    [
        ("https://mjerenje.hep.hr/mjerenja/v1.2/api", True),
        (" https://mjerenje.hep.hr/mjerenja/v2/api/ ", True),
        ("https://mjerenje.hep.hr:443/mjerenja/v1.1/api", True),
        ("http://mjerenje.hep.hr/mjerenja/v1.1/api", False),
        ("https://mjerenje.hep.hr.example.com/mjerenja/v1.1/api", False),
        ("https://example.com/mjerenja/v1.1/api", False),
        ("https://user:pass@mjerenje.hep.hr/mjerenja/v1.1/api", False),
        ("https://mjerenje.hep.hr:8443/mjerenja/v1.1/api", False),
        ("https://mjerenje.hep.hr:notaport/api", False),
        ("", False),
    ],
)
def test_only_official_metering_urls_are_trusted(url: str, trusted: bool) -> None:
    assert is_trusted_metering_url(url) is trusted
    for default in METERING_API_URLS:
        assert is_trusted_metering_url(default)
