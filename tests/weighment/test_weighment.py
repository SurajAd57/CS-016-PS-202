
import pytest

from datetime import datetime, timedelta
from decimal import Decimal

from src.models.weighment import WeighmentSlip

from src.weighment.weighment_eval import (
    calculate_trash_allowance,
    calculate_staling_penalty,
    round_billable_weight,
    calculate_weighed_delivery
)


BASE_TIME = datetime(2026, 11, 24, 8, 0, 0)


def create_slip(delay_hours=48):

    return WeighmentSlip(
        weighment_id="W001",
        grower_id="G001",
        gross_weight_kg=Decimal("10000"),
        tare_weight_kg=Decimal("2000"),
        harvest_timestamp=BASE_TIME,
        delivery_timestamp=BASE_TIME + timedelta(
            hours=delay_hours
        )
    )


# BR-03 Tests

def test_manual_trash_allowance():
    assert calculate_trash_allowance("manual") == Decimal("1.00")


def test_mechanical_trash_allowance():
    assert calculate_trash_allowance("mechanical") == Decimal("2.00")


def test_invalid_harvesting_mode():
    with pytest.raises(ValueError):
        calculate_trash_allowance("unknown")


# BR-10 Tests

def test_staling_at_48_hours():
    assert calculate_staling_penalty(
        BASE_TIME,
        BASE_TIME + timedelta(hours=48)
    ) == Decimal("0.00")


def test_staling_at_72_hours():
    assert calculate_staling_penalty(
        BASE_TIME,
        BASE_TIME + timedelta(hours=72)
    ) == Decimal("1.00")


def test_staling_at_170_hours():
    assert calculate_staling_penalty(
        BASE_TIME,
        BASE_TIME + timedelta(hours=170)
    ) == Decimal("5.00")


def test_staling_just_after_72_hours():
    assert calculate_staling_penalty(
        BASE_TIME,
        BASE_TIME + timedelta(hours=72, seconds=1)
    ) == Decimal("2.00")


def test_staling_maximum_penalty():
    assert calculate_staling_penalty(
        BASE_TIME,
        BASE_TIME + timedelta(hours=300)
    ) == Decimal("5.00")


# BR-11 Tests

def test_rounding_down():
    assert round_billable_weight(
        Decimal("1004")
    ) == Decimal("1000")


def test_rounding_up():
    assert round_billable_weight(
        Decimal("1006")
    ) == Decimal("1010")


def test_rounding_half_up():
    assert round_billable_weight(
        Decimal("1005")
    ) == Decimal("1010")


# Complete delivery test

def test_complete_manual_delivery():

    slip = create_slip(delay_hours=48)

    result = calculate_weighed_delivery(
        slip,
        "manual"
    )

    assert result.weighment_id == "W001"
    assert result.trash_reduction_pct == Decimal("1.00")
    assert result.staling_reduction_pct == Decimal("0.00")
    assert result.net_weight_kg == Decimal("7920.00")
    assert result.billable_weight_kg == Decimal("7920")
    assert result.billable_tonnes == Decimal("7.92")


def test_complete_mechanical_delivery():

    slip = create_slip(delay_hours=72)

    result = calculate_weighed_delivery(
        slip,
        "mechanical"
    )

    assert result.trash_reduction_pct == Decimal("2.00")
    assert result.staling_reduction_pct == Decimal("1.00")
    assert result.net_weight_kg == Decimal("7761.60")
    assert result.billable_weight_kg == Decimal("7760")


def test_tare_greater_than_gross():
    slip = create_slip()

    slip.tare_weight_kg = Decimal("11000")

    with pytest.raises(ValueError):
        calculate_weighed_delivery(slip, "manual")


def test_negative_weight_rounding():
    with pytest.raises(ValueError):
        round_billable_weight(Decimal("-100"))


def test_delivery_before_harvest():
    with pytest.raises(ValueError):
        calculate_staling_penalty(
            BASE_TIME,
            BASE_TIME - timedelta(hours=1)
        )

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from src.weighment.weighment_eval import (
    calculate_trash_allowance,
    calculate_staling_penalty,
    round_billable_weight,
)


def test_manual_trash_allowance():
    assert calculate_trash_allowance("manual") == Decimal("0.01")


def test_mechanical_trash_allowance():
    assert calculate_trash_allowance("mechanical") == Decimal("0.02")


def test_staling_after_48_hours():
    harvest = datetime(2026, 1, 1, 8, 0)
    delivery = harvest + timedelta(hours=48)

    assert calculate_staling_penalty(harvest, delivery) == Decimal("0")


def test_staling_after_72_hours():
    harvest = datetime(2026, 1, 1, 8, 0)
    delivery = harvest + timedelta(hours=72)

    assert calculate_staling_penalty(harvest, delivery) == Decimal("0.01")


def test_staling_after_96_hours():
    harvest = datetime(2026, 1, 1, 8, 0)
    delivery = harvest + timedelta(hours=96)

    assert calculate_staling_penalty(harvest, delivery) == Decimal("0.02")


def test_staling_maximum_penalty():
    harvest = datetime(2026, 1, 1, 8, 0)
    delivery = harvest + timedelta(hours=200)

    assert calculate_staling_penalty(harvest, delivery) == Decimal("0.05")


def test_weight_rounding():
    assert round_billable_weight(Decimal("1234")) == Decimal("1230")


def test_weight_rounding_half_up():
    assert round_billable_weight(Decimal("1235")) == Decimal("1240")
