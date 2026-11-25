from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Tuple

from src.accounting.interest import STATUTORY_DEADLINE_DAYS

MIN_DAY_14_THRESHOLD_RATIO = Decimal("0.60")  # 60% requirement


@dataclass
class InstalmentValidationResult:
    weighment_id: str
    grower_id: str
    has_agreement: bool
    instalment_count: int
    amount_paid_by_day_14: Decimal
    min_required_by_day_14: Decimal
    is_valid: bool
    status: str  # VALID, VOID, NOT_APPLICABLE
    reason: str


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


def evaluate_delivery_instalment_compliance(
    weighment_id: str,
    grower_id: str,
    delivery_date: date,
    net_billable_amount: Decimal,
    has_agreement: bool,
    allocations: List,
) -> InstalmentValidationResult:
    """
    Evaluate BR-09 instalment compliance for a registered delivery ledger
    using its FIFO payment allocations.
    """
    deadline_date = delivery_date + timedelta(days=STATUTORY_DEADLINE_DAYS)
    delivery_allocs = [a for a in allocations if a.weighment_id == weighment_id]

    amount_paid_by_day_14 = sum(
        (
            a.interest_allocated + a.principal_allocated
            for a in delivery_allocs
            if a.payment_date <= deadline_date
        ),
        Decimal("0"),
    )
    instalment_count = len(delivery_allocs)
    min_required = (net_billable_amount * MIN_DAY_14_THRESHOLD_RATIO).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )

    if not has_agreement and instalment_count <= 1:
        return InstalmentValidationResult(
            weighment_id=weighment_id,
            grower_id=grower_id,
            has_agreement=False,
            instalment_count=instalment_count,
            amount_paid_by_day_14=amount_paid_by_day_14,
            min_required_by_day_14=min_required,
            is_valid=True,
            status="NOT_APPLICABLE",
            reason="Standard single-payment terms (no instalment agreement)",
        )

    is_valid, reason = validate_instalment_agreement(
        net_billable_amount=net_billable_amount,
        amount_paid_by_day_14=amount_paid_by_day_14,
        has_agreement=has_agreement,
        instalment_count=max(1, instalment_count),
    )

    return InstalmentValidationResult(
        weighment_id=weighment_id,
        grower_id=grower_id,
        has_agreement=has_agreement,
        instalment_count=instalment_count,
        amount_paid_by_day_14=amount_paid_by_day_14,
        min_required_by_day_14=min_required,
        is_valid=is_valid,
        status="VALID" if is_valid else "VOID",
        reason=reason,
    )
