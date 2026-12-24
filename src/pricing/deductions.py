"""
Per-tonne deductions from the cane price.
BR-04 harvesting, BR-05 transport, BR-06 statutory levies.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Tuple

# BR-04: harvesting charge per tonne for each accepted harvesting mode.
# The mill charges only when it does the harvesting.
HARVESTING_RATES = {
    "manual": Decimal("700.00"),
    "mill_manual": Decimal("700.00"),
    "mechanical": Decimal("550.00"),
    "mill_mechanical": Decimal("550.00"),
    "self": Decimal("0.00"),
    "self_manual": Decimal("0.00"),
    "self_mechanical": Decimal("0.00"),
}

# BR-05: transport charge per tonne by distance from the mill.
TIER_1_MAX_KM = Decimal("10")
TIER_2_MAX_KM = Decimal("25")
TIER_1_RATE = Decimal("200.00")
TIER_2_RATE = Decimal("300.00")
TIER_3_BASE_RATE = Decimal("400.00")
TIER_3_RATE_PER_EXTRA_KM = Decimal("10.00")
MAX_TRANSPORT_RATE = Decimal("650.00")

# BR-06: fixed levies per tonne.
CANE_DEVELOPMENT_FUND_RATE = Decimal("10.00")
COOPERATIVE_SOCIETY_SHARE_RATE = Decimal("5.00")


def round_rate(rate: Decimal) -> Decimal:
    """BR-11: per-tonne rates are kept to the paise, rounded half-up."""
    return rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def round_rupee(amount: Decimal) -> Decimal:
    """BR-11: bill amounts are rounded half-up to the rupee."""
    return amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def calculate_harvesting_deduction_rate(harvesting_mode: str) -> Decimal:
    """
    BR-04: harvesting charge per tonne.

    Raises ValueError for an unknown mode, so that a typing mistake in the
    input is reported instead of being charged at the wrong rate.
    """
    mode = harvesting_mode.strip().lower()
    if mode not in HARVESTING_RATES:
        raise ValueError(
            f"Unknown harvesting mode {harvesting_mode!r}. "
            f"Expected one of: {', '.join(HARVESTING_RATES)}."
        )
    return HARVESTING_RATES[mode]


def calculate_transport_deduction_rate(distance_km: Decimal) -> Decimal:
    """
    BR-05: transport charge per tonne.

    - Up to and including 10 km: Rs 200
    - Above 10 km, up to and including 25 km: Rs 300
    - Above 25 km: Rs 400 + Rs 10 per km beyond 25 km, capped at Rs 650
    """
    if not distance_km.is_finite() or distance_km < 0:
        raise ValueError(f"Distance must be zero or more, got {distance_km}.")

    if distance_km <= TIER_1_MAX_KM:
        return TIER_1_RATE
    if distance_km <= TIER_2_MAX_KM:
        return TIER_2_RATE

    extra_km = distance_km - TIER_2_MAX_KM
    rate = TIER_3_BASE_RATE + extra_km * TIER_3_RATE_PER_EXTRA_KM
    return round_rate(min(rate, MAX_TRANSPORT_RATE))


def calculate_statutory_levies(tonnes: Decimal) -> Tuple[Decimal, Decimal]:
    """
    BR-06: levies on one delivery, each rounded to the rupee.

    Returns (cane development fund, cooperative society share).
    Crop loan recovery, the other part of BR-06, is in src/accounting/loans.py.
    """
    if not tonnes.is_finite() or tonnes < 0:
        raise ValueError(f"Tonnes must be zero or more, got {tonnes}.")

    return (
        round_rupee(tonnes * CANE_DEVELOPMENT_FUND_RATE),
        round_rupee(tonnes * COOPERATIVE_SOCIETY_SHARE_RATE),
    )
