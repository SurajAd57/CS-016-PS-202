"""
FRP rate (BR-01) and full pricing of one delivery.
"""

from decimal import Decimal

from src.models.grower import Grower
from src.models.pricing_result import PricingResult
from src.models.weighed_delivery import WeighedDelivery
from src.pricing.deductions import (
    CANE_DEVELOPMENT_FUND_RATE,
    COOPERATIVE_SOCIETY_SHARE_RATE,
    calculate_harvesting_deduction_rate,
    calculate_statutory_levies,
    calculate_transport_deduction_rate,
    round_rate,
    round_rupee,
)

BASE_RECOVERY = Decimal("10.25")
BASE_FRP = Decimal("3550.00")
RECOVERY_STEP = Decimal("0.1")
STEP_RATE_PER_0_1_PCT = Decimal("34.60")
STATUTORY_FLOOR_RECOVERY = Decimal("9.50")
STATUTORY_FLOOR_FRP = Decimal("3290.50")


def calculate_frp_rate(recovery_pct: Decimal) -> Decimal:
    """
    BR-01: FRP per tonne for a recovery percentage.

    - 10.25% gives the base of Rs 3,550.00
    - Each 0.1 point above or below adds or removes Rs 34.60. Part steps
      count in proportion (ADR-02), so 10.30% gives Rs 3,567.30
    - 9.50% or below gives the floor of Rs 3,290.50
    """
    if not recovery_pct.is_finite() or not 0 <= recovery_pct <= 100:
        raise ValueError(f"Recovery must be between 0 and 100, got {recovery_pct}.")

    if recovery_pct <= STATUTORY_FLOOR_RECOVERY:
        return STATUTORY_FLOOR_FRP

    steps = (recovery_pct - BASE_RECOVERY) / RECOVERY_STEP
    return round_rate(BASE_FRP + steps * STEP_RATE_PER_0_1_PCT)


def price_delivery(
    delivery: WeighedDelivery, grower: Grower, recovery_pct: Decimal
) -> PricingResult:
    """
    Price one delivery: gross cane value less harvesting, transport and levies.

    Each amount is rounded to the rupee before it is added up (BR-11).
    The caller chooses the recovery: the previous season's final figure for
    interim payments, or this season's final figure for the true-up (BR-02).
    """
    tonnes = delivery.billable_tonnes

    frp_rate = calculate_frp_rate(recovery_pct)
    harvesting_rate = calculate_harvesting_deduction_rate(grower.harvesting_mode)
    transport_rate = calculate_transport_deduction_rate(grower.plot_distance_km)

    gross_cane_amount = round_rupee(tonnes * frp_rate)
    harvesting_amount = round_rupee(tonnes * harvesting_rate)
    transport_amount = round_rupee(tonnes * transport_rate)
    cane_dev_fund_amount, society_share_amount = calculate_statutory_levies(tonnes)

    total_deductions = (
        harvesting_amount
        + transport_amount
        + cane_dev_fund_amount
        + society_share_amount
    )

    return PricingResult(
        weighment_id=delivery.weighment_id,
        grower_id=delivery.grower_id,
        recovery_percentage=recovery_pct,
        frp_rate_per_tonne=frp_rate,
        harvesting_deduction_per_tonne=harvesting_rate,
        transport_deduction_per_tonne=transport_rate,
        cane_development_fund_per_tonne=CANE_DEVELOPMENT_FUND_RATE,
        society_share_per_tonne=COOPERATIVE_SOCIETY_SHARE_RATE,
        gross_cane_amount=gross_cane_amount,
        total_deductions=total_deductions,
        net_cane_amount=gross_cane_amount - total_deductions,
    )
