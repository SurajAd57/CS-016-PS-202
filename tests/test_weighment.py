from datetime import datetime, timedelta
from decimal import Decimal
import pytest

from src.models.grower import Grower
from src.models.weighment import WeighmentSlip
from src.weighment.weighment_eval import (
    calculate_trash_reduction_pct,
    calculate_staling_reduction_pct,
    round_to_nearest_10kg,
    evaluate_weighment,
)


def test_trash_reduction_percentage():
    # BR-03
    assert calculate_trash_reduction_pct("mill_mechanical") == Decimal("2.0")
    assert calculate_trash_reduction_pct("mechanical") == Decimal("2.0")
    assert calculate_trash_reduction_pct("mill_manual") == Decimal("1.0")
    assert calculate_trash_reduction_pct("manual") == Decimal("1.0")
    assert calculate_trash_reduction_pct("self") == Decimal("1.0")


def test_staling_reduction_grace_period():
    # BR-10: First 48 hours free
    harvest = datetime(2026, 11, 1, 8, 0, 0)
    
    # 24 hours
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=24)) == Decimal("0.0")
    # 48 hours exactly
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=48)) == Decimal("0.0")


def test_staling_reduction_edge_case_72_hours():
    # Edge case: 72 hours (48h grace + 24h) = exactly 1.0% penalty
    harvest = datetime(2026, 11, 1, 8, 0, 0)
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=72)) == Decimal("1.0")


def test_staling_reduction_stepping_and_cap():
    harvest = datetime(2026, 11, 1, 8, 0, 0)
    
    # 73 hours (into second 24h block) = 2.0%
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=73)) == Decimal("2.0")
    # 96 hours (48 + 48) = 2.0%
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=96)) == Decimal("2.0")
    # 120 hours (48 + 72) = 3.0%
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=120)) == Decimal("3.0")
    # 144 hours (48 + 96) = 4.0%
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=144)) == Decimal("4.0")
    # 168 hours (48 + 120) = 5.0%
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=168)) == Decimal("5.0")
    # 200 hours (capped at 5.0%)
    assert calculate_staling_reduction_pct(harvest, harvest + timedelta(hours=200)) == Decimal("5.0")


def test_round_to_nearest_10kg():
    # BR-11: half-up to nearest 10 kg
    assert round_to_nearest_10kg(Decimal("10004")) == Decimal("10000")
    assert round_to_nearest_10kg(Decimal("10005")) == Decimal("10010")
    assert round_to_nearest_10kg(Decimal("10009")) == Decimal("10010")
    assert round_to_nearest_10kg(Decimal("10010")) == Decimal("10010")
    assert round_to_nearest_10kg(Decimal("10014.9")) == Decimal("10010")
    assert round_to_nearest_10kg(Decimal("10015.0")) == Decimal("10020")


def test_evaluate_weighment_full():
    grower = Grower(
        grower_id="G001",
        grower_name="Ramesh Patel",
        plot_distance_km=Decimal("15.5"),
        harvesting_mode="mill_mechanical",
    )
    harvest = datetime(2026, 11, 1, 8, 0, 0)
    # Delivered 72 hours later -> 1% staling, 2% trash = 3% total deduction
    delivery = harvest + timedelta(hours=72)
    slip = WeighmentSlip(
        weighment_id="W001",
        grower_id="G001",
        gross_weight_kg=Decimal("15000"),
        tare_weight_kg=Decimal("5000"),
        harvest_timestamp=harvest,
        delivery_timestamp=delivery,
    )
    # Raw weight = 10,000 kg.
    # Total deduction = 3% -> net = 9,700 kg.
    # Billable weight = 9,700 kg (already multiple of 10) -> 9.7 tonnes
    result = evaluate_weighment(slip, grower)

    assert result.weighment_id == "W001"
    assert result.gross_weight_kg == Decimal("15000")
    assert result.tare_weight_kg == Decimal("5000")
    assert result.trash_reduction_pct == Decimal("2.0")
    assert result.staling_reduction_pct == Decimal("1.0")
    assert result.billable_weight_kg == Decimal("9700")
    assert result.billable_tonnes == Decimal("9.700")
