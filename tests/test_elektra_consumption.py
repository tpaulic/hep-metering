"""HEP Elektra monthly import and export kWh (potrosnja/{kupacId})."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.hep_metering.api import HepDataError, HepElektraAccountClient
from custom_components.hep_metering.calculations import compare_with_hep_kwh
from custom_components.hep_metering.tariffs import elektra_tariff

ROWS = json.loads(
    (Path(__file__).parent / "fixtures" / "elektra_potrosnja_2026_12.json").read_text()
)["rows"]


def test_monthly_import_and_export_per_tariff() -> None:
    data = HepElektraAccountClient.parse_potrosnja(ROWS)
    imports = data["account_register_import_kwh"]
    exports = data["account_register_export_kwh"]

    assert imports["2026-11"] == {"vt": 240.0, "nt": 128.0, "jt": 0.0}
    assert exports["2026-11"] == {"vt": 91.0, "nt": 0.0, "jt": 0.0}
    assert exports["2026-06"] == {"vt": 857.0, "nt": 9.0, "jt": 0.0}
    # 03.04.2024 - 30.04.2024 (meter change) is not a whole month.
    assert "2024-04" not in imports
    assert len(imports) == len(exports) == 31


def test_unexpected_potrosnja_is_a_data_error() -> None:
    with pytest.raises(HepDataError):
        HepElektraAccountClient.parse_potrosnja({"not": "a list"})


def _fake_portal(monkeypatch, potrosnja=ROWS) -> list[str]:
    calls: list[str] = []

    async def _fake_request(session, method, url, **kwargs):
        path = url.split("/elektra/v1/api/", 1)[1]
        calls.append(path)
        if path == "korisnik/prijava":
            return {"kupci": [{"kupacId": 77, "tarifniModel": "Kućanstvo Plavi"}]}
        if path == "promet/77":
            return {"saldo": {"iznos": 290.84, "opis": "Preplata"}, "promet": []}
        if path == "potrosnja/77":
            if isinstance(potrosnja, BaseException):
                raise potrosnja
            return potrosnja
        raise AssertionError(path)

    monkeypatch.setattr("custom_components.hep_metering.api._request_json", _fake_request)
    return calls


async def test_fetch_with_consumption(monkeypatch) -> None:
    calls = _fake_portal(monkeypatch)
    client = HepElektraAccountClient(AsyncMock(), "u", "p", "0123456789")

    result = await client.fetch(with_consumption=True)

    assert calls == ["korisnik/prijava", "promet/77", "potrosnja/77"]
    assert result["balance"] == 290.84
    assert result["account_register_export_kwh"]["2026-10"]["vt"] == 374.0


async def test_fetch_without_consumption_makes_no_extra_request(monkeypatch) -> None:
    calls = _fake_portal(monkeypatch)
    await HepElektraAccountClient(AsyncMock(), "u", "p").fetch()
    assert calls == ["korisnik/prijava", "promet/77"]


@pytest.mark.parametrize("failure", [aiohttp.ClientConnectionError(), {"x": 1}])
async def test_consumption_failure_keeps_balance(monkeypatch, failure) -> None:
    _fake_portal(monkeypatch, potrosnja=failure)
    result = await HepElektraAccountClient(AsyncMock(), "u", "p").fetch(
        with_consumption=True
    )
    assert result["balance"] == 290.84
    assert "account_register_import_kwh" not in result


def test_kwh_check_covers_export() -> None:
    data = HepElektraAccountClient.parse_potrosnja(ROWS)
    history = {
        "2026-11": {
            "import_vt_kwh": 239.6,
            "import_nt_kwh": 128.3,
            "export_vt_kwh": 91.2,
            "export_nt_kwh": 0.0,
            "records": 2880,
        }
    }
    # Plavi bills a single tariff, but the meter still splits VT/NT.
    tariff = elektra_tariff("Kućanstvo Plavi")

    check = compare_with_hep_kwh(data, history, tariff)

    assert check["register"]["period"] == "2026-11"
    assert check["register"]["import"]["diff_vt"] == pytest.approx(-0.4)
    assert check["register"]["export"]["diff_vt"] == pytest.approx(0.2)
    assert check["billed"] is None
    assert check["status"] == "match"

    history["2026-11"]["export_vt_kwh"] = 88.0
    assert compare_with_hep_kwh(data, history, tariff)["status"] == "difference"
