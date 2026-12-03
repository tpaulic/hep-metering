"""HEPI tariff: live price list, regulated network charges, 80 % surplus."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from custom_components.hep_metering import coordinator as coordinator_module
from custom_components.hep_metering.api import HepiPriceListClient
from custom_components.hep_metering.calculations import calculate_month_result
from custom_components.hep_metering.coordinator import HepDataCoordinator
from custom_components.hep_metering.tariffs import (
    DEFAULT_TARIFF,
    ELEKTRA_CJENIK_FALLBACK,
    HEPI_CJENIK_FALLBACK,
    hepi_tariff,
    parse_hepi_cjenik_csv,
)

# The HEPI price list CSV as published on 2026-12-03 (Windows-1250, CRLF).
HEPI_CSV = (
    "Kategorija potrošnje, tarifni modeli i obračunski elementi;;Cijena električne "
    "energije po kWh;;;Mjesečna opskrbna naknada;Bazna cijena mjesečne ospkrbne "
    "naknade na dan 10.09.2026.\r\n"
    ";;JT;VT;NT;;\r\n"
    ";;EUR;EUR;EUR;EUR;EUR\r\n"
    "HEPI PLAVI jednotarifni;Cijene bez PDV-a;0,091324;-;-;0,982;0,982\r\n"
    ";Cijene s PDV-om;0,103196;-;-;1,11;1,11\r\n"
    "HEPI BIJELI dvotarifni;Cijene bez PDV-a;-;0,097189;0,047688;0,982;0,982\r\n"
    ";Cijene s PDV-om ;-;0,109824;0,053887;1,11;1,11\r\n"
).encode("cp1250")


def test_parse_hepi_price_list_csv() -> None:
    prices = parse_hepi_cjenik_csv(HEPI_CSV.decode("cp1250"))
    assert prices == HEPI_CJENIK_FALLBACK


@pytest.mark.parametrize(
    "broken",
    [
        "",
        # Prices with PDV only.
        "HEPI BIJELI dvotarifni;Cijene s PDV-om;-;0,109824;0,053887;1,11;1,11",
        # A missing NT price.
        HEPI_CSV.decode("cp1250").replace("0,097189;0,047688", "0,097189;-"),
        # Prices in cents instead of euros.
        HEPI_CSV.decode("cp1250").replace("0,097189", "9,7189"),
        # Fees that disagree.
        HEPI_CSV.decode("cp1250").replace("0,047688;0,982", "0,047688;1,5"),
    ],
)
def test_unexpected_price_list_is_rejected(broken: str) -> None:
    with pytest.raises(ValueError):
        parse_hepi_cjenik_csv(broken)


def test_csv_link_must_stay_on_the_hepi_host() -> None:
    client = HepiPriceListClient(None)
    page = (
        '<a href="https://evil.example/x.csv">x</a>'
        '<a href="/UserDocsImages/Dokumenti 2026/Cjenik_CSV.csv?vel=448">CSV</a>'
    )
    assert client.csv_url(page) == (
        "https://hepi.hep.hr/UserDocsImages/Dokumenti 2026/Cjenik_CSV.csv?vel=448"
    )
    with pytest.raises(ValueError):
        client.csv_url('<a href="https://evil.example/x.csv">x</a>')


async def test_client_fetches_the_linked_csv(monkeypatch) -> None:
    requested: list[str] = []

    async def fake_request(session, url):
        requested.append(url)
        if url.endswith("/74"):
            return b'<a href="http://hepi.hep.hr/Docs/Cjenik_CSV.csv?vel=1">CSV</a>'
        return HEPI_CSV

    monkeypatch.setattr("custom_components.hep_metering.api._request_bytes", fake_request)
    prices = await HepiPriceListClient(None).fetch()

    assert prices == HEPI_CJENIK_FALLBACK
    assert requested[1] == "https://hepi.hep.hr/Docs/Cjenik_CSV.csv?vel=1"


def test_hepi_bijeli_prices() -> None:
    tariff = hepi_tariff()

    assert tariff.import_vt == 0.097189
    assert tariff.import_nt == 0.047688
    # Surplus after per-tariff netting: 80 % of the energy price
    # (Art. 51(7), NN 138/21, 83/23). 0.8 x 0.097189 is the 0.077751 on the
    # 06/2026 HEPI bill.
    assert tariff.export_vt == 0.077751
    assert tariff.export_nt == 0.03815
    assert tariff.net_metering == "per_tariff"
    # Regulated HEP ODS network charges from 1 January 2026.
    assert tariff.distribution_vt == 0.044446
    assert tariff.distribution_nt == 0.020514
    assert tariff.transmission_vt == 0.021256
    assert tariff.transmission_nt == 0.008175
    assert tariff.metering_monthly_fee == 1.983
    assert tariff.renewable_fee == 0.013239
    assert tariff.supply_monthly_fee == 0.982
    assert tariff.solidarity_discount_enabled
    assert tariff == DEFAULT_TARIFF


def test_hepi_plavi_is_single_rate() -> None:
    tariff = hepi_tariff("HEPI Plavi")
    assert tariff.import_vt == tariff.import_nt == 0.091324
    assert tariff.distribution_vt == tariff.distribution_nt == 0.037608
    assert tariff.net_metering == "total"


def test_live_price_lists_are_used() -> None:
    hepi = {"opskrba": 1.0, "plavi": {"jt": 0.1}, "bijeli": {"vt": 0.12, "nt": 0.06}}
    network = {**ELEKTRA_CJENIK_FALLBACK, "oie": 0.02}
    tariff = hepi_tariff(None, hepi, date(2027, 1, 2), network)

    assert tariff.import_vt == 0.12
    assert tariff.export_vt == 0.096
    assert tariff.supply_monthly_fee == 1.0
    assert tariff.renewable_fee == 0.02
    assert tariff.source.startswith("HEPI price list")
    assert tariff.prices_as_of == date(2027, 1, 2)


def test_billed_vt_import_uses_the_vt_energy_price() -> None:
    result = calculate_month_result(
        import_vt_kwh=100, import_nt_kwh=0, export_vt_kwh=0, export_nt_kwh=0
    )
    assert result["supply_energy_cost"] == pytest.approx(9.72, abs=0.005)


def _coordinator() -> HepDataCoordinator:
    coordinator = HepDataCoordinator.__new__(HepDataCoordinator)
    coordinator.websession = None
    coordinator._price_lists = {}
    return coordinator


def _patch_price_lists(monkeypatch, hepi, network) -> list[str]:
    calls: list[str] = []

    class _Elektra:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def get_cjenik(self):
            calls.append("elektra")
            if isinstance(network, BaseException):
                raise network
            return network

    class _Hepi:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def fetch(self):
            calls.append("hepi")
            if isinstance(hepi, BaseException):
                raise hepi
            return hepi

    monkeypatch.setattr(coordinator_module, "HepElektraAccountClient", _Elektra)
    monkeypatch.setattr(coordinator_module, "HepiPriceListClient", _Hepi)
    return calls


async def test_hepi_entry_uses_both_price_lists_once_a_day(monkeypatch) -> None:
    hepi = {"opskrba": 1.0, "plavi": {"jt": 0.1}, "bijeli": {"vt": 0.12, "nt": 0.06}}
    calls = _patch_price_lists(monkeypatch, hepi, ELEKTRA_CJENIK_FALLBACK)
    coordinator = _coordinator()

    tariff = await coordinator._async_tariff({"account_provider": "hepi"})
    assert tariff.key == "hepi_bijeli"
    assert tariff.import_vt == 0.12

    await coordinator._async_tariff({"account_provider": "hepi"})
    assert calls == ["elektra", "hepi"]


async def test_failed_price_list_falls_back_to_built_in(monkeypatch, caplog) -> None:
    _patch_price_lists(monkeypatch, ValueError("bad CSV"), TimeoutError())
    coordinator = _coordinator()

    tariff = await coordinator._async_tariff({})

    assert tariff == DEFAULT_TARIFF
    assert "HEPI price list" in caplog.text


async def test_elektra_entry_does_not_fetch_the_hepi_price_list(monkeypatch) -> None:
    calls = _patch_price_lists(monkeypatch, {}, ELEKTRA_CJENIK_FALLBACK)
    tariff = await _coordinator()._async_tariff(
        {"account_provider": "elektra", "account_tariff_model": "Kućanstvo Plavi"}
    )
    assert tariff.key == "elektra_plavi"
    assert calls == ["elektra"]


def test_model_matches_the_hepi_bill_2026_10() -> None:
    """The 10/2026 HEPI bill: VT netted to a 299 kWh surplus, NT billed.

    The bill shows "viša tarifa po 0,077751 EUR/kWh" on the netted VT line:
    with a surplus that is the buyback price, 0.8 x 0.097189, and the 299 kWh
    were bought for 23.25 EUR.
    """
    fixture = json.loads(
        (Path(__file__).parent / "fixtures" / "hepi_bill_2026_10.json").read_text(
            encoding="utf-8"
        )
    )
    result = calculate_month_result(**fixture["input"], tariff=hepi_tariff())

    for key, expected in fixture["actual_hep_bill"].items():
        assert result[key] == pytest.approx(expected, abs=0.005), key
