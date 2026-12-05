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
        # Stamped with the interval end: 12:00 (11:45-12:00) is VT and
        # 23:00 (22:45-23:00) is NT in both summer and winter time.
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


def test_vt_nt_follows_summer_time_dates() -> None:
    from datetime import datetime

    from custom_components.hep_metering.api import is_high_tariff

    # Summer time in 2026: 29 March - 25 October.
    for day in ("2026-03-30", "2026-10-10", "2026-10-24", "2026-07-01"):
        assert not is_high_tariff(datetime.fromisoformat(f"{day}T07:30:00")), day
        assert is_high_tariff(datetime.fromisoformat(f"{day}T21:30:00")), day
    for day in ("2026-03-27", "2026-10-26", "2026-01-15"):
        assert is_high_tariff(datetime.fromisoformat(f"{day}T07:30:00")), day
        assert not is_high_tariff(datetime.fromisoformat(f"{day}T21:30:00")), day


async def test_fetch_uses_the_given_local_time(monkeypatch) -> None:
    from datetime import date, datetime, timedelta

    client = HepMeteringClient(AsyncMock(), "user", "pass", "123")
    client.login = AsyncMock(return_value=[])
    requested: list[date] = []

    def _day(day: str) -> list[dict[str, str]]:
        # HEP stamps readings with the interval end: 00:15 ... 24:00.
        start = datetime.fromisoformat(f"{day}T00:00:00")
        return [
            {
                "Datum": (start + timedelta(minutes=15 * q)).isoformat(),
                "Value": "1",
                "Status": "0",
            }
            for q in range(1, 97)
        ]

    async def _get_month_data(direction: str, month: date, **_: object):
        requested.append(month)
        return _day("2026-11-30") if month.month == 11 else _day("2026-12-01")

    client.get_month_data = _get_month_data

    # Shortly after midnight on 2 December local time (still 1 December in UTC).
    data = await client.fetch(datetime(2026, 12, 2, 0, 30))

    assert date(2026, 12, 1) in requested
    assert data["date"] == "2026-12-01"
    assert data["previous_month_period"] == "2026-11"
    assert data["last_update"] == "2026-12-02T00:30:00"


@pytest.mark.parametrize("response", [[], "<html>", None])
async def test_unexpected_hepi_login_response_is_a_data_error(
    monkeypatch, response
) -> None:
    from custom_components.hep_metering.api import HepAccountClient, HepDataError

    async def _fake_request(*args, **kwargs):
        return response

    monkeypatch.setattr("custom_components.hep_metering.api._request_json", _fake_request)
    with pytest.raises(HepDataError):
        await HepAccountClient(AsyncMock(), "user", "secret").login()


async def test_hepi_login_without_token_is_a_data_error(monkeypatch) -> None:
    from custom_components.hep_metering.api import HepAccountClient, HepDataError

    async def _fake_request(*args, **kwargs):
        return {"Status": 1}

    monkeypatch.setattr("custom_components.hep_metering.api._request_json", _fake_request)
    with pytest.raises(HepDataError):
        await HepAccountClient(AsyncMock(), "user", "secret").login()


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [{"Datum": "not a date", "Value": "1", "Status": "0"}],
        [{"Datum": "2026-12-01T10:00:00", "Status": "0"}],
        [{"Datum": "2026-12-01T10:00:00", "Value": "x", "Status": "0"}],
    ],
)
async def test_unreadable_metering_data_is_a_data_error(rows) -> None:
    from datetime import datetime

    from custom_components.hep_metering.api import HepDataError

    client = HepMeteringClient(AsyncMock(), "user", "pass", "123")
    client.login = AsyncMock(return_value=[])
    client.get_month_data = AsyncMock(return_value=rows)

    with pytest.raises(HepDataError) as err:
        await client.fetch(datetime(2026, 12, 2, 12, 0))
    assert "123" not in str(err.value)


async def test_partly_published_day_counts_as_part_of_a_day() -> None:
    from datetime import datetime, timedelta

    client = HepMeteringClient(AsyncMock(), "user", "pass", "123")
    client.login = AsyncMock(return_value=[])

    def _rows(day: str, quarters: int) -> list[dict[str, str]]:
        # Stamped with the interval end, as HEP does.
        start = datetime.fromisoformat(f"{day}T00:00:00")
        return [
            {
                "Datum": (start + timedelta(minutes=15 * q)).isoformat(),
                "Value": "4",
                "Status": "0",
            }
            for q in range(1, quarters + 1)
        ]

    async def _get_month_data(direction: str, month, **_: object):
        if month.month == 11:
            return _rows("2026-11-30", 96)
        # 1 December complete, 2 December only half published.
        return _rows("2026-12-01", 96) + _rows("2026-12-02", 48)

    client.get_month_data = _get_month_data
    data = await client.fetch(datetime(2026, 12, 3, 12, 0))

    assert data["current_month_days_with_data"] == 1
    assert data["import_month_days_covered"] == 1.5
    # 4 kW for 1.5 days is 144 kWh, 96 kWh a day.
    assert data["import_month_kwh"] == 144.0
    assert data["import_monthly_average"] == 96.0


def test_only_metering_portal_urls_are_used() -> None:
    from custom_components.hep_metering.api import configured_metering_api_url
    from custom_components.hep_metering.const import (
        CONF_CUSTOM_METERING_API_URL,
        CONF_METERING_API_URL,
        METERING_BASE_URL,
    )

    v12 = "https://mjerenje.hep.hr/mjerenja/v1.2/api"
    assert configured_metering_api_url({}) == METERING_BASE_URL
    assert configured_metering_api_url({CONF_METERING_API_URL: v12 + "/"}) == v12
    assert (
        configured_metering_api_url(
            {
                CONF_CUSTOM_METERING_API_URL: "https://evil.example/api",
                CONF_METERING_API_URL: v12,
            }
        )
        == v12
    )
    assert (
        configured_metering_api_url(
            {CONF_CUSTOM_METERING_API_URL: "http://mjerenje.hep.hr/mjerenja/v1/api"}
        )
        == METERING_BASE_URL
    )


# --- HEP stamps 15-minute readings with the end of the interval -------------


def _reading(stamp: str, kw: str = "4") -> dict[str, str]:
    return {"Datum": stamp, "Value": kw, "Status": "0"}


def test_reading_belongs_to_the_quarter_hour_before_its_stamp() -> None:
    from datetime import date

    rows = [
        # Winter time: VT 07:00-21:00.
        _reading("2026-11-10T07:00:00"),  # 06:45-07:00: NT
        _reading("2026-11-10T07:15:00"),  # 07:00-07:15: VT
        _reading("2026-11-10T21:00:00", "8"),  # 20:45-21:00: VT, 2 kWh
        _reading("2026-11-10T21:15:00"),  # 21:00-21:15: NT
        # 23:45-24:00 of 10 November.
        _reading("2026-11-11T00:00:00"),
    ]

    month = HepMeteringClient.sum_month(rows, date(2026, 12, 1))
    # Classified by the stamp itself (before 1.5.2) this was VT 2, NT 4.
    assert month["vt_kwh"] == 3.0
    assert month["nt_kwh"] == 3.0

    days = HepMeteringClient.group_by_day(rows)
    assert set(days) == {date(2026, 11, 10)}
    assert days[date(2026, 11, 10)]["records"] == 5


async def test_month_and_day_boundaries_follow_heps_interval_end_stamps() -> None:
    """A month's data runs from 00:15 on the 1st to 00:00 on the next 1st.

    With 1.5.1, 1-4 December had 383 readings instead of 384 on every
    metering point: the 00:00 reading of 1 December (23:45-24:00 of
    30 November) comes in November's data.
    """
    from datetime import date, datetime, timedelta

    def _month(first: str, last: str) -> list[dict[str, str]]:
        start = datetime.fromisoformat(f"{first}T00:00:00")
        end = datetime.fromisoformat(f"{last}T00:00:00")
        rows, stamp = [], start + timedelta(minutes=15)
        while stamp <= end:
            rows.append(_reading(stamp.isoformat(), "1"))
            stamp += timedelta(minutes=15)
        return rows

    november = _month("2026-11-01", "2026-12-01")
    # Published until 00:00 on 5 December.
    december = _month("2026-12-01", "2026-12-05")

    client = HepMeteringClient(AsyncMock(), "user", "pass", "123")
    client.login = AsyncMock(return_value=[])

    async def _get_month_data(direction: str, month: date, **_: object):
        return november if month.month == 11 else december

    client.get_month_data = _get_month_data
    data = await client.fetch(datetime(2026, 12, 5, 19, 0))

    assert data["previous_import_month_records"] == 2880
    assert data["import_month_records"] == 384
    assert data["current_month_days_with_data"] == 4
    assert data["date"] == "2026-12-04"
    assert data["import_records"] == 96
    assert data["complete_day"] is True


def test_hepi_bill_import_matches_the_register_readings() -> None:
    """The register readings are what HEP bills: October 2026 gives the
    VT/NT import of the 10/2026 HEPI bill fixture."""
    import json
    from pathlib import Path

    fixtures = Path(__file__).parent / "fixtures"
    readings = {
        r["date"]: r
        for r in json.loads((fixtures / "hepi_meter_readings_2026.json").read_text())[
            "readings"
        ]
    }
    bill = json.loads((fixtures / "hepi_bill_2026_10.json").read_text())

    start, end = readings["2026-10-01"], readings["2026-10-31"]
    assert end["vt"] - start["vt"] == bill["input"]["import_vt_kwh"]
    assert end["nt"] - start["nt"] == bill["input"]["import_nt_kwh"]
