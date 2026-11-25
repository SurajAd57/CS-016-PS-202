from decimal import Decimal
import pytest

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.pricing.pricing import calculate_frp_rate, price_delivery
from src.pricing.deductions import (
    calculate_harvesting_deduction_rate,
    calculate_transport_deduction_rate,
)


def test_frp_rate_exact_baseline():
    # Exactly 10.25% recovery -> ₹3,550.00
    assert calculate_frp_rate(Decimal("10.25")) == Decimal("3550.00")


def test_frp_rate_step_10_30():
    # Exactly 10.30% recovery (+0.05% above baseline -> 0.5 * 34.60 = +17.30)
    assert calculate_frp_rate(Decimal("10.30")) == Decimal("3567.30")


def test_frp_rate_higher_recovery():
    # 11.25% recovery (+1.0% -> 10 * 34.60 = +346.00)
    assert calculate_frp_rate(Decimal("11.25")) == Decimal("3896.00")


def test_frp_rate_floor_and_below():
    # Exactly 9.50% recovery -> statutory floor ₹3,290.50
    assert calculate_frp_rate(Decimal("9.50")) == Decimal("3290.50")
    # Below floor (e.g. 9.20%, 9.00%) -> still statutory floor ₹3,290.50
    assert calculate_frp_rate(Decimal("9.20")) == Decimal("3290.50")
    assert calculate_frp_rate(Decimal("8.50")) == Decimal("3290.50")


def test_harvesting_deductions():
    # BR-04
    assert calculate_harvesting_deduction_rate("mill_manual") == Decimal("700.00")
    assert calculate_harvesting_deduction_rate("manual") == Decimal("700.00")
    assert calculate_harvesting_deduction_rate("mill_mechanical") == Decimal("550.00")
    assert calculate_harvesting_deduction_rate("mechanical") == Decimal("550.00")
    assert calculate_harvesting_deduction_rate("self") == Decimal("0.00")
    assert calculate_harvesting_deduction_rate("self_manual") == Decimal("0.00")


def test_transport_deductions_boundaries():
    # BR-05 & Edge Case Matrix
    # Tier 1 (d <= 10)
    assert calculate_transport_deduction_rate(Decimal("5.0")) == Decimal("200.00")
    assert calculate_transport_deduction_rate(Decimal("10.0")) == Decimal("200.00")

    # Tier 2 (10 < d <= 25)
    assert calculate_transport_deduction_rate(Decimal("15.0")) == Decimal("300.00")
    assert calculate_transport_deduction_rate(Decimal("25.0")) == Decimal("300.00")  # boundary

    # Tier 3 (d > 25): 400 + 10*(d - 25), max 650
    assert calculate_transport_deduction_rate(Decimal("30.0")) == Decimal("450.00")
    assert calculate_transport_deduction_rate(Decimal("50.0")) == Decimal("650.00")  # boundary: 400 + 25*10 = 650
    assert calculate_transport_deduction_rate(Decimal("60.0")) == Decimal("650.00")  # cap: 400 + 35*10 = 750 -> 650


def test_price_delivery_calculation():
    grower = Grower(
        grower_id="G100",
        grower_name="Anita Sharma",
        plot_distance_km=Decimal("20.0"),  # Tier 2 -> ₹300/t
        harvesting_mode="mill_manual",     # ₹700/t
    )
    delivery = WeighedDelivery(
        weighment_id="W100",
        grower_id="G100",
        gross_weight_kg=Decimal("12000"),
        tare_weight_kg=Decimal("2000"),
        trash_reduction_pct=Decimal("1.0"),
        staling_reduction_pct=Decimal("0.0"),
        net_weight_kg=Decimal("9900"),
        billable_weight_kg=Decimal("9900"),
        billable_tonnes=Decimal("9.900"),
    )
    # Recovery = 10.25% -> FRP = ₹3,550.00/t
    # Gross cane amount = 9.900 * 3550 = 35145.00 -> 35145
    # Deductions:
    # Harvesting = 9.900 * 700 = 6930
    # Transport = 9.900 * 300 = 2970
    # Cane dev fund = 9.900 * 10 = 99
    # Society share = 9.900 * 5 = 49.5 -> 50 (ROUND_HALF_UP)
    # Total deductions = 6930 + 2970 + 99 + 50 = 10049
    # Net cane amount = 35145 - 10049 = 25096
    result = price_delivery(delivery, grower, Decimal("10.25"))

    assert result.frp_rate_per_tonne == Decimal("3550.00")
    assert result.gross_cane_amount == Decimal("35145")
    assert result.total_deductions == Decimal("10049")
    assert result.net_cane_amount == Decimal("25096")
