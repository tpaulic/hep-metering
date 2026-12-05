"""HEPI consumption data: tariff model, billed kWh and meter register readings."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.hep_metering import coordinator as coordinator_module
from custom_components.hep_metering.api import HepAccountClient, HepRateLimitedError
from custom_components.hep_metering.calculations import compare_with_hep_kwh
from custom_components.hep_metering.tariffs import hepi_tariff

FIXTURES = Path(__file__).parent / "fixtures"
POTROSNJA = json.loads((FIXTURES / "hepi_potrosnja_2026_12.json").read_text())
KUPCI = json.loads((FIXTURES / "hepi_kupci.json").read_text())


def _kupci(**changes) -> dict:
    row = {**KUPCI["XXX"], "KupacId": "4242", "Omm": "0123456789", **changes}
    return {row["KupacId"]: row}


def test_billed_kwh_per_month() -> None:
    billed = HepAccountClient.parse_potrosnja(POTROSNJA)["account_billed_kwh"]

    assert len(billed) == 11
    # The 10/2026 HEPI bill: VT import fully netted by surplus.
    assert billed["2026-10"] == {"vt": 0.0, "nt": 336.0, "jt": 0.0}
    assert billed["2026-01"] == {"vt": 851.0, "nt": 727.0, "jt": 0.0}


def test_register_import_per_month() -> None:
    register = HepAccountClient.parse_potrosnja(POTROSNJA)["account_register_import_kwh"]

    # Reading on the last day minus the reading on the first day.
    assert register["2026-10"] == {"vt": 310.0, "nt": 336.0, "jt": 0.0}
    assert register["2026-11"] == {"vt": 540.0, "nt": 458.0, "jt": 0.0}
    # Readings within January (11., 12., 28., 29.) do not split the month.
    assert register["2026-01"] == {"vt": 925.0, "nt": 726.0, "jt": 0.0}
    assert register["2025-12"] == {"vt": 816.0, "nt": 671.0, "jt": 0.0}
    assert len(register) == 12


def test_customer_is_chosen_by_metering_point() -> None:
    other = {**KUPCI["XXX"], "KupacId": "1", "Omm": "999", "TarifniModel": "hepi plavi"}
    mine = {**KUPCI["XXX"], "KupacId": "2", "Omm": "0123456789"}
    kupci = {"1": other, "2": mine}

    assert HepAccountClient.select_kupac(kupci, "0123456789", 1) is mine
    assert HepAccountClient.select_kupac(kupci, None, 1) is other
    assert HepAccountClient.select_kupac(kupci, None, None) is None
    assert HepAccountClient.select_kupac({"2": mine}, None, None) is mine
    assert HepAccountClient.select_kupac("unexpected", "0123456789", 1) is None


def _fake_portal(monkeypatch, *, potrosnja=POTROSNJA, kupci=None) -> list[str]:
    calls: list[str] = []

    async def _fake_request(session, method, url, **kwargs):
        path = url.split("/hepi/api/", 1)[1]
        calls.append(path)
        if path == "korisnik/prijava":
            return {"Status": 1, "Token": "t", "Id": 4242}
        if path.startswith("promet/"):
            return {"Total": {"Iznos": 561.24, "Labela": "Preplata", "DugPreplata": 1}}
        if path == "kupci":
            return kupci if kupci is not None else _kupci()
        if path.startswith("potrosnja/"):
            if isinstance(potrosnja, BaseException):
                raise potrosnja
            return potrosnja
        raise AssertionError(path)

    monkeypatch.setattr("custom_components.hep_metering.api._request_json", _fake_request)
    return calls


async def test_fetch_with_consumption(monkeypatch) -> None:
    calls = _fake_portal(monkeypatch, kupci=_kupci(TarifniModel="hepi plavi", BrojTarifa=1))
    client = HepAccountClient(AsyncMock(), "user", "secret", "0123456789")

    result = await client.fetch(with_consumption=True)

    assert calls == ["korisnik/prijava", "promet/4242", "kupci", "potrosnja/4242"]
    assert result["balance"] == 561.24
    assert result["account_tariff_model"] == "hepi plavi"
    assert result["account_tariff_count"] == 1
    assert result["account_billed_kwh"]["2026-10"]["nt"] == 336.0
    # Customer details other than the tariff model are not kept.
    flat = json.dumps(result)
    assert "Oib" not in flat and "Adresa" not in flat and "Mail" not in flat


async def test_fetch_without_consumption_makes_no_extra_requests(monkeypatch) -> None:
    calls = _fake_portal(monkeypatch)
    await HepAccountClient(AsyncMock(), "user", "secret", "0123456789").fetch()
    assert calls == ["korisnik/prijava", "promet/4242"]


@pytest.mark.parametrize(
    "failure",
    [aiohttp.ClientConnectionError(), ["not", "a", "dict"], ValueError("not JSON")],
)
async def test_consumption_failure_keeps_balance_and_bills(monkeypatch, failure) -> None:
    _fake_portal(monkeypatch, potrosnja=failure)
    result = await HepAccountClient(AsyncMock(), "u", "p", "0123456789").fetch(
        with_consumption=True
    )
    assert result["balance"] == 561.24
    assert "account_billed_kwh" not in result


async def test_consumption_rate_limit_is_not_swallowed(monkeypatch) -> None:
    _fake_portal(monkeypatch, potrosnja=HepRateLimitedError(429, 60))
    with pytest.raises(HepRateLimitedError):
        await HepAccountClient(AsyncMock(), "u", "p", "0123456789").fetch(
            with_consumption=True
        )


def _history(**months) -> dict:
    return {
        period: {
            "import_vt_kwh": imp_vt,
            "import_nt_kwh": imp_nt,
            "export_vt_kwh": exp_vt,
            "export_nt_kwh": exp_nt,
            "records": 2880,
        }
        for period, (imp_vt, imp_nt, exp_vt, exp_nt) in months.items()
    }


def test_kwh_check_against_register_and_bill() -> None:
    data = HepAccountClient.parse_potrosnja(POTROSNJA)
    history = _history(
        **{
            # 10/2026 bill: export VT 609 kWh, NT 0.
            "2026-10": (310.2, 335.8, 609.0, 0.0),
            # November as 1.5.1 computed it.
            "2026-11": (538.191, 460.471, 148.911, 0.0),
        }
    )

    check = compare_with_hep_kwh(data, history, hepi_tariff("hepi bijeli"))

    assert check["register"]["period"] == "2026-11"
    assert check["register"]["import"]["diff_vt"] == pytest.approx(-1.809)
    assert check["register"]["import"]["diff_nt"] == pytest.approx(2.471)
    assert check["billed"]["period"] == "2026-10"
    assert check["billed"]["estimated_vt"] == 0.0
    assert check["billed"]["diff_nt"] == pytest.approx(-0.2)
    assert check["status"] == "difference"

    history["2026-11"]["import_vt_kwh"] = 539.6
    history["2026-11"]["import_nt_kwh"] = 458.4
    assert compare_with_hep_kwh(data, history, hepi_tariff("hepi bijeli"))["status"] == "match"


def test_kwh_check_single_tariff_compares_totals() -> None:
    data = {
        "account_register_import_kwh": {"2026-10": {"vt": 0.0, "nt": 0.0, "jt": 646.0}},
        "account_billed_kwh": {},
    }
    history = _history(**{"2026-10": (310.0, 336.0, 0.0, 0.0)})

    check = compare_with_hep_kwh(data, history, hepi_tariff("hepi plavi"))

    assert check["register"] == {
        "period": "2026-10",
        "import": {"hep_total": 646.0, "estimated_total": 646.0, "diff_total": 0.0},
    }
    assert check["status"] == "match"


def test_no_kwh_check_without_hep_data_or_history() -> None:
    assert compare_with_hep_kwh({}, {}) is None
    data = HepAccountClient.parse_potrosnja(POTROSNJA)
    assert compare_with_hep_kwh(data, {}) is None


async def test_consumption_is_fetched_once_a_day(monkeypatch) -> None:
    from types import SimpleNamespace

    from custom_components.hep_metering.const import (
        CONF_ACCOUNT_PASSWORD,
        CONF_ACCOUNT_USERNAME,
        CONF_OMM,
    )

    coordinator = coordinator_module.HepDataCoordinator.__new__(
        coordinator_module.HepDataCoordinator
    )
    coordinator.entry_data = {
        CONF_ACCOUNT_USERNAME: "u",
        CONF_ACCOUNT_PASSWORD: "p",
        CONF_OMM: "0123456789",
    }
    coordinator.websession = None
    coordinator._last_account = {}
    coordinator._account_last_success = None
    coordinator._account_login_rejected_at = None
    coordinator._account_consumption = {}
    coordinator._account_consumption_date = None
    coordinator.entry = SimpleNamespace()

    flags: list[bool] = []

    class _Client:
        def __init__(self, session, username, password, omm=None) -> None:
            assert omm == "0123456789"

        async def fetch(self, now=None, *, with_consumption=False):
            flags.append(with_consumption)
            result = {"balance": 1.0, "account_provider": "hepi"}
            if with_consumption:
                result["account_tariff_model"] = "hepi bijeli"
                result["account_billed_kwh"] = {"2026-10": {"vt": 0.0, "nt": 336.0, "jt": 0.0}}
            return result

    monkeypatch.setattr(coordinator_module, "HepAccountClient", _Client)

    first = await coordinator._async_fetch_account()
    second = await coordinator._async_fetch_account()

    assert flags == [True, False]
    assert first["account_billed_kwh"] == second["account_billed_kwh"]
    assert second["account_tariff_model"] == "hepi bijeli"
