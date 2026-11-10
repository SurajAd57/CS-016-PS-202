from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass
class PaymentRecord:
    payment_id: str
    grower_id: str
    payment_date: datetime
    amount: Decimal