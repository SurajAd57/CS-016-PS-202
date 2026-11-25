from datetime import date, timedelta
from decimal import Decimal
import pytest

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.pricing.pricing import price_delivery
from src.accounting.interest import calculate_delay_days, calculate_delay_interest
from src.accounting.loans import deduct_crop_loan
from src.accounting.instalments import validate_instalment_agreement
from src.accounting.allocation import FIFOAllocationEngine
from src.accounting.reconciliation import reconcile_season_end


def test_payment_deadline_day_14_vs_day_15():
    # BR-07 & Edge Case Matrix:
    # Payment on Day 14 = 0 delay, 0 interest
    # Payment on Day 15 = 1 day of delay interest
    delivery_date = date(2026, 11, 1)

    # Day 14
    day_14 = delivery_date + timedelta(days=14)
    assert calculate_delay_days(delivery_date, day_14) == 0
    assert calculate_delay_interest(Decimal("100000"), 0) == Decimal("0")

    # Day 15
    day_15 = delivery_date + timedelta(days=15)
    assert calculate_delay_days(delivery_date, day_15) == 1
    
    # 100,000 * 0.15 * 1 / 365 = 41.09589 -> 41 (ROUND_HALF_UP)
    interest_1_day = calculate_delay_interest(Decimal("100000"), 1)
    assert interest_1_day == Decimal("41")


def test_crop_loan_recovery_50_pct_cap():
    # BR-06 & Edge Case Matrix:
    # Loan balance ₹8,000; Net payable ₹10,000
    # Deduction capped at 50% (₹5,000). Remaining ₹3,000 rolls over to next cycle.
    net_payable = Decimal("10000")
    outstanding_loan = Decimal("8000")

    loan_deducted, remaining_loan, net_disbursed = deduct_crop_loan(
        net_payable, outstanding_loan
    )
    assert loan_deducted == Decimal("5000")
    assert remaining_loan == Decimal("3000")
    assert net_disbursed == Decimal("5000")

    # When loan is less than 50%
    loan_deducted_2, remaining_loan_2, net_disbursed_2 = deduct_crop_loan(
        Decimal("10000"), Decimal("3000")
    )
    assert loan_deducted_2 == Decimal("3000")
    assert remaining_loan_2 == Decimal("0")
    assert net_disbursed_2 == Decimal("7000")


def test_instalment_agreement_validation_edge_cases():
    # BR-09 & Edge Case Matrix:
    # Net payable = 10,000
    net_payable = Decimal("10000")

    # 59.9% paid by Day 14 (5,990 paid) -> void!
    is_valid, reason = validate_instalment_agreement(
        net_billable_amount=net_payable,
        amount_paid_by_day_14=Decimal("5990"),
        has_agreement=True,
        instalment_count=2,
    )
    assert not is_valid
    assert "Instalment breach" in reason

    # 60.0% paid by Day 14 (6,000 paid) -> valid
    is_valid_60, _ = validate_instalment_agreement(
        net_billable_amount=net_payable,
        amount_paid_by_day_14=Decimal("6000"),
        has_agreement=True,
        instalment_count=2,
    )
    assert is_valid_60

    # Multiple instalments attempted without written agreement -> invalid
    is_valid_no_agree, reason_no_agree = validate_instalment_agreement(
        net_billable_amount=net_payable,
        amount_paid_by_day_14=Decimal("6000"),
        has_agreement=False,
        instalment_count=2,
    )
    assert not is_valid_no_agree
    assert "without written grower agreement" in reason_no_agree


def test_fifo_payment_allocation_hierarchy():
    # BR-08: FIFO Payment Allocation:
    # 1. Oldest unpaid delivery cleared first
    # 2. Accrued interest liquidated before principal
    engine = FIFOAllocationEngine()

    grower_id = "G001"
    # Delivery 1 on Nov 1: ₹10,000 principal
    engine.register_delivery("W001", grower_id, date(2026, 11, 1), Decimal("10000"))
    # Delivery 2 on Nov 5: ₹10,000 principal
    engine.register_delivery("W002", grower_id, date(2026, 11, 5), Decimal("10000"))

    # Payment arrives on Nov 25 (24 days after W001 -> 10 delay days; 20 days after W002 -> 6 delay days)
    # W001 delay interest: 10000 * 0.15 * 10 / 365 = 41.09 -> ₹41
    # Payment amount = ₹6,000
    allocations = engine.allocate_payment("P001", grower_id, date(2026, 11, 25), Decimal("6000"))

    # Exactly 1 allocation made to W001:
    assert len(allocations) == 1
    alloc = allocations[0]
    assert alloc.weighment_id == "W001"
    assert alloc.interest_allocated == Decimal("41")  # Interest cleared first
    assert alloc.principal_allocated == Decimal("5959")  # 6000 - 41 = 5959
    assert alloc.unallocated_remainder == Decimal("0")

    # Second payment arrives: ₹15,000 (enough to finish W001 and pay part of W002)
    # Remaining principal on W001 = 10000 - 5959 = 4041
    allocations_2 = engine.allocate_payment("P002", grower_id, date(2026, 11, 25), Decimal("15000"))
    assert len(allocations_2) == 2
    
    # First part settles remainder of W001:
    assert allocations_2[0].weighment_id == "W001"
    assert allocations_2[0].principal_allocated == Decimal("4041")

    # Second part rolls over to W002 (oldest remaining):
    assert allocations_2[1].weighment_id == "W002"
    # W002 interest: 10000 * 0.15 * 6 / 365 = 24.65 -> ₹25
    assert allocations_2[1].interest_allocated == Decimal("25")
    # Remainder to W002 principal: 15000 - 4041 - 25 = 10934 -> but principal is 10000 -> pays 10000
    assert allocations_2[1].principal_allocated == Decimal("10000")
    assert allocations_2[1].unallocated_remainder == Decimal("934")


def test_season_end_true_up_and_clawback():
    # BR-02 & Edge Case Matrix:
    grower = Grower(
        grower_id="G200",
        grower_name="Kavita Rao",
        plot_distance_km=Decimal("10.0"),
        harvesting_mode="self",
    )
    delivery = WeighedDelivery(
        weighment_id="W200",
        grower_id="G200",
        gross_weight_kg=Decimal("11000"),
        tare_weight_kg=Decimal("1000"),
        trash_reduction_pct=Decimal("1.0"),
        staling_reduction_pct=Decimal("0.0"),
        net_weight_kg=Decimal("9900"),
        billable_weight_kg=Decimal("9900"),
        billable_tonnes=Decimal("9.900"),
    )
    # Interim recovery: 10.25% (Base FRP = 3,550/t)
    interim_pricing = price_delivery(delivery, grower, Decimal("10.25"))

    growers_map = {"G200": grower}
    deliveries = [delivery]
    interim_map = {"W200": interim_pricing}

    # Case 1: Final recovery HIGHER (10.35%) -> True-Up Arrears payable to grower
    summary_higher = reconcile_season_end(
        deliveries, growers_map, interim_map, final_season_recovery=Decimal("10.35")
    )
    assert summary_higher.total_arrears_payable > Decimal("0")
    assert summary_higher.total_clawback_receivable == Decimal("0")
    assert not summary_higher.delivery_records[0].is_clawback

    # Case 2: Final recovery LOWER (9.50%) -> Clawback Debit from grower
    summary_lower = reconcile_season_end(
        deliveries, growers_map, interim_map, final_season_recovery=Decimal("9.50")
    )
    assert summary_lower.total_clawback_receivable > Decimal("0")
    assert summary_lower.total_arrears_payable == Decimal("0")
    assert summary_lower.delivery_records[0].is_clawback
