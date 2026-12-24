from decimal import Decimal
import pytest

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.pricing.pricing import calculate_frp_rate, price_delivery
from src.pricing.deductions import (
    calculate_harvesting_deduction_rate,
    calculate_statutory_levies,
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


def test_frp_rate_just_around_boundaries():
    # Just above the 9.50% floor the sliding scale applies again:
    # 3550 - 7.4 * 34.60 = 3293.96
    assert calculate_frp_rate(Decimal("9.51")) == Decimal("3293.96")
    # One full step either side of the 10.25% base
    assert calculate_frp_rate(Decimal("10.15")) == Decimal("3515.40")
    assert calculate_frp_rate(Decimal("10.35")) == Decimal("3584.60")


@pytest.mark.parametrize("recovery", ["-0.01", "100.01", "NaN", "Infinity"])
def test_frp_rate_rejects_impossible_recovery(recovery):
    with pytest.raises(ValueError, match="Recovery"):
        calculate_frp_rate(Decimal(recovery))


@pytest.mark.parametrize(
    "distance, expected",
    [
        ("0", "200.00"),
        ("10", "200.00"),
        ("10.01", "300.00"),
        ("25", "300.00"),
        ("25.01", "400.10"),
        ("49.99", "649.90"),
        ("50", "650.00"),
        ("65", "650.00"),
    ],
)
def test_transport_rate_at_tier_edges(distance, expected):
    assert calculate_transport_deduction_rate(Decimal(distance)) == Decimal(expected)


@pytest.mark.parametrize("distance", ["-1", "NaN", "Infinity"])
def test_transport_rate_rejects_invalid_distance(distance):
    with pytest.raises(ValueError, match="Distance"):
        calculate_transport_deduction_rate(Decimal(distance))


@pytest.mark.parametrize("mode", ["mill_mecanical", "mill", "", "myself"])
def test_harvesting_rate_rejects_unknown_mode(mode):
    # A misspelt mode must not be silently charged at the manual rate.
    with pytest.raises(ValueError, match="harvesting mode"):
        calculate_harvesting_deduction_rate(mode)


def test_harvesting_mode_ignores_case_and_outer_spaces():
    assert calculate_harvesting_deduction_rate(" Mill_Mechanical ") == Decimal("550.00")


def test_statutory_levies():
    # 9.900 t: fund = 99, society = 49.5 -> 50 (half-up)
    assert calculate_statutory_levies(Decimal("9.900")) == (Decimal("99"), Decimal("50"))
    assert calculate_statutory_levies(Decimal("0")) == (Decimal("0"), Decimal("0"))
    with pytest.raises(ValueError, match="Tonnes"):
        calculate_statutory_levies(Decimal("-1"))


@pytest.mark.parametrize(
    "mode, distance, recovery, expected_deductions, expected_net",
    [
        ("self", "10", "9.50", "2150", "30755"),
        ("mill_manual", "25", "10.25", "10150", "25350"),
        ("mill_mechanical", "65", "10.30", "12150", "23523"),
    ],
)
def test_price_delivery_for_each_harvesting_mode(
    mode, distance, recovery, expected_deductions, expected_net
):
    grower = Grower("G1", "Test", Decimal(distance), mode)
    delivery = WeighedDelivery(
        weighment_id="W1",
        grower_id="G1",
        gross_weight_kg=Decimal("15000"),
        tare_weight_kg=Decimal("5000"),
        trash_reduction_pct=Decimal("0"),
        staling_reduction_pct=Decimal("0"),
        net_weight_kg=Decimal("10000"),
        billable_weight_kg=Decimal("10000"),
        billable_tonnes=Decimal("10.000"),
    )
    result = price_delivery(delivery, grower, Decimal(recovery))
    assert result.total_deductions == Decimal(expected_deductions)
    assert result.net_cane_amount == Decimal(expected_net)
