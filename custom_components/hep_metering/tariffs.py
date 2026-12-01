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


HEPI_BIJELI_2026 = HepTariff(
    key="hepi_bijeli_2026",
    name="HEPI Bijeli 2026",
    valid_from=date(2026, 1, 1),

    import_vt=0.077751,
    import_nt=0.047688,

    export_vt=0.077751,
    export_nt=0.047688,

    distribution_vt=0.044446,
    distribution_nt=0.020514,
    transmission_vt=0.021256,
    transmission_nt=0.008175,
    metering_monthly_fee=1.983,

    renewable_fee=0.013239,
    solidarity_fee=0.003982,
    solidarity_discount_enabled=True,
    supply_monthly_fee=0.982,

    vat_rate=0.13,

    source=(
        "HEPI household bill, tariff model HEPI Bijeli (E-K-N-BIJ1), "
        "billing period 06/2026"
    ),
    prices_as_of=date(2026, 6, 30),
)


DEFAULT_TARIFF = HEPI_BIJELI_2026

# Public HEP Elektra price list; read without a login.
ELEKTRA_CJENIK_URL = "https://mojracun.hep.hr/elektra/v1/api/obracun/cjenik"

# Date of the built-in copy of the Elektra price list below.
ELEKTRA_CJENIK_FALLBACK_DATE = date(2026, 11, 30)

# HEP Elektra buys surplus energy at 80 % of its energy price, e.g. Plavi
# 0.091324 EUR/kWh -> 0.073059 EUR/kWh on the 10/2026 Elektra bill.
ELEKTRA_SURPLUS_PRICE_FACTOR = 0.8

# Fallback copy of the public HEP Elektra price list (cjenik), used when the
# live price list cannot be fetched. Values are EUR/kWh or EUR/month.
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
