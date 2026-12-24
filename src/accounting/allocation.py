from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Optional, Union

from src.accounting.interest import (
    STATUTORY_DEADLINE_DAYS,
    calculate_delay_days,
    calculate_delay_interest,
    to_date,
)


@dataclass
class DeliveryLedger:
    weighment_id: str
    grower_id: str
    delivery_date: date
    net_principal_due: Decimal
    principal_paid: Decimal = Decimal("0")
    accrued_interest: Decimal = Decimal("0")
    interest_paid: Decimal = Decimal("0")
    last_interest_date: Optional[date] = None

    @property
    def principal_outstanding(self) -> Decimal:
        return max(Decimal("0"), self.net_principal_due - self.principal_paid)

    @property
    def interest_outstanding(self) -> Decimal:
        return max(Decimal("0"), self.accrued_interest - self.interest_paid)

    @property
    def total_outstanding(self) -> Decimal:
        return self.principal_outstanding + self.interest_outstanding

    @property
    def is_fully_settled(self) -> bool:
        return self.principal_outstanding == Decimal("0") and self.interest_outstanding == Decimal("0")


@dataclass
class PaymentAllocationRecord:
    payment_id: str
    weighment_id: str
    grower_id: str
    payment_date: date
    interest_allocated: Decimal
    principal_allocated: Decimal
    unallocated_remainder: Decimal


class FIFOAllocationEngine:
    """
    BR-08: FIFO Payment Allocation Hierarchy.
    - Payments clear the oldest unpaid delivery first.
    - For each delivery, accrued delay interest is liquidated before principal.
    - Surplus rolls forward to the next oldest delivery.
    """

    def __init__(self):
        # Maps grower_id -> list of DeliveryLedger (sorted by delivery_date)
        self.grower_ledgers: Dict[str, List[DeliveryLedger]] = {}

    def register_delivery(
        self,
        weighment_id: str,
        grower_id: str,
        delivery_date: Union[date, datetime],
        net_principal_due: Decimal,
    ):
        d_date = to_date(delivery_date)
        ledger = DeliveryLedger(
            weighment_id=weighment_id,
            grower_id=grower_id,
            delivery_date=d_date,
            net_principal_due=net_principal_due,
        )
        if grower_id not in self.grower_ledgers:
            self.grower_ledgers[grower_id] = []
        self.grower_ledgers[grower_id].append(ledger)
        # Keep sorted by delivery date (FIFO order)
        self.grower_ledgers[grower_id].sort(key=lambda x: x.delivery_date)

    def allocate_payment(
        self,
        payment_id: str,
        grower_id: str,
        payment_date: Union[date, datetime],
        payment_amount: Decimal,
    ) -> List[PaymentAllocationRecord]:
        p_date = to_date(payment_date)
        remaining_payment = payment_amount
        allocations: List[PaymentAllocationRecord] = []

        if grower_id not in self.grower_ledgers:
            # No deliveries registered for grower; entire payment unallocated
            allocations.append(
                PaymentAllocationRecord(
                    payment_id=payment_id,
                    weighment_id="",
                    grower_id=grower_id,
                    payment_date=p_date,
                    interest_allocated=Decimal("0"),
                    principal_allocated=Decimal("0"),
                    unallocated_remainder=remaining_payment,
                )
            )
            return allocations

        for ledger in self.grower_ledgers[grower_id]:
            if remaining_payment <= Decimal("0"):
                break
            if ledger.is_fully_settled:
                continue

            # 1. Accrue incremental delay interest since Day 14 or last accrual date
            if ledger.principal_outstanding > Decimal("0"):
                deadline_date = ledger.delivery_date + timedelta(days=STATUTORY_DEADLINE_DAYS)
                effective_from = (
                    max(deadline_date, ledger.last_interest_date)
                    if ledger.last_interest_date is not None
                    else deadline_date
                )
                if p_date > effective_from:
                    incremental_days = (p_date - effective_from).days
                    incremental_interest = calculate_delay_interest(
                        ledger.principal_outstanding, incremental_days
                    )
                    ledger.accrued_interest += incremental_interest
                    ledger.last_interest_date = p_date

            # 2. Liquidate accrued delay interest first
            interest_due = ledger.interest_outstanding
            interest_paid_now = min(remaining_payment, interest_due)
            ledger.interest_paid += interest_paid_now
            remaining_payment -= interest_paid_now

            # 3. Liquidate principal balance second
            principal_due = ledger.principal_outstanding
            principal_paid_now = min(remaining_payment, principal_due)
            ledger.principal_paid += principal_paid_now
            remaining_payment -= principal_paid_now

            allocations.append(
                PaymentAllocationRecord(
                    payment_id=payment_id,
                    weighment_id=ledger.weighment_id,
                    grower_id=grower_id,
                    payment_date=p_date,
                    interest_allocated=interest_paid_now,
                    principal_allocated=principal_paid_now,
                    unallocated_remainder=remaining_payment,
                )
            )

        return allocations
