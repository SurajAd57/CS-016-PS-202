from decimal import Decimal, ROUND_HALF_UP


def calculate_harvesting_deduction_rate(harvesting_mode: str) -> Decimal:
    """
    BR-04: Harvesting Charges.
    - Mill manual: ₹700.00 per tonne
    - Mill mechanical: ₹550.00 per tonne
    - Self-harvested: ₹0.00 per tonne
    """
    mode = harvesting_mode.strip().lower()
    if "self" in mode:
        return Decimal("0.00")
    elif "mech" in mode:
        return Decimal("550.00")
    else:  # manual
        return Decimal("700.00")


def calculate_transport_deduction_rate(distance_km: Decimal) -> Decimal:
    """
    BR-05: Distance-Tiered Transport Deductions.
    - Tier 1 (d <= 10 km): ₹200.00 per tonne
    - Tier 2 (10 km < d <= 25 km): ₹300.00 per tonne
    - Tier 3 (d > 25 km): ₹400.00 + ₹10.00 per km beyond 25 km
    - Statutory cap: ₹650.00 per tonne
    """
    if distance_km < Decimal("0"):
        raise ValueError(f"Distance ({distance_km}) cannot be negative")

    if distance_km <= Decimal("10"):
        rate = Decimal("200.00")
    elif distance_km <= Decimal("25"):
        rate = Decimal("300.00")
    else:
        excess_km = distance_km - Decimal("25")
        rate = Decimal("400.00") + (excess_km * Decimal("10.00"))
        if rate > Decimal("650.00"):
            rate = Decimal("650.00")

    return rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# BR-06: Fixed Statutory Cess & Cooperative Levies
CANE_DEVELOPMENT_FUND_RATE = Decimal("10.00")  # ₹10/tonne
COOPERATIVE_SOCIETY_SHARE_RATE = Decimal("5.00")  # ₹5/tonne
