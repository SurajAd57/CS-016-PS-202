from decimal import Decimal, ROUND_HALF_UP
from typing import Tuple

MAX_LOAN_DEDUCTION_RATIO = Decimal("0.50")  # 50% cap


def deduct_crop_loan(
    net_payable: Decimal, outstanding_loan: Decimal
) -> Tuple[Decimal, Decimal, Decimal]:
    """
    BR-06: Crop Loan Recovery.
    - Recovered up to 50.0% of each instalment/disbursement.
    - Returns (loan_deducted, remaining_loan, net_disbursed).
    Rounded half-up to the nearest integer Rupee.
    """
    if net_payable <= Decimal("0") or outstanding_loan <= Decimal("0"):
        return Decimal("0"), max(Decimal("0"), outstanding_loan), max(Decimal("0"), net_payable)

    max_deductible = (net_payable * MAX_LOAN_DEDUCTION_RATIO).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    loan_deducted = min(outstanding_loan, max_deductible)
    remaining_loan = outstanding_loan - loan_deducted
    net_disbursed = net_payable - loan_deducted

    return loan_deducted, remaining_loan, net_disbursed
