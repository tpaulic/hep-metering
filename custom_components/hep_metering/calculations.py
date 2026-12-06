from __future__ import annotations

import calendar
import math
from datetime import date, timedelta
from typing import Any

from .api import add_months, period_key
from .tariffs import DEFAULT_TARIFF, HepTariff

FORECAST_HORIZON_MONTHS = 12


def calculate_month_result(
    import_vt_kwh: float,
    import_nt_kwh: float,
    export_vt_kwh: float,
    export_nt_kwh: float,
    tariff: HepTariff = DEFAULT_TARIFF,
) -> dict[str, float]:
    """Calculate an estimated HEP bill using self-supply tariff logic.

    HEPI (two-tariff) bills self-supply per tariff:
    - if export is higher than import in a tariff, the surplus is credited
    - if import is higher than export in a tariff, the difference is billed
    Single-tariff models (``net_metering == "total"``) net the whole month.
    """

    if tariff.net_metering == "total":
        # Single-tariff netting over the whole month; VT prices apply.
        net_kwh = (import_vt_kwh + import_nt_kwh) - (export_vt_kwh + export_nt_kwh)
        billed_import_vt_kwh = max(net_kwh, 0.0)
        billed_import_nt_kwh = 0.0
        surplus_export_vt_kwh = max(-net_kwh, 0.0)
        surplus_export_nt_kwh = 0.0
    else:
        billed_import_vt_kwh = max(import_vt_kwh - export_vt_kwh, 0.0)
        billed_import_nt_kwh = max(import_nt_kwh - export_nt_kwh, 0.0)
        surplus_export_vt_kwh = max(export_vt_kwh - import_vt_kwh, 0.0)
        surplus_export_nt_kwh = max(export_nt_kwh - import_nt_kwh, 0.0)

    if tariff.round_surplus_kwh:
        surplus_export_vt_kwh = float(round(surplus_export_vt_kwh))
        surplus_export_nt_kwh = float(round(surplus_export_nt_kwh))

    billed_import_total_kwh = billed_import_vt_kwh + billed_import_nt_kwh
    surplus_export_total_kwh = surplus_export_vt_kwh + surplus_export_nt_kwh

    supply_energy_cost = (
        billed_import_vt_kwh * tariff.import_vt
        + billed_import_nt_kwh * tariff.import_nt
    )

    renewable_fee = billed_import_total_kwh * tariff.renewable_fee
    solidarity_fee = billed_import_total_kwh * tariff.solidarity_fee
    solidarity_discount = solidarity_fee if tariff.solidarity_discount_enabled else 0.0

    supply_total = (
        supply_energy_cost
        + renewable_fee
        + solidarity_fee
        + tariff.supply_monthly_fee
        - solidarity_discount
    )

    distribution_cost = (
        billed_import_vt_kwh * tariff.distribution_vt
        + billed_import_nt_kwh * tariff.distribution_nt
    )
    transmission_cost = (
        billed_import_vt_kwh * tariff.transmission_vt
        + billed_import_nt_kwh * tariff.transmission_nt
    )

    network_total = distribution_cost + transmission_cost + tariff.metering_monthly_fee

    # HEP bills the supply and network totals in whole cents, takes VAT of
    # their sum and adds the three rounded amounts, e.g. 21.45 + 11.62 +
    # 4.30 = 37.37 on the 10/2026 HEPI bill.
    supply_total = round(supply_total, 2)
    network_total = round(network_total, 2)
    vat = round((supply_total + network_total) * tariff.vat_rate, 2)
    estimated_bill_total = supply_total + network_total + vat

    export_credit = (
        surplus_export_vt_kwh * tariff.export_vt
        + surplus_export_nt_kwh * tariff.export_nt
    )

    month_result = export_credit - estimated_bill_total
    fixed_fees = tariff.supply_monthly_fee + tariff.metering_monthly_fee

    return {
        "billed_import_vt_kwh": round(billed_import_vt_kwh, 3),
        "billed_import_nt_kwh": round(billed_import_nt_kwh, 3),
        "billed_import_total_kwh": round(billed_import_total_kwh, 3),
        "surplus_export_vt_kwh": round(surplus_export_vt_kwh, 3),
        "surplus_export_nt_kwh": round(surplus_export_nt_kwh, 3),
        "surplus_export_total_kwh": round(surplus_export_total_kwh, 3),
        "supply_energy_cost": round(supply_energy_cost, 2),
        "renewable_fee": round(renewable_fee, 2),
        "solidarity_fee": round(solidarity_fee, 2),
        "solidarity_discount": round(solidarity_discount, 2),
        "supply_monthly_fee": round(tariff.supply_monthly_fee, 2),
        "supply_total": round(supply_total, 2),
        "distribution_cost": round(distribution_cost, 2),
        "transmission_cost": round(transmission_cost, 2),
        "metering_fee": round(tariff.metering_monthly_fee, 2),
        "network_total": round(network_total, 2),
        "vat": round(vat, 2),
        "estimated_bill_total": round(estimated_bill_total, 2),
        "import_cost": round(estimated_bill_total, 2),
        "export_credit": round(export_credit, 2),
        "fixed_fees": round(fixed_fees, 2),
        "month_result": round(month_result, 2),
    }


def calculate_bill(
    import_vt_kwh: float,
    import_nt_kwh: float,
    export_vt_kwh: float,
    export_nt_kwh: float,
    tariff: HepTariff = DEFAULT_TARIFF,
    *,
    period: str | None = None,
    period_from: str | None = None,
    period_to: str | None = None,
    partial: bool = False,
) -> dict[str, Any]:
    """Lay out an estimated bill line by line, as HEP prints it.

    Each line has its price and amount; amounts are rounded to cents per
    line, the totals come from ``calculate_month_result``. On a netted
    tariff line HEP shows the import minus export, negative when there is a
    surplus, and then the surplus price instead of the energy price (e.g.
    "viša tarifa po 0,077751 EUR/kWh, -299, 0,00" on the 10/2026 HEPI bill).
    ``partial`` marks a month that is not over yet.
    """
    result = calculate_month_result(
        import_vt_kwh, import_nt_kwh, export_vt_kwh, export_nt_kwh, tariff
    )
    single_rate = tariff.net_metering == "total"
    if single_rate:
        net_vt = (import_vt_kwh + import_nt_kwh) - (export_vt_kwh + export_nt_kwh)
        net_nt = None
    else:
        net_vt = import_vt_kwh - export_vt_kwh
        net_nt = import_nt_kwh - export_nt_kwh

    billed_vt = result["billed_import_vt_kwh"]
    billed_nt = result["billed_import_nt_kwh"]
    billed_total = result["billed_import_total_kwh"]

    def _line(kwh: float, price: float) -> float:
        return round(kwh * price, 2)

    def _shown_price(net: float | None, energy: float, surplus: float) -> float:
        return surplus if net is not None and net < 0 else energy

    return {
        "period": period,
        "from": period_from,
        "to": period_to,
        "partial": partial,
        "tariff_name": tariff.name,
        "single_rate": single_rate,
        "consumption_vt_kwh": round(import_vt_kwh, 3),
        "consumption_nt_kwh": round(import_nt_kwh, 3),
        "production_vt_kwh": round(export_vt_kwh, 3),
        "production_nt_kwh": round(export_nt_kwh, 3),
        "net_vt_kwh": round(net_vt, 3),
        "net_nt_kwh": round(net_nt, 3) if net_nt is not None else None,
        "billed_kwh": billed_total,
        # Supply (obračun opskrbe)
        "energy_vt_price": _shown_price(net_vt, tariff.import_vt, tariff.export_vt),
        "energy_vt": _line(billed_vt, tariff.import_vt),
        "energy_nt_price": None if single_rate else _shown_price(
            net_nt, tariff.import_nt, tariff.export_nt
        ),
        "energy_nt": None if single_rate else _line(billed_nt, tariff.import_nt),
        "solidarity_price": tariff.solidarity_fee,
        "solidarity": result["solidarity_fee"],
        "renewable_price": tariff.renewable_fee,
        "renewable": result["renewable_fee"],
        "supply_fee_price": tariff.supply_monthly_fee,
        "supply_fee": result["supply_monthly_fee"],
        "solidarity_discount": result["solidarity_discount"],
        "supply_total": result["supply_total"],
        # Network (obračun mreže)
        "distribution_vt_price": tariff.distribution_vt,
        "distribution_vt": _line(billed_vt, tariff.distribution_vt),
        "distribution_nt_price": None if single_rate else tariff.distribution_nt,
        "distribution_nt": None if single_rate else _line(billed_nt, tariff.distribution_nt),
        "transmission_vt_price": tariff.transmission_vt,
        "transmission_vt": _line(billed_vt, tariff.transmission_vt),
        "transmission_nt_price": None if single_rate else tariff.transmission_nt,
        "transmission_nt": None if single_rate else _line(billed_nt, tariff.transmission_nt),
        "metering_fee_price": tariff.metering_monthly_fee,
        "metering_fee": result["metering_fee"],
        "network_total": result["network_total"],
        # Totals
        "vat_rate": tariff.vat_rate,
        "vat_base": round(result["supply_total"] + result["network_total"], 2),
        "vat": result["vat"],
        "bill_total": result["estimated_bill_total"],
        "surplus_kwh": result["surplus_export_total_kwh"],
        "surplus_credit": result["export_credit"],
        "month_result": result["month_result"],
    }


def calculate_bills(data: dict[str, Any], tariff: HepTariff = DEFAULT_TARIFF) -> dict[str, Any]:
    """Bill layouts for the previous month and the current month so far."""
    bills: dict[str, Any] = {}
    previous = data.get("previous_month_period")
    if previous:
        start = date.fromisoformat(f"{previous}-01")
        end = add_months(start, 1) - timedelta(days=1)
        bills["bill_previous"] = calculate_bill(
            float(data.get("previous_import_month_vt_kwh", 0) or 0),
            float(data.get("previous_import_month_nt_kwh", 0) or 0),
            float(data.get("previous_export_month_vt_kwh", 0) or 0),
            float(data.get("previous_export_month_nt_kwh", 0) or 0),
            tariff,
            period=previous,
            period_from=start.isoformat(),
            period_to=end.isoformat(),
        )
        current_start = add_months(start, 1)
        bills["bill_current"] = calculate_bill(
            float(data.get("import_month_vt_kwh", 0) or 0),
            float(data.get("import_month_nt_kwh", 0) or 0),
            float(data.get("export_month_vt_kwh", 0) or 0),
            float(data.get("export_month_nt_kwh", 0) or 0),
            tariff,
            period=period_key(current_start),
            period_from=current_start.isoformat(),
            period_to=data.get("date"),
            partial=True,
        )
        # The account balance after each bill: today's balance less the
        # previous month while HEP has not billed it, then less this month.
        balance = data.get("balance")
        previous_after = current_after = None
        if balance is not None:
            previous_after = float(balance)
            if not data.get("previous_month_is_billed"):
                previous_after += bills["bill_previous"]["month_result"]
            current_after = previous_after + bills["bill_current"]["month_result"]
        bills["bill_previous"]["balance_after"] = (
            round(previous_after, 2) if previous_after is not None else None
        )
        bills["bill_current"]["balance_after"] = (
            round(current_after, 2) if current_after is not None else None
        )
    return bills


def calculate_financial_projection(
    data: dict[str, Any],
    tariff: HepTariff = DEFAULT_TARIFF,
) -> dict[str, Any]:
    """Calculate current and previous month financial projection values."""

    current = calculate_month_result(
        import_vt_kwh=float(data.get("import_month_vt_kwh", 0)),
        import_nt_kwh=float(data.get("import_month_nt_kwh", 0)),
        export_vt_kwh=float(data.get("export_month_vt_kwh", 0)),
        export_nt_kwh=float(data.get("export_month_nt_kwh", 0)),
        tariff=tariff,
    )

    previous = calculate_month_result(
        import_vt_kwh=float(data.get("previous_import_month_vt_kwh", 0)),
        import_nt_kwh=float(data.get("previous_import_month_nt_kwh", 0)),
        export_vt_kwh=float(data.get("previous_export_month_vt_kwh", 0)),
        export_nt_kwh=float(data.get("previous_export_month_nt_kwh", 0)),
        tariff=tariff,
    )

    # Without the account balance (no portal login configured, or the portal
    # is down) there is nothing to project from: a projection from 0 would
    # look like a real balance.
    balance = data.get("balance")
    current_balance = float(balance) if balance is not None else None
    previous_month_period = data.get("previous_month_period")
    account_last_billed_period = data.get("account_last_billed_period")

    previous_month_is_billed = (
        bool(account_last_billed_period)
        and bool(previous_month_period)
        and str(account_last_billed_period) >= str(previous_month_period)
    )

    unbilled_previous_month_result = 0.0 if previous_month_is_billed else previous["month_result"]

    projected_account_balance = (
        current_balance + unbilled_previous_month_result + current["month_result"]
        if current_balance is not None
        else None
    )

    return {
        "tariff_key": tariff.key,
        "tariff_name": tariff.name,
        "tariff_valid_from": tariff.valid_from.isoformat(),
        "tariff_valid_to": tariff.valid_to.isoformat() if tariff.valid_to else None,
        "tariff_source": tariff.source,
        "tariff_prices_as_of": (
            tariff.prices_as_of.isoformat() if tariff.prices_as_of else None
        ),
        "estimated_import_cost_this_month": current["import_cost"],
        "estimated_export_credit_this_month": current["export_credit"],
        "estimated_fixed_fees_this_month": current["fixed_fees"],
        "estimated_month_result": current["month_result"],
        "estimated_bill_total_this_month": current["estimated_bill_total"],
        "estimated_supply_total_this_month": current["supply_total"],
        "estimated_network_total_this_month": current["network_total"],
        "estimated_vat_this_month": current["vat"],
        "estimated_supply_energy_cost_this_month": current["supply_energy_cost"],
        "estimated_distribution_cost_this_month": current["distribution_cost"],
        "estimated_transmission_cost_this_month": current["transmission_cost"],
        "estimated_metering_fee_this_month": current["metering_fee"],
        "estimated_renewable_fee_this_month": current["renewable_fee"],
        "estimated_solidarity_fee_this_month": current["solidarity_fee"],
        "estimated_solidarity_discount_this_month": current["solidarity_discount"],
        "estimated_supply_fee_this_month": current["supply_monthly_fee"],
        "billed_import_vt_kwh_this_month": current["billed_import_vt_kwh"],
        "billed_import_nt_kwh_this_month": current["billed_import_nt_kwh"],
        "billed_import_total_kwh_this_month": current["billed_import_total_kwh"],
        "surplus_export_vt_kwh_this_month": current["surplus_export_vt_kwh"],
        "surplus_export_nt_kwh_this_month": current["surplus_export_nt_kwh"],
        "surplus_export_total_kwh_this_month": current["surplus_export_total_kwh"],
        "estimated_previous_month_import_cost": previous["import_cost"],
        "estimated_previous_month_export_credit": previous["export_credit"],
        "estimated_previous_month_fixed_fees": previous["fixed_fees"],
        "estimated_previous_month_result": previous["month_result"],
        "estimated_previous_month_bill_total": previous["estimated_bill_total"],
        "estimated_previous_month_supply_total": previous["supply_total"],
        "estimated_previous_month_network_total": previous["network_total"],
        "estimated_previous_month_vat": previous["vat"],
        "previous_billed_import_vt_kwh": previous["billed_import_vt_kwh"],
        "previous_billed_import_nt_kwh": previous["billed_import_nt_kwh"],
        "previous_billed_import_total_kwh": previous["billed_import_total_kwh"],
        "previous_surplus_export_vt_kwh": previous["surplus_export_vt_kwh"],
        "previous_surplus_export_nt_kwh": previous["surplus_export_nt_kwh"],
        "previous_surplus_export_total_kwh": previous["surplus_export_total_kwh"],
        "unbilled_previous_month_result": round(unbilled_previous_month_result, 2),
        "previous_month_is_billed": previous_month_is_billed,
        "projection_base_balance": (
            round(current_balance, 2) if current_balance is not None else None
        ),
        "projected_account_balance": (
            round(projected_account_balance, 2)
            if projected_account_balance is not None
            else None
        ),
    }


def _month_kwh(source: dict[str, Any], scale: float = 1.0) -> dict[str, float]:
    return {
        key: float(source.get(key, 0) or 0) * scale
        for key in ("import_vt_kwh", "import_nt_kwh", "export_vt_kwh", "export_nt_kwh")
    }


def _has_history(entry: dict[str, Any] | None) -> bool:
    return bool(entry) and int(entry.get("records", 0) or 0) > 0


def calculate_prepayment_forecast(
    data: dict[str, Any],
    history: dict[str, dict[str, Any]],
    today: date,
    tariff: HepTariff = DEFAULT_TARIFF,
    horizon_months: int = FORECAST_HORIZON_MONTHS,
    planned_monthly_payment: float = 0.0,
) -> dict[str, Any]:
    """Forecast how the account balance develops over the coming months.

    The forecast starts from the current balance, adds the unbilled previous
    month and the current month extrapolated to a full month, and then walks
    forward month by month. Each future month uses the same month of the
    previous year from ``history`` (``YYYY-MM`` -> VT/NT import/export kWh).
    The forecast stops at the first month without history: extending the
    current (seasonal) rate over the year would be misleading.

    The "spring" month is the month after the lowest forecast balance, when
    the balance starts to grow again because production exceeds consumption.
    When the forecast is too short to find spring or a depletion, the
    sufficiency and runway are unknown (``None``).

    ``planned_monthly_payment`` is added to the balance in every month after
    the current one. Spring is found from the energy results alone, so a
    payment never moves it. The required monthly payment is the smallest
    payment from next month on that keeps the balance at or above zero until
    spring.
    """
    planned_monthly_payment = max(float(planned_monthly_payment or 0), 0.0)

    current_month = date(today.year, today.month, 1)
    days_in_current_month = calendar.monthrange(today.year, today.month)[1]
    days_with_data = int(data.get("current_month_days_with_data", 0) or 0)

    current_kwh = {
        "import_vt_kwh": float(data.get("import_month_vt_kwh", 0) or 0),
        "import_nt_kwh": float(data.get("import_month_nt_kwh", 0) or 0),
        "export_vt_kwh": float(data.get("export_month_vt_kwh", 0) or 0),
        "export_nt_kwh": float(data.get("export_month_nt_kwh", 0) or 0),
    }

    def _last_year(month: date) -> dict[str, float] | None:
        last_year = history.get(period_key(add_months(month, -12)))
        return _month_kwh(last_year) if _has_history(last_year) else None

    # Days the month-to-date totals cover. From the readings when known, so
    # a partly published day is not extrapolated as a full one; older data
    # only has the number of complete days.
    if "import_month_days_covered" in data or "export_month_days_covered" in data:
        import_days = float(data.get("import_month_days_covered", 0) or 0)
        export_days = float(data.get("export_month_days_covered", 0) or 0)
    else:
        import_days = export_days = float(days_with_data)

    def _scale(days: float) -> float:
        return days_in_current_month / days if days else 0.0

    # Current month: extrapolate month-to-date data to the whole month.
    if import_days or export_days:
        current_source = "current_extrapolated"
        import_scale, export_scale = _scale(import_days), _scale(export_days)
        current_month_kwh = {
            "import_vt_kwh": current_kwh["import_vt_kwh"] * import_scale,
            "import_nt_kwh": current_kwh["import_nt_kwh"] * import_scale,
            "export_vt_kwh": current_kwh["export_vt_kwh"] * export_scale,
            "export_nt_kwh": current_kwh["export_nt_kwh"] * export_scale,
        }
    elif (last_year_current := _last_year(current_month)) is not None:
        current_source, current_month_kwh = "last_year", last_year_current
    else:
        current_source, current_month_kwh = "none", _month_kwh({})

    current_result = calculate_month_result(**current_month_kwh, tariff=tariff)

    previous = calculate_month_result(
        import_vt_kwh=float(data.get("previous_import_month_vt_kwh", 0) or 0),
        import_nt_kwh=float(data.get("previous_import_month_nt_kwh", 0) or 0),
        export_vt_kwh=float(data.get("previous_export_month_vt_kwh", 0) or 0),
        export_nt_kwh=float(data.get("previous_export_month_nt_kwh", 0) or 0),
        tariff=tariff,
    )
    previous_month_is_billed = bool(data.get("previous_month_is_billed"))
    unbilled_previous = 0.0 if previous_month_is_billed else previous["month_result"]

    balance = float(data.get("balance", 0) or 0) + unbilled_previous
    balance += current_result["month_result"]

    months: list[dict[str, Any]] = [
        {
            "period": period_key(current_month),
            "source": current_source,
            "import_kwh": round(
                current_month_kwh["import_vt_kwh"] + current_month_kwh["import_nt_kwh"], 1
            ),
            "export_kwh": round(
                current_month_kwh["export_vt_kwh"] + current_month_kwh["export_nt_kwh"], 1
            ),
            "month_result": current_result["month_result"],
            "payment": 0.0,
            "balance": round(balance, 2),
        }
    ]
    # Balance without planned payments, used to find spring and the
    # required payment.
    energy_balances = [balance]

    for offset in range(1, horizon_months + 1):
        month = add_months(current_month, offset)
        if offset == 12 and current_source == "current_extrapolated":
            # Its "last year" is the running month, which is not complete yet.
            source_name, month_kwh = current_source, current_month_kwh
        elif (last_year_kwh := _last_year(month)) is not None:
            source_name, month_kwh = "last_year", last_year_kwh
        else:
            break
        result = calculate_month_result(**month_kwh, tariff=tariff)
        balance += result["month_result"] + planned_monthly_payment
        energy_balances.append(energy_balances[-1] + result["month_result"])
        months.append(
            {
                "period": period_key(month),
                "source": source_name,
                "import_kwh": round(
                    month_kwh["import_vt_kwh"] + month_kwh["import_nt_kwh"], 1
                ),
                "export_kwh": round(
                    month_kwh["export_vt_kwh"] + month_kwh["export_nt_kwh"], 1
                ),
                "month_result": result["month_result"],
                "payment": round(planned_monthly_payment, 2),
                "balance": round(balance, 2),
            }
        )

    lowest_index = min(range(len(months)), key=lambda i: months[i]["balance"])
    lowest = months[lowest_index]
    # Spring is the month after the lowest balance without payments: that month
    # never lowers it, so it is the first month of recovery. When the lowest
    # balance is the last forecast month (history ran out while it was still
    # falling), spring is unknown.
    energy_lowest_index = min(
        range(len(energy_balances)), key=lambda i: energy_balances[i]
    )
    spring_index = (
        energy_lowest_index + 1 if energy_lowest_index + 1 < len(months) else None
    )
    spring = months[spring_index] if spring_index is not None else None
    before_spring = months[spring_index - 1] if spring_index is not None else None

    # Smallest payment from next month on that keeps the balance >= 0 until
    # spring: energy_balance[k] + k * payment >= 0 for every month k before it.
    required_monthly_payment: float | None = None
    if spring_index is not None:
        needed = max(
            (-energy_balances[k] / k for k in range(1, spring_index)),
            default=0.0,
        )
        required_monthly_payment = math.ceil(max(needed, 0.0) * 100) / 100

    # Smallest single payment, on top of the planned monthly payments, that
    # keeps the balance >= 0 until spring when paid before it drops below zero.
    required_one_time_payment: float | None = None
    if spring_index is not None:
        lowest_before_spring = min(months[k]["balance"] for k in range(spring_index))
        required_one_time_payment = (
            math.ceil(max(-lowest_before_spring, 0.0) * 100) / 100
        )

    # Runway: months from the end of the current month until the balance
    # drops below zero, with linear interpolation inside the depleting month.
    runway_months: float | None = None
    depletion_date: date | None = None
    if months[0]["balance"] < 0:
        runway_months = 0.0
        before = months[0]["balance"] - months[0]["month_result"]
        if before <= 0:
            depletion_date = today
        else:
            fraction = before / -months[0]["month_result"]
            depletion_date = current_month + timedelta(
                days=int(fraction * days_in_current_month)
            )
    else:
        # months[0] is non-negative here, so every crossing below zero
        # happens inside a month with a negative result.
        for offset, entry in enumerate(months[1:], start=1):
            if entry["balance"] >= 0:
                continue
            before = months[offset - 1]["balance"]
            change = entry["balance"] - before
            fraction = before / -change if change < 0 else 0.0
            runway_months = round(offset - 1 + fraction, 1)
            month_start = add_months(current_month, offset)
            days = calendar.monthrange(month_start.year, month_start.month)[1]
            depletion_date = month_start + timedelta(days=int(fraction * days))
            break

    forecast_months = len(months) - 1
    full_horizon = forecast_months == horizon_months

    if lowest["balance"] < 0:
        sufficient: bool | None = False
    elif spring is not None or full_horizon:
        sufficient = True
    else:
        sufficient = None

    # No depletion within the forecast: the balance lasts at least as long as
    # the forecast reaches. Only shown when the forecast is long enough to be
    # meaningful (it reaches spring or the full horizon).
    if runway_months is None and sufficient is not None:
        runway_months = float(forecast_months)

    history_months_used = sum(1 for entry in months[1:] if entry["source"] == "last_year")
    if "balance" not in data:
        # No HEP Account data: the forecast starts from 0 € and is not shown.
        status = "no_account_data"
    elif sufficient is None:
        status = "insufficient_history"
    elif not full_horizon:
        status = "partial_history"
    else:
        status = "ok"

    return {
        "forecast_status": status,
        "forecast_balance_end_of_month": months[0]["balance"],
        "forecast_current_month_result": current_result["month_result"],
        "forecast_lowest_balance": lowest["balance"],
        "forecast_lowest_balance_period": lowest["period"],
        "forecast_spring_period": spring["period"] if spring else None,
        "forecast_balance_at_spring": before_spring["balance"] if before_spring else None,
        "forecast_prepayment_sufficient": sufficient,
        "forecast_shortfall": (
            round(max(-lowest["balance"], 0.0), 2) if sufficient is not None else None
        ),
        "forecast_runway_months": runway_months,
        "forecast_planned_monthly_payment": round(planned_monthly_payment, 2),
        "forecast_required_monthly_payment": required_monthly_payment,
        "forecast_required_one_time_payment": required_one_time_payment,
        "forecast_depletes_within_horizon": depletion_date is not None,
        "forecast_depletion_date": depletion_date.isoformat() if depletion_date else None,
        "forecast_horizon_months": forecast_months,
        "forecast_history_months_used": history_months_used,
        "forecast_months": months,
    }


# Meter register readings are whole kWh, so a month's register import can
# be up to 1 kWh off; billed kWh net two such registers per tariff.
REGISTER_TOLERANCE_KWH = 1.0
BILLED_TOLERANCE_KWH = 2.0


def _latest_common(hep: dict[str, Any], history: dict[str, dict[str, Any]]) -> str | None:
    periods = [p for p in hep if _has_history(history.get(p))]
    return max(periods) if periods else None


def _kwh_diff(
    hep: dict[str, float], estimated_vt: float, estimated_nt: float, per_tariff: bool
) -> dict[str, Any]:
    """Compare HEP's kWh with the integration's, per tariff when both split."""
    hep_total = hep.get("vt", 0.0) + hep.get("nt", 0.0) + hep.get("jt", 0.0)
    estimated_total = estimated_vt + estimated_nt
    result: dict[str, Any] = {
        "hep_total": round(hep_total, 3),
        "estimated_total": round(estimated_total, 3),
        "diff_total": round(estimated_total - hep_total, 3),
    }
    if per_tariff:
        result.update(
            {
                "hep_vt": round(hep.get("vt", 0.0), 3),
                "hep_nt": round(hep.get("nt", 0.0), 3),
                "estimated_vt": round(estimated_vt, 3),
                "estimated_nt": round(estimated_nt, 3),
                "diff_vt": round(estimated_vt - hep.get("vt", 0.0), 3),
                "diff_nt": round(estimated_nt - hep.get("nt", 0.0), 3),
            }
        )
    return result


def compare_with_hep_kwh(
    data: dict[str, Any],
    history: dict[str, dict[str, Any]],
    tariff: HepTariff = DEFAULT_TARIFF,
) -> dict[str, Any] | None:
    """Check the integration's kWh against HEP's own monthly figures.

    - ``register``: import (and, from HEP Elektra, export) per tariff as HEP
      measured it, against the sum of the 15-minute readings, for the
      latest month that has both. Per tariff whenever HEP splits VT/NT,
      also for single-tariff billing: the split shows whether readings are
      assigned to the right tariff.
    - ``billed`` (HEPI): billed kWh after self-supply netting against the
      integration's netting of the same month.

    Returns None when the portal reports neither.
    """
    register = data.get("account_register_import_kwh") or {}
    register_export = data.get("account_register_export_kwh") or {}
    billed = data.get("account_billed_kwh") or {}
    if not register and not billed:
        return None

    def _splits(hep: dict[str, float]) -> bool:
        return not hep.get("jt")

    def _within(check: dict[str, Any], tolerance: float) -> bool:
        return all(
            abs(check[key]) <= tolerance
            for key in ("diff_total", "diff_vt", "diff_nt")
            if key in check
        )

    result: dict[str, Any] = {"register": None, "billed": None}
    within: list[bool] = []

    if (period := _latest_common(register, history)) is not None:
        month = _month_kwh(history[period])
        imported = _kwh_diff(
            register[period],
            month["import_vt_kwh"],
            month["import_nt_kwh"],
            _splits(register[period]),
        )
        result["register"] = {"period": period, "import": imported}
        within.append(_within(imported, REGISTER_TOLERANCE_KWH))
        if period in register_export:
            exported = _kwh_diff(
                register_export[period],
                month["export_vt_kwh"],
                month["export_nt_kwh"],
                _splits(register_export[period]),
            )
            result["register"]["export"] = exported
            within.append(_within(exported, REGISTER_TOLERANCE_KWH))

    if (period := _latest_common(billed, history)) is not None:
        month_result = calculate_month_result(**_month_kwh(history[period]), tariff=tariff)
        check = _kwh_diff(
            billed[period],
            month_result["billed_import_vt_kwh"],
            month_result["billed_import_nt_kwh"],
            tariff.net_metering == "per_tariff" and _splits(billed[period]),
        )
        result["billed"] = {"period": period, **check}
        within.append(_within(check, BILLED_TOLERANCE_KWH))

    if not within:
        return None
    result["status"] = "match" if all(within) else "difference"
    return result
