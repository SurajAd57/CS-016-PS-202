from datetime import date, timedelta
from decimal import Decimal
import pytest

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.pricing.pricing import price_delivery
from src.accounting.interest import calculate_delay_days, calculate_delay_interest
from src.accounting.loans import CropLoanRecoveryManager, deduct_crop_loan
from src.models.loan import LoanRecord
from src.accounting.instalments import (
    evaluate_delivery_instalment_compliance,
    validate_instalment_agreement,
)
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


def test_delivery_instalment_compliance_59_pct_void():
    engine = FIFOAllocationEngine()
    delivery_date = date(2026, 11, 1)
    engine.register_delivery("W300", "G300", delivery_date, Decimal("10000"))

    # Only 59% paid by Day 14 (Nov 15) -> agreement becomes VOID
    allocs = engine.allocate_payment("P300", "G300", date(2026, 11, 15), Decimal("5900"))
    result = evaluate_delivery_instalment_compliance(
        weighment_id="W300",
        grower_id="G300",
        delivery_date=delivery_date,
        net_billable_amount=Decimal("10000"),
        has_agreement=True,
        allocations=allocs,
    )
    assert not result.is_valid
    assert result.status == "VOID"
    assert result.amount_paid_by_day_14 == Decimal("5900")
    assert result.min_required_by_day_14 == Decimal("6000")


def test_delivery_instalment_compliance_60_pct_valid_and_max_3():
    engine = FIFOAllocationEngine()
    delivery_date = date(2026, 11, 1)
    engine.register_delivery("W301", "G301", delivery_date, Decimal("10000"))

    # 60% paid by Day 14, remaining in 2 more instalments (total 3) -> VALID
    allocs = []
    allocs.extend(engine.allocate_payment("P301A", "G301", date(2026, 11, 15), Decimal("6000")))
    allocs.extend(engine.allocate_payment("P301B", "G301", date(2026, 11, 20), Decimal("2000")))
    allocs.extend(engine.allocate_payment("P301C", "G301", date(2026, 11, 25), Decimal("2000")))

    valid_res = evaluate_delivery_instalment_compliance(
        weighment_id="W301",
        grower_id="G301",
        delivery_date=delivery_date,
        net_billable_amount=Decimal("10000"),
        has_agreement=True,
        allocations=allocs,
    )
    assert valid_res.is_valid
    assert valid_res.status == "VALID"
    assert valid_res.instalment_count == 3

    # Adding a 4th instalment breaches max 3 limit -> VOID
    engine2 = FIFOAllocationEngine()
    engine2.register_delivery("W302", "G302", delivery_date, Decimal("10000"))
    allocs4 = []
    allocs4.extend(engine2.allocate_payment("P1", "G302", date(2026, 11, 10), Decimal("6000")))
    allocs4.extend(engine2.allocate_payment("P2", "G302", date(2026, 11, 18), Decimal("1000")))
    allocs4.extend(engine2.allocate_payment("P3", "G302", date(2026, 11, 22), Decimal("1000")))
    allocs4.extend(engine2.allocate_payment("P4", "G302", date(2026, 11, 28), Decimal("1000")))

    void_res = evaluate_delivery_instalment_compliance(
        weighment_id="W302",
        grower_id="G302",
        delivery_date=delivery_date,
        net_billable_amount=Decimal("10000"),
        has_agreement=True,
        allocations=allocs4,
    )
    assert not void_res.is_valid
    assert void_res.status == "VOID"


def test_delivery_instalment_compliance_no_agreement_multiple_payments():
    engine = FIFOAllocationEngine()
    delivery_date = date(2026, 11, 1)
    engine.register_delivery("W303", "G303", delivery_date, Decimal("10000"))

    allocs = []
    allocs.extend(engine.allocate_payment("P1", "G303", date(2026, 11, 10), Decimal("6000")))
    allocs.extend(engine.allocate_payment("P2", "G303", date(2026, 11, 20), Decimal("4000")))

    res = evaluate_delivery_instalment_compliance(
        weighment_id="W303",
        grower_id="G303",
        delivery_date=delivery_date,
        net_billable_amount=Decimal("10000"),
        has_agreement=False,
        allocations=allocs,
    )
    assert not res.is_valid
    assert res.status == "VOID"


def test_end_to_end_engine_reports_instalment_compliance(tmp_path):
    from pathlib import Path
    from src.main import run_engine

    run_engine(
        growers_file=Path("data/growers.csv"),
        weighments_file=Path("data/weighments.csv"),
        recovery_file=Path("data/recovery.csv"),
        payments_file=Path("data/payments.csv"),
        loans_file=Path("data/loans.csv"),
        final_season_recovery=Decimal("10.35"),
        out_dir=tmp_path,
    )

    g001_stmt = (tmp_path / "STATEMENT_GROWER_G001.txt").read_text(encoding="utf-8")
    g003_stmt = (tmp_path / "STATEMENT_GROWER_G003.txt").read_text(encoding="utf-8")

    assert "INSTALMENT AGREEMENT COMPLIANCE" in g001_stmt
    assert "VALID" in g001_stmt
    assert "VOID" in g003_stmt
    assert "Loan Ded(₹)" in g001_stmt
    assert "12000" in g001_stmt


def test_fifo_multi_date_partial_payments_accrues_incremental_interest():
    engine = FIFOAllocationEngine()
    # Nov 1 delivery -> Day 14 is Nov 15
    engine.register_delivery("W400", "G400", date(2026, 11, 1), Decimal("10000"))

    # Payment 1 on Nov 25 (10 delay days): interest = 10000 * 0.15 * 10 / 365 = 41
    allocs1 = engine.allocate_payment("P401", "G400", date(2026, 11, 25), Decimal("6000"))
    assert len(allocs1) == 1
    assert allocs1[0].interest_allocated == Decimal("41")
    assert allocs1[0].principal_allocated == Decimal("5959")

    # Payment 2 on Dec 5 (10 more delay days on remaining 4041 principal -> 17)
    allocs2 = engine.allocate_payment("P402", "G400", date(2026, 12, 5), Decimal("4058"))
    assert len(allocs2) == 1
    assert allocs2[0].interest_allocated == Decimal("17")
    assert allocs2[0].principal_allocated == Decimal("4041")
    assert allocs2[0].unallocated_remainder == Decimal("0")
    assert engine.grower_ledgers["G400"][0].is_fully_settled


def test_fifo_early_partial_payment_before_day_14_then_late_balance():
    engine = FIFOAllocationEngine()
    engine.register_delivery("W401", "G401", date(2026, 11, 1), Decimal("10000"))

    # Paid before Day 14 (Nov 10): 0 delay interest
    allocs1 = engine.allocate_payment("P403", "G401", date(2026, 11, 10), Decimal("6000"))
    assert allocs1[0].interest_allocated == Decimal("0")
    assert allocs1[0].principal_allocated == Decimal("6000")

    # Remaining 4000 paid on Nov 25 (10 delay days past Nov 15 -> 4000 * 0.15 * 10 / 365 = 16)
    allocs2 = engine.allocate_payment("P404", "G401", date(2026, 11, 25), Decimal("4016"))
    assert allocs2[0].interest_allocated == Decimal("16")
    assert allocs2[0].principal_allocated == Decimal("4000")
    assert engine.grower_ledgers["G401"][0].is_fully_settled


def test_crop_loan_recovery_manager_per_disbursement():
    manager = CropLoanRecoveryManager([
        LoanRecord(
            loan_id="L500",
            grower_id="G500",
            loan_amount=Decimal("10000"),
            outstanding_amount=Decimal("8000"),
        )
    ])

    e1 = manager.process_disbursement("P1", "G500", date(2026, 11, 10), Decimal("6000"))
    assert e1.loan_deducted == Decimal("3000")
    assert e1.net_cash_disbursed == Decimal("3000")
    assert e1.remaining_loan_balance == Decimal("5000")

    e2 = manager.process_disbursement("P2", "G500", date(2026, 11, 20), Decimal("6000"))
    assert e2.loan_deducted == Decimal("3000")
    assert e2.net_cash_disbursed == Decimal("3000")
    assert e2.remaining_loan_balance == Decimal("2000")

    e3 = manager.process_disbursement("P3", "G500", date(2026, 11, 30), Decimal("6000"))
    assert e3.loan_deducted == Decimal("2000")
    assert e3.net_cash_disbursed == Decimal("4000")
    assert e3.remaining_loan_balance == Decimal("0")
    assert manager.get_total_recovered("G500") == Decimal("8000")
    assert manager.get_remaining_balance("G500") == Decimal("0")


def test_reconciliation_30_day_deadline_and_historical_interest_immunity(tmp_path):
    from pathlib import Path
    from src.main import run_engine

    grower = Grower(
        grower_id="G600",
        grower_name="Meena Devi",
        plot_distance_km=Decimal("10.0"),
        harvesting_mode="self",
    )
    delivery = WeighedDelivery(
        weighment_id="W600",
        grower_id="G600",
        gross_weight_kg=Decimal("11000"),
        tare_weight_kg=Decimal("1000"),
        trash_reduction_pct=Decimal("1.0"),
        staling_reduction_pct=Decimal("0.0"),
        net_weight_kg=Decimal("9900"),
        billable_weight_kg=Decimal("9900"),
        billable_tonnes=Decimal("9.900"),
    )
    interim_pricing = price_delivery(delivery, grower, Decimal("10.25"))

    engine = FIFOAllocationEngine()
    engine.register_delivery("W600", "G600", date(2026, 11, 1), interim_pricing.net_cane_amount)
    # Late payment on Nov 25 -> accrues historical delay interest
    engine.allocate_payment("P600", "G600", date(2026, 11, 25), Decimal("10000"))
    ledger = engine.grower_ledgers["G600"][0]
    hist_interest_before = ledger.accrued_interest
    interim_due_before = ledger.total_outstanding
    assert hist_interest_before > Decimal("0")

    close_date = date(2026, 11, 30)
    summary = reconcile_season_end(
        [delivery],
        {"G600": grower},
        {"W600": interim_pricing},
        final_season_recovery=Decimal("9.50"),
        season_close_date=close_date,
        grower_ledgers_map=engine.grower_ledgers,
    )

    assert summary.season_close_date == date(2026, 11, 30)
    assert summary.settlement_deadline_date == date(2026, 12, 30)

    g_recon = summary.grower_summaries["G600"]
    assert g_recon.settlement_type == "CLAWBACK"
    assert g_recon.adjustment_amount < Decimal("0")
    assert g_recon.historical_interest_accrued == hist_interest_before
    assert ledger.accrued_interest == hist_interest_before
    assert g_recon.final_reconciled_balance == interim_due_before + g_recon.adjustment_amount

    # End-to-end check on project sample data
    run_engine(
        growers_file=Path("data/growers.csv"),
        weighments_file=Path("data/weighments.csv"),
        recovery_file=Path("data/recovery.csv"),
        payments_file=Path("data/payments.csv"),
        loans_file=Path("data/loans.csv"),
        final_season_recovery=Decimal("10.35"),
        out_dir=tmp_path,
    )
    arrears_text = (tmp_path / "ARREARS_SUMMARY.txt").read_text(encoding="utf-8")
    g001_text = (tmp_path / "STATEMENT_GROWER_G001.txt").read_text(encoding="utf-8")
    assert "Settlement Deadline (30 Days): 2026-12-19" in arrears_text
    assert "GROWER-WISE RECONCILED BALANCES" in arrears_text
    assert "SEASON-END TRUE-UP / CLAWBACK RECONCILIATION" in g001_text
    assert "FINAL RECONCILED BALANCE" in g001_text
