
"""
Weighment Physics and Cane Aging Engine
Project: PS-202 - CS-016
Developer: Tarun S

Implements:
BR-03: Net Weight and Trash Allowance
BR-10: Cane Staling and Deterioration Penalty
BR-11: Weight Rounding
"""

from decimal import (
    Decimal,
    ROUND_HALF_UP,
    ROUND_CEILING
)

from datetime import datetime

from src.models.weighment import WeighmentSlip
from src.models.weighed_delivery import WeighedDelivery


# BR-03: Trash deduction percentages
TRASH_ALLOWANCE = {
    "manual": Decimal("1.00"),
    "mechanical": Decimal("2.00")
}

# BR-10: Staling configuration
GRACE_PERIOD_HOURS = Decimal("48")
STALING_INTERVAL_HOURS = Decimal("24")
STALING_RATE = Decimal("1.00")
MAX_STALING_PENALTY = Decimal("5.00")

# BR-11: Weight rounding unit
WEIGHT_ROUNDING_UNIT = Decimal("10")


def calculate_trash_allowance(harvesting_mode: str) -> Decimal:
    """
    Return trash deduction percentage based on harvesting method.

    Manual harvesting: 1%
    Mechanical harvesting: 2%
    """
    mode = harvesting_mode.strip().lower()

    if mode not in TRASH_ALLOWANCE:
        raise ValueError(
            "Harvesting mode must be 'manual' or 'mechanical'."
        )

    return TRASH_ALLOWANCE[mode]


def calculate_staling_penalty(
    harvest_timestamp: datetime,
    delivery_timestamp: datetime
) -> Decimal:
    """
    Calculate staling reduction percentage.

    First 48 hours: No penalty.
    Every additional 24-hour block or fraction: 1%.
    Maximum penalty: 5%.
    """

    if delivery_timestamp < harvest_timestamp:
        raise ValueError(
            "Delivery timestamp cannot be before harvest timestamp."
        )

    delay_seconds = (
        delivery_timestamp - harvest_timestamp
    ).total_seconds()

    delay_hours = Decimal(str(delay_seconds)) / Decimal("3600")

    if delay_hours <= GRACE_PERIOD_HOURS:
        return Decimal("0.00")

    additional_hours = delay_hours - GRACE_PERIOD_HOURS

    penalty_blocks = (
        additional_hours / STALING_INTERVAL_HOURS
    ).to_integral_value(rounding=ROUND_CEILING)

    penalty = penalty_blocks * STALING_RATE

    return min(penalty, MAX_STALING_PENALTY).quantize(
        Decimal("0.01")
    )


def round_billable_weight(weight_kg: Decimal) -> Decimal:
    """
    BR-11: Round weight half-up to nearest 10 kg.
    """

    if weight_kg < 0:
        raise ValueError("Weight cannot be negative.")

    rounded_units = (
        weight_kg / WEIGHT_ROUNDING_UNIT
    ).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP
    )

    return rounded_units * WEIGHT_ROUNDING_UNIT


def calculate_weighed_delivery(
    slip: WeighmentSlip,
    harvesting_mode: str
) -> WeighedDelivery:
    """
    Calculate final billable cane delivery.

    Processing order:
    1. Calculate cane weight (gross - tare).
    2. Apply trash deduction.
    3. Apply staling deduction.
    4. Round billable weight to nearest 10 kg.
    5. Convert billable weight into tonnes.

    Returns:
        WeighedDelivery object.
    """

    # Validate weight values
    if slip.gross_weight_kg < 0:
        raise ValueError("Gross weight cannot be negative.")

    if slip.tare_weight_kg < 0:
        raise ValueError("Tare weight cannot be negative.")

    if slip.tare_weight_kg > slip.gross_weight_kg:
        raise ValueError(
            "Tare weight cannot exceed gross weight."
        )

    # Calculate actual cane weight
    cane_weight = (
        slip.gross_weight_kg - slip.tare_weight_kg
    )

    # BR-03: Trash allowance
    trash_pct = calculate_trash_allowance(harvesting_mode)

    weight_after_trash = cane_weight * (
        Decimal("1") - trash_pct / Decimal("100")
    )

    # BR-10: Staling penalty
    staling_pct = calculate_staling_penalty(
        slip.harvest_timestamp,
        slip.delivery_timestamp
    )

    net_weight = weight_after_trash * (
        Decimal("1") - staling_pct / Decimal("100")
    )

    # BR-11: Round final billable weight
    billable_weight = round_billable_weight(net_weight)

    # Convert kilograms into tonnes
    billable_tonnes = billable_weight / Decimal("1000")

    # Return shared project model
    return WeighedDelivery(
        weighment_id=slip.weighment_id,
        grower_id=slip.grower_id,
        gross_weight_kg=slip.gross_weight_kg,
        tare_weight_kg=slip.tare_weight_kg,
        trash_reduction_pct=trash_pct,
        staling_reduction_pct=staling_pct,
        net_weight_kg=net_weight,
        billable_weight_kg=billable_weight,
        billable_tonnes=billable_tonnes
    )
