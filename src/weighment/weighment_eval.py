
import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from src.models.grower import Grower
from src.models.weighment import WeighmentSlip
from src.models.weighed_delivery import WeighedDelivery


# ============================================================
# BR-03: TRASH REDUCTION
# ============================================================

def calculate_trash_reduction_pct(harvesting_mode: str) -> Decimal:
    """
    Calculate trash reduction percentage.

    Mechanical harvesting: 2%
    Manual harvesting: 1%
    Self harvesting: 1%
    """

    if not harvesting_mode or not harvesting_mode.strip():
        raise ValueError("Harvesting mode cannot be empty.")

    mode = harvesting_mode.strip().lower()

    if "mech" in mode:
        return Decimal("2.0")

    if "manual" in mode or "self" in mode:
        return Decimal("1.0")

    raise ValueError(f"Unsupported harvesting mode: {harvesting_mode}")


# Backward-compatible function
def calculate_trash_allowance(harvesting_mode: str) -> Decimal:
    """Original interface retained for existing tests."""
    return calculate_trash_reduction_pct(harvesting_mode)


# ============================================================
# BR-10: STALING REDUCTION
# ============================================================

def calculate_staling_reduction_pct(
    harvest_time: datetime,
    delivery_time: datetime
) -> Decimal:
    """
    Calculate staling reduction.

    First 48 hours: 0%
    Every additional 24-hour block or fraction: 1%
    Maximum penalty: 5%
    """

    if delivery_time < harvest_time:
        raise ValueError(
            "Delivery time cannot be earlier than harvest time."
        )

    delta_seconds = (
        delivery_time - harvest_time
    ).total_seconds()

    hours = Decimal(str(delta_seconds)) / Decimal("3600")

    if hours <= Decimal("48"):
        return Decimal("0.0")

    excess_hours = hours - Decimal("48")

    blocks = math.ceil(
        float(excess_hours / Decimal("24"))
    )

    penalty = min(5, blocks)

    return Decimal(str(penalty)).quantize(
        Decimal("0.1")
    )


# Backward-compatible function
def calculate_staling_penalty(
    harvest_timestamp: datetime,
    delivery_timestamp: datetime
) -> Decimal:
    """Original interface retained for existing tests."""

    return calculate_staling_reduction_pct(
        harvest_timestamp,
        delivery_timestamp
    )


# ============================================================
# BR-03 / BR-11: BILLABLE WEIGHT ROUNDING
# ============================================================

def round_to_nearest_10kg(weight_kg: Decimal) -> Decimal:
    """
    Round billable weight to nearest 10 kg using HALF_UP.

    Examples:
    10004 kg -> 10000 kg
    10005 kg -> 10010 kg
    10009 kg -> 10010 kg
    """

    if weight_kg < 0:
        raise ValueError("Weight cannot be negative.")

    tens = (
        weight_kg / Decimal("10")
    ).quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP
    )

    return tens * Decimal("10")


# Backward-compatible function
def round_billable_weight(weight_kg: Decimal) -> Decimal:
    """Original interface retained for existing tests."""
    return round_to_nearest_10kg(weight_kg)


# ============================================================
# MAIN WEIGHMENT EVALUATION
# ============================================================

def evaluate_weighment(
    slip: WeighmentSlip,
    grower: Grower
) -> WeighedDelivery:
    """
    Evaluate a weighment slip.

    Processing:
    1. Calculate gross minus tare weight.
    2. Calculate trash reduction.
    3. Calculate staling reduction.
    4. Calculate net weight.
    5. Round billable weight to nearest 10 kg.
    6. Convert billable weight into tonnes.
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

    raw_weight_kg = (
        slip.gross_weight_kg - slip.tare_weight_kg
    )

    trash_pct = calculate_trash_reduction_pct(
        grower.harvesting_mode
    )

    staling_pct = calculate_staling_reduction_pct(
        slip.harvest_timestamp,
        slip.delivery_timestamp
    )

    # Apply the combined percentage deduction.
    total_deduction_pct = trash_pct + staling_pct

    reduction_factor = (
        Decimal("1")
        - total_deduction_pct / Decimal("100")
    )

    net_weight_kg = raw_weight_kg * reduction_factor

    billable_weight_kg = round_to_nearest_10kg(
        net_weight_kg
    )

    billable_tonnes = (
        billable_weight_kg / Decimal("1000")
    ).quantize(
        Decimal("0.001"),
        rounding=ROUND_HALF_UP
    )

    return WeighedDelivery(
        weighment_id=slip.weighment_id,
        grower_id=slip.grower_id,
        gross_weight_kg=slip.gross_weight_kg,
        tare_weight_kg=slip.tare_weight_kg,
        trash_reduction_pct=trash_pct,
        staling_reduction_pct=staling_pct,
        net_weight_kg=net_weight_kg.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        ),
        billable_weight_kg=billable_weight_kg,
        billable_tonnes=billable_tonnes
    )


# Backward-compatible function
def calculate_weighed_delivery(
    slip: WeighmentSlip,
    harvesting_mode: str
) -> WeighedDelivery:
    """
    Original interface retained for Tarun S's implementation.

    Accepts harvesting_mode directly and delegates to the
    team's evaluate_weighment() function.
    """

    grower = Grower(
        grower_id=slip.grower_id,
        grower_name="",
        plot_distance_km=Decimal("0"),
        harvesting_mode=harvesting_mode
    )

    return evaluate_weighment(slip, grower)
