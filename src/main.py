import argparse
import sys
from decimal import Decimal
from pathlib import Path
from typing import Dict, List

from src.parsing.parser import (
    parse_growers_csv,
    parse_weighments_csv,
    parse_recovery_csv,
    parse_payments_csv,
    parse_loans_csv,
)
from src.weighment.weighment_eval import evaluate_weighment
from src.pricing.pricing import price_delivery
from src.accounting.allocation import FIFOAllocationEngine, PaymentAllocationRecord
from src.accounting.loans import deduct_crop_loan
from src.accounting.reconciliation import reconcile_season_end
from src.reporting.bills import export_fortnightly_cane_bill
from src.reporting.statements import export_grower_statement
from src.reporting.arrears import export_arrears_summary


def run_engine(
    growers_file: Path,
    weighments_file: Path,
    recovery_file: Path,
    payments_file: Path,
    loans_file: Path,
    final_season_recovery: Decimal,
    out_dir: Path,
):
    print("=" * 70)
    print("PS-202: Sugarcane FRP Payment & Recovery-Linked Pricing Engine")
    print("=" * 70)

    # 1. Ingestion & Validation
    print("-> Ingesting input datasets...")
    growers = parse_growers_csv(growers_file)
    weighments = parse_weighments_csv(weighments_file)
    recoveries = parse_recovery_csv(recovery_file)
    payments = parse_payments_csv(payments_file)
    loans = parse_loans_csv(loans_file)

    growers_map = {g.grower_id: g for g in growers}
    loans_map = {l.grower_id: l for l in loans}
    recovery_map = {r.fortnight_id: r.recovery_percentage for r in recoveries}

    # Determine default interim recovery if not mapped
    default_interim_recovery = Decimal("10.25")
    if recoveries:
        default_interim_recovery = recoveries[0].recovery_percentage

    print(f"   Loaded: {len(growers)} growers, {len(weighments)} weighments, "
          f"{len(payments)} payments, {len(loans)} loans")

    # 2. Weighment Physics & FRP Pricing
    print("-> Processing weighments, deterioration penalties, and pricing...")
    deliveries = []
    interim_pricing_map = {}
    deliveries_by_fortnight: Dict[str, List] = {}

    for slip in weighments:
        grower = growers_map.get(slip.grower_id)
        if not grower:
            print(f"Warning: Grower {slip.grower_id} for weighment {slip.weighment_id} not found!")
            continue

        delivery = evaluate_weighment(slip, grower)
        deliveries.append(delivery)

        # Fortnight grouping by delivery date
        # E.g. day 1-15 -> FN_01, day 16-end -> FN_02
        day = slip.delivery_timestamp.day
        fn_id = f"FN_{slip.delivery_timestamp.month:02d}_{'1' if day <= 15 else '2'}"
        rec_pct = recovery_map.get(fn_id, default_interim_recovery)

        pricing = price_delivery(delivery, grower, rec_pct)
        interim_pricing_map[delivery.weighment_id] = pricing

        if fn_id not in deliveries_by_fortnight:
            deliveries_by_fortnight[fn_id] = []
        deliveries_by_fortnight[fn_id].append(delivery)

    # 3. Financial Accounting & FIFO Allocation
    print("-> Executing financial accounting and FIFO payment allocation...")
    allocation_engine = FIFOAllocationEngine()

    # Map weighment delivery date
    weighment_date_map = {w.weighment_id: w.delivery_timestamp.date() for w in weighments}

    for d in deliveries:
        pricing = interim_pricing_map[d.weighment_id]
        d_date = weighment_date_map[d.weighment_id]
        allocation_engine.register_delivery(
            weighment_id=d.weighment_id,
            grower_id=d.grower_id,
            delivery_date=d_date,
            net_principal_due=pricing.net_cane_amount,
        )

    # Sort payments chronologically and allocate
    sorted_payments = sorted(payments, key=lambda p: p.payment_date)
    allocations_by_grower: Dict[str, List[PaymentAllocationRecord]] = {}

    for p in sorted_payments:
        allocs = allocation_engine.allocate_payment(
            payment_id=p.payment_id,
            grower_id=p.grower_id,
            payment_date=p.payment_date,
            payment_amount=p.amount,
        )
        if p.grower_id not in allocations_by_grower:
            allocations_by_grower[p.grower_id] = []
        allocations_by_grower[p.grower_id].extend(allocs)

    # 4. Crop Loan Recovery
    loan_deductions_map = {}
    for g in growers:
        loan = loans_map.get(g.grower_id)
        if loan:
            # Total net delivered
            total_net_g = sum(
                (interim_pricing_map[d.weighment_id].net_cane_amount for d in deliveries if d.grower_id == g.grower_id),
                Decimal("0")
            )
            deducted, remaining, _ = deduct_crop_loan(total_net_g, loan.outstanding_amount)
            loan_deductions_map[g.grower_id] = deducted

    # 5. End-of-Season True-Up & Clawback Reconciliation
    print(f"-> Reconciling season-end true-up/clawback at {final_season_recovery}% final recovery...")
    recon_summary = reconcile_season_end(
        deliveries=deliveries,
        growers_map=growers_map,
        interim_results_map=interim_pricing_map,
        final_season_recovery=final_season_recovery,
    )

    # 6. Generate Reports
    print(f"-> Generating output reports to {out_dir}...")
    out_dir.mkdir(parents=True, exist_ok=True)

    # A. Fortnightly Bills
    for fn_id, fn_deliveries in deliveries_by_fortnight.items():
        rec_pct = recovery_map.get(fn_id, default_interim_recovery)
        bill_file = export_fortnightly_cane_bill(
            fortnight_id=fn_id,
            deliveries=fn_deliveries,
            growers_map=growers_map,
            pricing_map=interim_pricing_map,
            recovery_pct=rec_pct,
            output_dir=out_dir,
        )
        print(f"   Generated: {bill_file.name}")

    # B. Individual Grower Statements
    for grower in growers:
        g_deliveries = [d for d in deliveries if d.grower_id == grower.grower_id]
        g_ledgers = allocation_engine.grower_ledgers.get(grower.grower_id, [])
        g_allocs = allocations_by_grower.get(grower.grower_id, [])
        g_payments = [p for p in payments if p.grower_id == grower.grower_id]
        g_loan = loans_map.get(grower.grower_id)
        loan_ded = loan_deductions_map.get(grower.grower_id, Decimal("0"))

        stmt_file = export_grower_statement(
            grower=grower,
            deliveries=g_deliveries,
            pricing_map=interim_pricing_map,
            ledgers=g_ledgers,
            allocations=g_allocs,
            payments=g_payments,
            loan=g_loan,
            loan_deducted=loan_ded,
            output_dir=out_dir,
        )
    print(f"   Generated: {len(growers)} Grower Payment Statements")

    # C. Arrears Summary Report
    arrears_file = export_arrears_summary(recon_summary, out_dir)
    print(f"   Generated: {arrears_file.name}")

    print("=" * 70)
    print("SUCCESS: Engine run complete. All reports generated.")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="PS-202: Sugarcane FRP Payment and Recovery-Linked Pricing Engine"
    )
    parser.add_argument("--growers", type=Path, default=Path("data/growers.csv"), help="Path to growers.csv")
    parser.add_argument("--weighments", type=Path, default=Path("data/weighments.csv"), help="Path to weighments.csv")
    parser.add_argument("--recovery", type=Path, default=Path("data/recovery.csv"), help="Path to recovery.csv")
    parser.add_argument("--payments", type=Path, default=Path("data/payments.csv"), help="Path to payments.csv")
    parser.add_argument("--loans", type=Path, default=Path("data/loans.csv"), help="Path to loans.csv")
    parser.add_argument(
        "--season-recovery",
        type=Decimal,
        default=Decimal("10.35"),
        help="Final season sugar recovery percentage (e.g. 10.35)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("output/"),
        help="Directory to store generated reports",
    )

    args = parser.parse_args()

    run_engine(
        growers_file=args.growers,
        weighments_file=args.weighments,
        recovery_file=args.recovery,
        payments_file=args.payments,
        loans_file=args.loans,
        final_season_recovery=args.season_recovery,
        out_dir=args.out_dir,
    )


if __name__ == "__main__":
    main()
