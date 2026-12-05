from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal


@dataclass(frozen=True, kw_only=True)
class HepTariff:
    """HEP tariff and network price model.

    Values are EUR/kWh unless marked as monthly fee.
    """

    key: str
    name: str
    valid_from: date
    valid_to: date | None = None

    # Energy supply prices
    import_vt: float
    import_nt: float

    # Surplus energy credit prices
    export_vt: float
    export_nt: float

    # Network charges
    distribution_vt: float
    distribution_nt: float
    transmission_vt: float
    transmission_nt: float
    metering_monthly_fee: float

    # Other supply charges
    renewable_fee: float
    solidarity_fee: float
    solidarity_discount_enabled: bool
    supply_monthly_fee: float

    # Tax
    vat_rate: float

    # How import and export are netted within a month:
    # "per_tariff" nets VT against VT and NT against NT (HEPI two-tariff),
    # "total" nets the whole month (single-tariff models such as Plavi).
    net_metering: Literal["per_tariff", "total"] = "per_tariff"

    # HEP Elektra bills surplus energy in whole kWh.
    round_surplus_kwh: bool = False

    # Where the prices come from and the date they were taken, so every
    # estimate can be traced back to a price list or a bill.
    source: str = ""
    prices_as_of: date | None = None


# Surplus energy of a self-supply household (kupac korisnik postrojenja za
# samoopskrbu) under Art. 51(7) of the Renewable Energy Act (NN 138/21,
# 83/23): after netting import against export per tariff, the remaining
# surplus is bought at 80 % of the energy price of the same tariff. Both HEPI
# and HEP Elektra apply it, e.g. HEPI Bijeli VT 0.097189 -> 0.077751 EUR/kWh
# on the 06/2026 HEPI bill. Households that applied after 2025 fall under
# NN 78/25 (no netting, a different price formula), which is not modelled.
SURPLUS_PRICE_FACTOR = 0.8

# Regulated network charges are set by HERA and published by HEP ODS (as an
# image and a PDF only). They are the same for every supplier; the HEP
# Elektra price list carries the same values in machine-readable form.
HEP_ODS_TARIFFS_URL = "https://www.hep.hr/ods/kupci/kucanstvo/tarifne-stavke-cijene/160"

# Public HEPI price list page; it links the current price list as CSV.
HEPI_CJENIK_PAGE_URL = "https://hepi.hep.hr/sto-je-hepi/hepi-cjenik-74/74"

# Date of the built-in copy of the HEPI price list below.
HEPI_CJENIK_FALLBACK_DATE = date(2026, 12, 3)

# Fallback copy of the HEPI household price list (energy and monthly supply
# fee, EUR without PDV), used when the live CSV cannot be fetched.
HEPI_CJENIK_FALLBACK: dict[str, Any] = {
    "opskrba": 0.982,
    "plavi": {"jt": 0.091324},
    "bijeli": {"vt": 0.097189, "nt": 0.047688},
}

# HEPI does not publish these on its price list; they are taken from the
# 06/2026 HEPI bill. The solidarity fee is charged and given back as a
# discount of the same amount.
HEPI_SOLIDARITY_FEE = 0.003982


# Public HEP Elektra price list; read without a login.
ELEKTRA_CJENIK_URL = "https://mojracun.hep.hr/elektra/v1/api/obracun/cjenik"

# Date of the built-in copy of the Elektra price list below.
ELEKTRA_CJENIK_FALLBACK_DATE = date(2026, 11, 30)

# HEP Elektra buys surplus energy at 80 % of its energy price, e.g. Plavi
# 0.091324 EUR/kWh -> 0.073059 EUR/kWh on the 10/2026 Elektra bill.
ELEKTRA_SURPLUS_PRICE_FACTOR = SURPLUS_PRICE_FACTOR

# Fallback copy of the public HEP Elektra price list (cjenik), used when the
# live price list cannot be fetched. Values are EUR/kWh or EUR/month. The
# network parts (prijenos, distribucija, mjernaUsluga) match the HEP ODS
# tariffs in force from 1 January 2026 (HERA, NN 150/2025).
ELEKTRA_CJENIK_FALLBACK: dict[str, Any] = {
    "oie": 0.013239,
    "pdv": 0.13,
    "opskrba": 0.982,
    "plavi": {
        "proizvodnja": {"vt": 0.091324, "nt": 0},
        "prijenos": {"vt": 0.014716, "nt": 0},
        "distribucija": {"vt": 0.037608, "nt": 0},
        "mjernaUsluga": 1.983,
    },
    "bijeli": {
        "proizvodnja": {"vt": 0.097189, "nt": 0.047688},
        "prijenos": {"vt": 0.021256, "nt": 0.008175},
        "distribucija": {"vt": 0.044446, "nt": 0.020514},
        "mjernaUsluga": 1.983,
    },
    "crveni": {
        "proizvodnja": {"vt": 0.097189, "nt": 0.047688},
        "prijenos": {"vt": 0.008175, "nt": 0.003269},
        "distribucija": {"vt": 0.029061, "nt": 0.013676},
        "mjernaUsluga": 7.06,
    },
}


def elektra_tariff_key(tarifni_model: str | None) -> str:
    """Map an Elektra tariff model name (e.g. "Kućanstvo Plavi") to a key."""
    name = (tarifni_model or "").lower()
    if "crveni" in name:
        return "crveni"
    if "bijeli" in name:
        return "bijeli"
    return "plavi"


def elektra_tariff(
    tarifni_model: str | None,
    cjenik: dict[str, Any] | None = None,
    fetched_on: date | None = None,
) -> HepTariff:
    """Build a HEP Elektra tariff from its public price list.

    ``cjenik`` is the live price list fetched on ``fetched_on``; without it
    the built-in copy is used. The red (crveni) model's power charge is not
    modelled.
    """
    if cjenik:
        source = f"HEP Elektra public price list ({ELEKTRA_CJENIK_URL})"
        prices_as_of = fetched_on
    else:
        cjenik = ELEKTRA_CJENIK_FALLBACK
        source = (
            "Built-in copy of the HEP Elektra public price list "
            f"({ELEKTRA_CJENIK_URL})"
        )
        prices_as_of = ELEKTRA_CJENIK_FALLBACK_DATE
    key = elektra_tariff_key(tarifni_model)
    prices = cjenik[key]
    single_rate = key == "plavi"

    def _rate(section: str, part: str) -> float:
        vt = float(prices[section]["vt"])
        nt = float(prices[section].get("nt") or 0)
        if part == "nt" and single_rate:
            return vt
        return nt if part == "nt" else vt

    energy_vt = _rate("proizvodnja", "vt")
    energy_nt = _rate("proizvodnja", "nt")

    return HepTariff(
        key=f"elektra_{key}",
        name=f"HEP Elektra {key.capitalize()}",
        valid_from=date(2026, 1, 1),
        import_vt=energy_vt,
        import_nt=energy_nt,
        export_vt=round(energy_vt * ELEKTRA_SURPLUS_PRICE_FACTOR, 6),
        export_nt=round(energy_nt * ELEKTRA_SURPLUS_PRICE_FACTOR, 6),
        distribution_vt=_rate("distribucija", "vt"),
        distribution_nt=_rate("distribucija", "nt"),
        transmission_vt=_rate("prijenos", "vt"),
        transmission_nt=_rate("prijenos", "nt"),
        metering_monthly_fee=float(prices["mjernaUsluga"]),
        renewable_fee=float(cjenik["oie"]),
        solidarity_fee=0.0,
        solidarity_discount_enabled=False,
        supply_monthly_fee=float(cjenik["opskrba"]),
        vat_rate=float(cjenik["pdv"]),
        net_metering="total" if single_rate else "per_tariff",
        round_surplus_kwh=True,
        source=source,
        prices_as_of=prices_as_of,
    )


def _price(value: Any) -> float | None:
    text = str(value).strip().replace(",", ".")
    if not text or text == "-":
        return None
    return float(text)


def parse_hepi_cjenik_csv(text: str) -> dict[str, Any]:
    """Parse the HEPI household price list CSV (``;``-separated).

    Rows look like ``HEPI BIJELI dvotarifni;Cijene bez PDV-a;-;0,097189;
    0,047688;0,982;0,982``: model, price basis, JT, VT, NT, monthly supply
    fee. Only prices without PDV are used. Raises ValueError when the layout
    or a price is not what is expected, so a changed file is never misread.
    """
    prices: dict[str, Any] = {}
    fees: list[float] = []
    model: str | None = None

    for line in text.splitlines():
        cells = [cell.strip() for cell in line.split(";")]
        if len(cells) < 6:
            continue
        label = cells[0].lower()
        if label:
            model = (
                "plavi" if "plavi" in label else "bijeli" if "bijeli" in label else None
            )
        if model is None or "bez pdv" not in cells[1].lower():
            continue
        jt, vt, nt, fee = (_price(cell) for cell in cells[2:6])
        if model == "plavi":
            prices["plavi"] = {"jt": jt}
        else:
            prices["bijeli"] = {"vt": vt, "nt": nt}
        if fee is not None:
            fees.append(fee)

    values = [
        prices.get("plavi", {}).get("jt"),
        prices.get("bijeli", {}).get("vt"),
        prices.get("bijeli", {}).get("nt"),
    ]
    if any(value is None or not 0 < value < 1 for value in values):
        raise ValueError("Unexpected HEPI price list: energy prices")
    if not fees or any(fee != fees[0] or not 0 < fee < 20 for fee in fees):
        raise ValueError("Unexpected HEPI price list: monthly supply fee")
    prices["opskrba"] = fees[0]
    return prices


def hepi_tariff(
    tarifni_model: str | None = None,
    hepi_cjenik: dict[str, Any] | None = None,
    hepi_fetched_on: date | None = None,
    network_cjenik: dict[str, Any] | None = None,
) -> HepTariff:
    """Build a HEPI tariff.

    Energy and supply fee come from the HEPI price list (``hepi_cjenik``,
    fetched on ``hepi_fetched_on``), network charges, OIE and PDV from the
    HEP Elektra price list (``network_cjenik``), which carries the regulated
    HEP ODS values. Built-in copies are used for whichever is missing.
    ``tarifni_model`` is HEPI's ``TarifniModel`` ("hepi bijeli", "hepi plavi");
    Bijeli is used when it is not known.
    """
    if hepi_cjenik:
        energy_source = f"HEPI price list ({HEPI_CJENIK_PAGE_URL})"
        prices_as_of = hepi_fetched_on
    else:
        hepi_cjenik = HEPI_CJENIK_FALLBACK
        energy_source = f"Built-in copy of the HEPI price list ({HEPI_CJENIK_PAGE_URL})"
        prices_as_of = HEPI_CJENIK_FALLBACK_DATE
    network = network_cjenik or ELEKTRA_CJENIK_FALLBACK

    key = "plavi" if "plavi" in (tarifni_model or "").lower() else "bijeli"
    single_rate = key == "plavi"
    if single_rate:
        energy_vt = energy_nt = float(hepi_cjenik["plavi"]["jt"])
    else:
        energy_vt = float(hepi_cjenik["bijeli"]["vt"])
        energy_nt = float(hepi_cjenik["bijeli"]["nt"])

    grid = network[key]

    def _grid(section: str, part: str) -> float:
        vt = float(grid[section]["vt"])
        nt = float(grid[section].get("nt") or 0)
        if part == "nt" and single_rate:
            return vt
        return nt if part == "nt" else vt

    return HepTariff(
        key=f"hepi_{key}",
        name=f"HEPI {key.capitalize()}",
        valid_from=date(2026, 1, 1),
        import_vt=energy_vt,
        import_nt=energy_nt,
        export_vt=round(energy_vt * SURPLUS_PRICE_FACTOR, 6),
        export_nt=round(energy_nt * SURPLUS_PRICE_FACTOR, 6),
        distribution_vt=_grid("distribucija", "vt"),
        distribution_nt=_grid("distribucija", "nt"),
        transmission_vt=_grid("prijenos", "vt"),
        transmission_nt=_grid("prijenos", "nt"),
        metering_monthly_fee=float(grid["mjernaUsluga"]),
        renewable_fee=float(network["oie"]),
        solidarity_fee=HEPI_SOLIDARITY_FEE,
        solidarity_discount_enabled=True,
        supply_monthly_fee=float(hepi_cjenik["opskrba"]),
        vat_rate=float(network["pdv"]),
        net_metering="total" if single_rate else "per_tariff",
        source=(
            f"{energy_source}; network charges: HEP ODS ({HEP_ODS_TARIFFS_URL})"
        ),
        prices_as_of=prices_as_of,
    )


DEFAULT_TARIFF = hepi_tariff()
