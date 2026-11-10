from dataclasses import dataclass
from decimal import Decimal


@dataclass
class LoanRecord:
    loan_id: str
    grower_id: str
    loan_amount: Decimal
    outstanding_amount: Decimal