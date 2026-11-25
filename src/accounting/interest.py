from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Union

ANNUAL_INTEREST_RATE = Decimal("0.15")  # 15.0% per annum
STATUTORY_DEADLINE_DAYS = 14  # Day 14 deadline
DAYS_IN_YEAR = Decimal("365")


def to_date(dt: Union[date, datetime]) -> date:
    if isinstance(dt, datetime):
        return dt.date()
    return dt


def calculate_delay_days(
    delivery_date: Union[date, datetime], payment_date: Union[date, datetime]
) -> int:
    """
    BR-07: Statutory Payment Deadline.
    - Payments made within 14 calendar days of delivery incur 0 delay days.
    - From Day 15 onwards, each calendar day is counted.
      Day 14 -> 0 delay days
      Day 15 -> 1 delay day
    """
    d_date = to_date(delivery_date)
    p_date = to_date(payment_date)

    diff_days = (p_date - d_date).days
    if diff_days <= STATUTORY_DEADLINE_DAYS:
        return 0
    return diff_days - STATUTORY_DEADLINE_DAYS


def calculate_delay_interest(
    principal_balance: Decimal, delay_days: int
) -> Decimal:
    """
    BR-07 & BR-11:
    Interest = Principal * (15 / 100) * (Days of Delay / 365)
    Rounded half-up to nearest integer Rupee.
    """
    if principal_balance <= Decimal("0") or delay_days <= 0:
        return Decimal("0")

    interest = (
        principal_balance
        * ANNUAL_INTEREST_RATE
        * (Decimal(str(delay_days)) / DAYS_IN_YEAR)
    )
    return interest.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
