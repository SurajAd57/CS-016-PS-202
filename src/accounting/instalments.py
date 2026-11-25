from decimal import Decimal, ROUND_HALF_UP
from typing import Tuple

MIN_DAY_14_THRESHOLD_RATIO = Decimal("0.60")  # 60% requirement


def validate_instalment_agreement(
    net_billable_amount: Decimal,
    amount_paid_by_day_14: Decimal,
    has_agreement: bool,
    instalment_count: int = 1,
) -> Tuple[bool, str]:
    """
    BR-09: Instalment Agreement Validation.
    - Maximum 3 instalments permitted only with active written agreement.
    - At least 60.0% of net billable amount must be paid by Day 14.
    - If condition fails, agreement is void and full outstanding principal
      incurs delay interest from Day 15.
    Returns: (is_valid, reason)
    """
    if instalment_count > 3:
        return False, "Exceeded maximum limit of 3 instalments"

    if instalment_count > 1 and not has_agreement:
        return False, "Multiple instalments attempted without written grower agreement"

    # Threshold check
    min_required = (net_billable_amount * MIN_DAY_14_THRESHOLD_RATIO).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )

    if amount_paid_by_day_14 < min_required:
        return False, (
            f"Instalment breach: Paid ₹{amount_paid_by_day_14} by Day 14, "
            f"required at least 60% (₹{min_required}). Agreement is void."
        )

    return True, "Instalment agreement valid"
