import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from src.models.grower import Grower
from src.models.weighment import WeighmentSlip
from src.models.weighed_delivery import WeighedDelivery


def calculate_trash_reduction_pct(harvesting_mode: str) -> Decimal:
    """
    BR-03: Trash Allowance Determination.
    - 2.0% for mechanically harvested cane (e.g. 'mechanical', 'mill_mechanical')
    - 1.0% for manually harvested cane ('manual', 'mill_manual', 'self', etc.)
    """
    mode = harvesting_mode.strip().lower()
    if "mech" in mode:
        return Decimal("2.0")
    return Decimal("1.0")


def calculate_staling_reduction_pct(
    harvest_time: datetime, delivery_time: datetime
) -> Decimal:
    """
    BR-10: Cane Staling and Deterioration Penalty.
    - First 48 hours post-harvest: No penalty (0.0%).
    - Delivered > 48 hours: 1.0% net weight reduction per additional 24-hour block or fraction thereof.
    - Maximum penalty capped at 5.0%.
    """
    if delivery_time < harvest_time:
        raise ValueError(
            f"Delivery time ({delivery_time}) cannot be earlier than harvest time ({harvest_time})"
        )

    delta_seconds = (delivery_time - harvest_time).total_seconds()
    hours = Decimal(str(delta_seconds)) / Decimal("3600")

    if hours <= Decimal("48"):
        return Decimal("0.0")

    excess_hours = hours - Decimal("48")
    # Each 24-hour block or fraction thereof incurs 1%
    blocks = math.ceil(float(excess_hours) / 24.0)
    penalty = min(5, blocks)
    return Decimal(str(penalty)).quantize(Decimal("0.1"))


def round_to_nearest_10kg(weight_kg: Decimal) -> Decimal:
    """
    BR-03 & BR-11:
    Billable net weight is rounded half-up to the nearest 10 kg.
    Example:
      10,004 kg -> 10,000 kg
      10,005 kg -> 10,010 kg
      10,009 kg -> 10,010 kg
    """
    tens = (weight_kg / Decimal("10")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return tens * Decimal("10")


def evaluate_weighment(
    slip: WeighmentSlip, grower: Grower
) -> WeighedDelivery:
    """
    Evaluates raw weighment slip against grower profile:
    1. Computes raw weight = gross - tare
    2. Determines trash deduction % (BR-03)
    3. Determines staling deduction % (BR-10)
    4. Computes net weight after deductions
    5. Rounds billable weight to nearest 10 kg (BR-11)
    6. Converts to billable tonnes
    """
    if slip.gross_weight_kg < slip.tare_weight_kg:
        raise ValueError(
            f"Gross weight ({slip.gross_weight_kg}) cannot be less than tare weight ({slip.tare_weight_kg})"
        )

    raw_weight_kg = slip.gross_weight_kg - slip.tare_weight_kg
    trash_pct = calculate_trash_reduction_pct(grower.harvesting_mode)
    staling_pct = calculate_staling_reduction_pct(
        slip.harvest_timestamp, slip.delivery_timestamp
    )

    # Net weight = raw_weight * (1 - (trash% + staling%) / 100)
    total_deduction_pct = trash_pct + staling_pct
    reduction_factor = Decimal("1") - (total_deduction_pct / Decimal("100"))
    net_weight_kg = raw_weight_kg * reduction_factor

    billable_weight_kg = round_to_nearest_10kg(net_weight_kg)
    billable_tonnes = (billable_weight_kg / Decimal("1000")).quantize(
        Decimal("0.001"), rounding=ROUND_HALF_UP
    )

    return WeighedDelivery(
        weighment_id=slip.weighment_id,
        grower_id=slip.grower_id,
        gross_weight_kg=slip.gross_weight_kg,
        tare_weight_kg=slip.tare_weight_kg,
        trash_reduction_pct=trash_pct,
        staling_reduction_pct=staling_pct,
        net_weight_kg=net_weight_kg.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        billable_weight_kg=billable_weight_kg,
        billable_tonnes=billable_tonnes,
    )
