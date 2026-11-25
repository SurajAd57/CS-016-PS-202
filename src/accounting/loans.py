from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Tuple

from src.accounting.interest import to_date
from src.models.loan import LoanRecord

MAX_LOAN_DEDUCTION_RATIO = Decimal("0.50")  # 50% cap


@dataclass
class LoanRecoveryEntry:
    payment_id: str
    grower_id: str
    payment_date: date
    gross_disbursement: Decimal
    loan_deducted: Decimal
    net_cash_disbursed: Decimal
    remaining_loan_balance: Decimal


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


class CropLoanRecoveryManager:
    """
    BR-06: Manages grower crop loan balances across sequential disbursements,
    enforcing the 50.0% deduction ceiling per disbursement.
    """

    def __init__(self, loans: List[LoanRecord]):
        self.initial_balances: Dict[str, Decimal] = {}
        self.remaining_balances: Dict[str, Decimal] = {}
        self.recovery_history: Dict[str, List[LoanRecoveryEntry]] = {}

        for loan in loans:
            prev = self.initial_balances.get(loan.grower_id, Decimal("0"))
            self.initial_balances[loan.grower_id] = prev + loan.outstanding_amount
            self.remaining_balances[loan.grower_id] = prev + loan.outstanding_amount
            self.recovery_history.setdefault(loan.grower_id, [])

    def process_disbursement(
        self,
        payment_id: str,
        grower_id: str,
        payment_date,
        disbursement_amount: Decimal,
    ) -> LoanRecoveryEntry:
        """Apply BR-06 50% cap to a single grower disbursement and update loan ledger."""
        p_date = to_date(payment_date)
        outstanding = self.remaining_balances.get(grower_id, Decimal("0"))
        deducted, remaining, net_disbursed = deduct_crop_loan(
            disbursement_amount, outstanding
        )
        self.remaining_balances[grower_id] = remaining

        entry = LoanRecoveryEntry(
            payment_id=payment_id,
            grower_id=grower_id,
            payment_date=p_date,
            gross_disbursement=disbursement_amount,
            loan_deducted=deducted,
            net_cash_disbursed=net_disbursed,
            remaining_loan_balance=remaining,
        )
        self.recovery_history.setdefault(grower_id, []).append(entry)
        return entry

    def get_total_recovered(self, grower_id: str) -> Decimal:
        return sum(
            (e.loan_deducted for e in self.recovery_history.get(grower_id, [])),
            Decimal("0"),
        )

    def get_remaining_balance(self, grower_id: str) -> Decimal:
        return self.remaining_balances.get(grower_id, Decimal("0"))
