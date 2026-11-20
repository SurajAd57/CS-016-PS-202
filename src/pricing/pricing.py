from decimal import Decimal, ROUND_HALF_UP

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.models.pricing_result import PricingResult
from src.pricing.deductions import (
    calculate_harvesting_deduction_rate,
    calculate_transport_deduction_rate,
    CANE_DEVELOPMENT_FUND_RATE,
    COOPERATIVE_SOCIETY_SHARE_RATE,
)

BASE_RECOVERY = Decimal("10.25")
BASE_FRP = Decimal("3550.00")
STEP_RATE_PER_0_1_PCT = Decimal("34.60")  # ₹34.60 per 0.1% = ₹346.00 per 1.0%
STATUTORY_FLOOR_RECOVERY = Decimal("9.50")
STATUTORY_FLOOR_FRP = Decimal("3290.50")


def calculate_frp_rate(recovery_pct: Decimal) -> Decimal:
    """
    BR-01: FRP Base and Recovery Banding.
    - Base FRP: ₹3,550.00/t at 10.25% recovery.
    - Premium: ₹34.60/t for every 0.1 percentage point above 10.25%.
    - Reduction: ₹34.60/t for every 0.1 point below 10.25%.
    - Statutory Floor: ₹3,290.50/t for recovery at or below 9.50%.
    Rates are calculated to 2 decimal places (paise).
    """
    if recovery_pct <= STATUTORY_FLOOR_RECOVERY:
        return STATUTORY_FLOOR_FRP

    diff = recovery_pct - BASE_RECOVERY
    # (diff / 0.1) * 34.60 == diff * 346.00
    adjustment = (diff / Decimal("0.1")) * STEP_RATE_PER_0_1_PCT
    frp = BASE_FRP + adjustment

    if frp < STATUTORY_FLOOR_FRP:
        frp = STATUTORY_FLOOR_FRP

    return frp.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def price_delivery(
    delivery: WeighedDelivery, grower: Grower, recovery_pct: Decimal
) -> PricingResult:
    """
    Computes complete pricing and deductions for a weighed delivery:
    1. FRP rate based on recovery percentage (BR-01)
    2. Harvesting charge per tonne (BR-04)
    3. Distance transport charge per tonne (BR-05)
    4. Statutory levies per tonne (BR-06)
    5. Gross cane amount and deductions rounded to nearest integer Rupee (BR-11)
    """
    frp_rate = calculate_frp_rate(recovery_pct)
    harvesting_rate = calculate_harvesting_deduction_rate(grower.harvesting_mode)
    transport_rate = calculate_transport_deduction_rate(grower.plot_distance_km)
    cane_dev_fund_rate = CANE_DEVELOPMENT_FUND_RATE
    society_share_rate = COOPERATIVE_SOCIETY_SHARE_RATE

    tonnes = delivery.billable_tonnes

    # Calculate amounts rounded to nearest integer Rupee (BR-11)
    gross_cane_amount = (tonnes * frp_rate).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    harvesting_amount = (tonnes * harvesting_rate).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    transport_amount = (tonnes * transport_rate).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    cane_dev_fund_amount = (tonnes * cane_dev_fund_rate).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    society_share_amount = (tonnes * society_share_rate).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )

    total_deductions = (
        harvesting_amount
        + transport_amount
        + cane_dev_fund_amount
        + society_share_amount
    )
    net_cane_amount = gross_cane_amount - total_deductions

    return PricingResult(
        weighment_id=delivery.weighment_id,
        grower_id=delivery.grower_id,
        recovery_percentage=recovery_pct,
        frp_rate_per_tonne=frp_rate,
        harvesting_deduction_per_tonne=harvesting_rate,
        transport_deduction_per_tonne=transport_rate,
        cane_development_fund_per_tonne=cane_dev_fund_rate,
        society_share_per_tonne=society_share_rate,
        gross_cane_amount=gross_cane_amount,
        total_deductions=total_deductions,
        net_cane_amount=net_cane_amount,
    )
