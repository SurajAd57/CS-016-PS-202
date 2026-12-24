
"""
Weighment Physics and Cane Aging Engine
Project: PS-202 - CS-016

BR-03: Net Weight and Trash Allowance
BR-10: Cane Staling and Deterioration Penalty
BR-11: Weight Rounding
"""

import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from src.models.grower import Grower
from src.models.weighment import WeighmentSlip
from src.models.weighed_delivery import WeighedDelivery


GRACE_PERIOD_HOURS = Decimal("48")
STALING_INTERVAL_HOURS = Decimal("24")
STALING_RATE = Decimal("1.00")
MAX_STALING_PENALTY = Decimal("5.00")
WEIGHT_ROUNDING_UNIT = Decimal("10")


def calculate_trash_reduction_pct(harvesting_mode: str) -> Decimal:
    """Calculate trash deduction: mechanical 2%, manual/self 1%."""

    if not harvesting_mode or not harvesting_mode.strip():
        raise ValueError("Harvesting mode cannot be empty.")

    mode = harvesting_mode.strip().lower()

    if "mech" in mode:
        return Decimal("2.0")

    if "manual" in mode or "self" in mode:
        return Decimal("1.0")

    raise ValueError(f"Unsupported harvesting mode: {harvesting_mode}")


def calculate_trash_allowance(harvesting_mode: str) -> Decimal:
    """Backward-compatible trash allowance function."""
    return calculate_trash_reduction_pct(harvesting_mode)


def calculate_staling_reduction_pct(
    harvest_time: datetime,
    delivery_time: datetime,
) -> Decimal:
    """
    First 48 hours: 0%.
    Each additional 24-hour block or fraction: 1%.
    Maximum penalty: 5%.
    """

    if delivery_time < harvest_time:
        raise ValueError(
            "Delivery time cannot be earlier than harvest time."
        )

    seconds = (delivery_time - harvest_time).total_seconds()
    hours = Decimal(str(seconds)) / Decimal("3600")

    if hours <= GRACE_PERIOD_HOURS:
        return Decimal("0.0")

    excess_hours = hours - GRACE_PERIOD_HOURS

    blocks = math.ceil(
        float(excess_hours / STALING_INTERVAL_HOURS)
    )

    penalty = min(blocks, int(MAX_STALING_PENALTY))

    return Decimal(str(penalty)).quantize(Decimal("0.1"))


def calculate_staling_penalty(
    harvest_timestamp: datetime,
    delivery_timestamp: datetime,
) -> Decimal:
    """Backward-compatible staling penalty function."""
    return calculate_staling_reduction_pct(
        harvest_timestamp,
        delivery_timestamp,
    )


def round_to_nearest_10kg(weight_kg: Decimal) -> Decimal:
    """Round billable weight to the nearest 10 kg using HALF_UP."""

    if weight_kg < 0:
        raise ValueError("Weight cannot be negative.")

    units = (weight_kg / WEIGHT_ROUNDING_UNIT).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP,
    )

    return units * WEIGHT_ROUNDING_UNIT


def round_billable_weight(weight_kg: Decimal) -> Decimal:
    """Backward-compatible weight rounding function."""
    return round_to_nearest_10kg(weight_kg)


def evaluate_weighment(
    slip: WeighmentSlip,
    grower: Grower,
) -> WeighedDelivery:
    """
    Evaluate a weighment slip.

    1. Calculate gross minus tare.
    2. Apply trash deduction.
    3. Apply staling deduction to the remaining weight.
    4. Round billable weight to nearest 10 kg.
    5. Convert billable weight into tonnes.
    """

    if slip.gross_weight_kg < 0:
        raise ValueError("Gross weight cannot be negative.")

    if slip.tare_weight_kg < 0:
        raise ValueError("Tare weight cannot be negative.")

    if slip.gross_weight_kg < slip.tare_weight_kg:
        raise ValueError(
            "Gross weight cannot be less than tare weight."
        )

    if slip.delivery_timestamp < slip.harvest_timestamp:
        raise ValueError(
            "Delivery cannot occur before harvesting."
        )

    raw_weight = slip.gross_weight_kg - slip.tare_weight_kg

    trash_pct = calculate_trash_reduction_pct(
        grower.harvesting_mode
    )

    staling_pct = calculate_staling_reduction_pct(
        slip.harvest_timestamp,
        slip.delivery_timestamp,
    )

    # Apply deductions sequentially.
    weight_after_trash = raw_weight * (
        Decimal("1") - trash_pct / Decimal("100")
    )

    net_weight = weight_after_trash * (
        Decimal("1") - staling_pct / Decimal("100")
    )

    billable_weight = round_to_nearest_10kg(net_weight)

    billable_tonnes = (
        billable_weight / Decimal("1000")
    ).quantize(
        Decimal("0.001"),
        rounding=ROUND_HALF_UP,
    )

    return WeighedDelivery(
        weighment_id=slip.weighment_id,
        grower_id=slip.grower_id,
        gross_weight_kg=slip.gross_weight_kg,
        tare_weight_kg=slip.tare_weight_kg,
        trash_reduction_pct=trash_pct,
        staling_reduction_pct=staling_pct,
        net_weight_kg=net_weight.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        ),
        billable_weight_kg=billable_weight,
        billable_tonnes=billable_tonnes,
    )


def calculate_weighed_delivery(
    slip: WeighmentSlip,
    harvesting_mode: str,
) -> WeighedDelivery:
    """Backward-compatible interface accepting harvesting mode directly."""

    grower = Grower(
        grower_id=slip.grower_id,
        grower_name="",
        plot_distance_km=Decimal("0"),
        harvesting_mode=harvesting_mode,
    )

    return evaluate_weighment(slip, grower)
