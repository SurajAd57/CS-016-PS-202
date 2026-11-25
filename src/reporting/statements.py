from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Union

from src.accounting.allocation import DeliveryLedger, PaymentAllocationRecord
from src.accounting.instalments import InstalmentValidationResult
from src.accounting.loans import LoanRecoveryEntry
from src.accounting.reconciliation import GrowerReconciliationBalance
from src.models.grower import Grower
from src.models.loan import LoanRecord
from src.models.payment import PaymentRecord
from src.models.pricing_result import PricingResult
from src.models.weighed_delivery import WeighedDelivery


def export_grower_statement(
    grower: Grower,
    deliveries: List[WeighedDelivery],
    pricing_map: Dict[str, PricingResult],
    ledgers: List[DeliveryLedger],
    allocations: List[PaymentAllocationRecord],
    payments: List[PaymentRecord],
    loan: Union[LoanRecord, None],
    loan_deducted: Decimal,
    output_dir: Union[str, Path],
    instalment_validations: Optional[List[InstalmentValidationResult]] = None,
    loan_recovery_entries: Optional[List[LoanRecoveryEntry]] = None,
    reconciliation: Optional[GrowerReconciliationBalance] = None,
    settlement_deadline: Optional[date] = None,
) -> Path:
    out_path = Path(output_dir) / f"STATEMENT_GROWER_{grower.grower_id}.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    lines.append("=" * 95)
    lines.append(f"SUGAR MILL CANE ACCOUNTS — INDIVIDUAL GROWER PAYMENT STATEMENT")
    lines.append("=" * 95)
    lines.append(f"Grower ID       : {grower.grower_id}")
    lines.append(f"Grower Name     : {grower.grower_name}")
    lines.append(f"Zone & Variety  : {grower.zone} | {grower.variety}")
    lines.append(f"Plot Distance   : {grower.plot_distance_km} km")
    lines.append(f"Harvesting Mode : {grower.harvesting_mode}")
    lines.append(f"Instalment Agmt : {'Yes (Max 3, 60% by Day 14)' if grower.has_instalment_agreement else 'No'}")
    lines.append("-" * 95)

    # Section 1: Deliveries & Cane Value
    lines.append("1. CANE DELIVERIES & VALUATION")
    lines.append(
        f"{'Weighment ID':<13} {'Gross(kg)':>10} {'Tare(kg)':>9} {'Trash%':>7} {'Stale%':>7} "
        f"{'Tonnes':>8} {'Gross(₹)':>10} {'Deduct(₹)':>10} {'Net(₹)':>10}"
    )
    lines.append("-" * 95)

    total_tonnes = Decimal("0")
    total_net_principal = Decimal("0")
    for d in deliveries:
        p = pricing_map.get(d.weighment_id)
        if not p:
            continue
        total_tonnes += d.billable_tonnes
        total_net_principal += p.net_cane_amount
        lines.append(
            f"{d.weighment_id:<13} {d.gross_weight_kg:>10} {d.tare_weight_kg:>9} "
            f"{d.trash_reduction_pct:>7.1f} {d.staling_reduction_pct:>7.1f} "
            f"{d.billable_tonnes:>8.3f} {p.gross_cane_amount:>10} {p.total_deductions:>10} {p.net_cane_amount:>10}"
        )
    lines.append("-" * 95)
    lines.append(f"Total Cane Delivered: {total_tonnes:.3f} tonnes | Total Net Cane Value: ₹{total_net_principal}")
    lines.append("")

    # Section 2: Statutory 14-Day Deadline & Delay Interest Status
    lines.append("2. STATUTORY SETTLEMENT & DELAY INTEREST (BR-07: 15% p.a. simple after Day 14)")
    lines.append(
        f"{'Weighment ID':<13} {'Delivery Date':<13} {'Principal(₹)':>13} {'Interest Accrued(₹)':>20} {'Status':<15}"
    )
    lines.append("-" * 95)
    total_interest_accrued = Decimal("0")
    for ledger in ledgers:
        total_interest_accrued += ledger.accrued_interest
        status = "SETTLED" if ledger.is_fully_settled else "OUTSTANDING"
        lines.append(
            f"{ledger.weighment_id:<13} {str(ledger.delivery_date):<13} {ledger.net_principal_due:>13} "
            f"{ledger.accrued_interest:>20} {status:<15}"
        )
    lines.append("-" * 95)
    lines.append(f"Total Accrued Delay Interest: ₹{total_interest_accrued}")
    lines.append("")

    # Section 3: Cooperative Crop Loan Recovery
    lines.append("3. COOPERATIVE CROP LOAN STATUS (BR-06: 50% max recovery per disbursement)")
    if loan:
        remaining_loan = max(Decimal("0"), loan.outstanding_amount - loan_deducted)
        lines.append(f"Initial Loan Outstanding : ₹{loan.outstanding_amount}")
        lines.append(f"Loan Amount Recovered    : ₹{loan_deducted}")
        lines.append(f"Remaining Loan Balance   : ₹{remaining_loan}")
        if loan_recovery_entries:
            lines.append(
                f"{'Payment ID':<12} {'Date':<12} {'Gross(₹)':>12} {'Loan Ded(₹)':>13} {'Net Cash(₹)':>13} {'Rem Loan(₹)':>13}"
            )
            lines.append("-" * 95)
            for entry in loan_recovery_entries:
                lines.append(
                    f"{entry.payment_id:<12} {str(entry.payment_date):<12} {entry.gross_disbursement:>12} "
                    f"{entry.loan_deducted:>13} {entry.net_cash_disbursed:>13} {entry.remaining_loan_balance:>13}"
                )
    else:
        lines.append("No active crop loan on file.")
    lines.append("")

    # Section 4: FIFO Payment Allocations
    lines.append("4. FIFO PAYMENT ALLOCATION HISTORY (BR-08: Interest cleared before Principal)")
    lines.append(
        f"{'Payment ID':<12} {'Date':<12} {'Delivery Ref':<13} {'Interest Paid':>14} {'Principal Paid':>15}"
    )
    lines.append("-" * 95)
    total_paid = Decimal("0")
    for alloc in allocations:
        lines.append(
            f"{alloc.payment_id:<12} {str(alloc.payment_date):<12} {alloc.weighment_id:<13} "
            f"{alloc.interest_allocated:>14} {alloc.principal_allocated:>15}"
        )
        total_paid += alloc.interest_allocated + alloc.principal_allocated
    lines.append("-" * 95)
    lines.append(f"Total Payments Disbursed & Allocated: ₹{total_paid}")
    lines.append("")

    # Section 5: Instalment Agreement Compliance (BR-09)
    if instalment_validations:
        lines.append("5. INSTALMENT AGREEMENT COMPLIANCE (BR-09: Max 3 instalments, >=60% paid by Day 14)")
        lines.append(
            f"{'Weighment ID':<13} {'Inst#':>6} {'Day-14 Paid(₹)':>15} {'60% Req(₹)':>12} {'Status':<16} {'Details'}"
        )
        lines.append("-" * 95)
        for v in instalment_validations:
            lines.append(
                f"{v.weighment_id:<13} {v.instalment_count:>6} {v.amount_paid_by_day_14:>15} "
                f"{v.min_required_by_day_14:>12} {v.status:<16} {v.reason}"
            )
        lines.append("")

    # Section 6: Season-End Reconciliation (BR-02)
    if reconciliation is not None:
        lines.append("6. SEASON-END TRUE-UP / CLAWBACK RECONCILIATION (BR-02: 30-day settlement)")
        lines.append(f"Interim Net Cane Value         : ₹{reconciliation.interim_net_amount}")
        lines.append(f"Final Reconciled Cane Value    : ₹{reconciliation.final_net_amount}")
        adj_sign = "+" if reconciliation.adjustment_amount >= Decimal("0") else "-"
        lines.append(
            f"Season-End Adjustment ({reconciliation.settlement_type}) : "
            f"{adj_sign}₹{abs(reconciliation.adjustment_amount)}"
        )
        lines.append(
            f"Historical Delay Interest      : ₹{reconciliation.historical_interest_accrued} (preserved unchanged)"
        )
        if settlement_deadline is not None:
            lines.append(f"30-Day Settlement Deadline     : {settlement_deadline}")
        lines.append(f"Final Reconciled Balance Due   : ₹{reconciliation.final_reconciled_balance}")
        lines.append("")

    # Section 7: Current Balance
    outstanding_principal = sum((l.principal_outstanding for l in ledgers), Decimal("0"))
    outstanding_interest = sum((l.interest_outstanding for l in ledgers), Decimal("0"))
    total_balance_due = outstanding_principal + outstanding_interest

    lines.append("=" * 95)
    lines.append(
        f"NET BALANCE DUE TO GROWER : ₹{total_balance_due} "
        f"(Principal: ₹{outstanding_principal}, Interest: ₹{outstanding_interest})"
    )
    if reconciliation is not None:
        lines.append(f"FINAL RECONCILED BALANCE  : ₹{reconciliation.final_reconciled_balance}")
    lines.append("=" * 95)

    with open(out_path, mode="w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return out_path
