
"""
PS-202: Sugarcane FRP Payment & Recovery-Linked Pricing Engine
CLI Driver
"""

import argparse
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, List

from src.accounting.allocation import FIFOAllocationEngine, PaymentAllocationRecord
from src.accounting.instalments import (
    InstalmentValidationResult,
    evaluate_delivery_instalment_compliance,
)
from src.accounting.loans import CropLoanRecoveryManager
from src.accounting.reconciliation import reconcile_season_end
from src.parsing.parser import (
    CSVValidationError,
    parse_growers_csv,
    parse_loans_csv,
    parse_payments_csv,
    parse_recovery_csv,
    parse_weighments_csv,
)
from src.pricing.pricing import price_delivery
from src.reporting.arrears import export_arrears_summary
from src.reporting.bills import export_fortnightly_cane_bill
from src.reporting.statements import export_grower_statement
from src.weighment.weighment_eval import evaluate_weighment


def positive_recovery(value: str) -> Decimal:
    """Validate the season recovery percentage."""
    try:
        recovery = Decimal(value)
    except InvalidOperation as error:
        raise argparse.ArgumentTypeError(
            "Season recovery must be a valid number."
        ) from error

    if (
        not recovery.is_finite()
        or not Decimal("0") <= recovery <= Decimal("100")
    ):
        raise argparse.ArgumentTypeError(
            "Season recovery must be between 0 and 100."
        )

    return recovery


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

    # 1. Ingestion and validation
    print("-> Ingesting input datasets...")

    growers = parse_growers_csv(growers_file)
    weighments = parse_weighments_csv(weighments_file)
    recoveries = parse_recovery_csv(recovery_file)
    payments = parse_payments_csv(payments_file)
    loans = parse_loans_csv(loans_file)

    growers_map = {g.grower_id: g for g in growers}
    loans_map = {l.grower_id: l for l in loans}
    recovery_map = {
        r.fortnight_id: r.recovery_percentage for r in recoveries
    }

    default_interim_recovery = Decimal("10.25")

    if recoveries:
        default_interim_recovery = recoveries[0].recovery_percentage

    print(
        f"   Loaded: {len(growers)} growers, "
        f"{len(weighments)} weighments, "
        f"{len(payments)} payments, {len(loans)} loans"
    )

    # 2. Weighment physics and FRP pricing
    print("-> Processing weighments, deterioration penalties, and pricing...")

    deliveries = []
    interim_pricing_map = {}
    deliveries_by_fortnight: Dict[str, List] = {}

    for slip in weighments:
        grower = growers_map.get(slip.grower_id)

        if not grower:
            print(
                f"Warning: Grower {slip.grower_id} for "
                f"weighment {slip.weighment_id} not found!"
            )
            continue

        delivery = evaluate_weighment(slip, grower)
        deliveries.append(delivery)

        day = slip.delivery_timestamp.day
        fn_id = (
            f"FN_{slip.delivery_timestamp.month:02d}_"
            f"{'1' if day <= 15 else '2'}"
        )

        rec_pct = recovery_map.get(fn_id, default_interim_recovery)
        pricing = price_delivery(delivery, grower, rec_pct)

        interim_pricing_map[delivery.weighment_id] = pricing
        deliveries_by_fortnight.setdefault(fn_id, []).append(delivery)

    # 3. Financial accounting and FIFO allocation
    print("-> Executing financial accounting and FIFO payment allocation...")

    allocation_engine = FIFOAllocationEngine()

    weighment_date_map = {
        w.weighment_id: w.delivery_timestamp.date()
        for w in weighments
    }

    for delivery in deliveries:
        pricing = interim_pricing_map[delivery.weighment_id]
        delivery_date = weighment_date_map[delivery.weighment_id]

        allocation_engine.register_delivery(
            weighment_id=delivery.weighment_id,
            grower_id=delivery.grower_id,
            delivery_date=delivery_date,
            net_principal_due=pricing.net_cane_amount,
        )

    sorted_payments = sorted(payments, key=lambda p: p.payment_date)

    allocations_by_grower: Dict[
        str, List[PaymentAllocationRecord]
    ] = {}

    for payment in sorted_payments:
        allocations = allocation_engine.allocate_payment(
            payment_id=payment.payment_id,
            grower_id=payment.grower_id,
            payment_date=payment.payment_date,
            payment_amount=payment.amount,
        )

        allocations_by_grower.setdefault(
            payment.grower_id, []
        ).extend(allocations)

    # 3b. Instalment agreement compliance validation
    instalment_validations_by_grower: Dict[
        str, List[InstalmentValidationResult]
    ] = {}

    void_count = 0

    for grower in growers:
        grower_ledgers = allocation_engine.grower_ledgers.get(
            grower.grower_id, []
        )
        grower_allocations = allocations_by_grower.get(
            grower.grower_id, []
        )

        validations = []

        for ledger in grower_ledgers:
            result = evaluate_delivery_instalment_compliance(
                weighment_id=ledger.weighment_id,
                grower_id=grower.grower_id,
                delivery_date=ledger.delivery_date,
                net_billable_amount=ledger.net_principal_due,
                has_agreement=grower.has_instalment_agreement,
                allocations=grower_allocations,
            )

            validations.append(result)

            if result.status == "VOID":
                void_count += 1

        instalment_validations_by_grower[grower.grower_id] = validations

    if void_count:
        print(
            f"   Instalment compliance: {void_count} delivery agreement(s) "
            "flagged VOID (BR-09)"
        )

    # 4. Crop loan recovery
    loan_manager = CropLoanRecoveryManager(loans)

    for payment in sorted_payments:
        loan_manager.process_disbursement(
            payment_id=payment.payment_id,
            grower_id=payment.grower_id,
            payment_date=payment.payment_date,
            disbursement_amount=payment.amount,
        )

    # 5. End-of-season true-up and clawback reconciliation
    season_close_date = (
        max(weighment_date_map.values())
        if weighment_date_map
        else None
    )

    print(
        f"-> Reconciling season-end true-up/clawback at "
        f"{final_season_recovery}% final recovery..."
    )

    recon_summary = reconcile_season_end(
        deliveries=deliveries,
        growers_map=growers_map,
        interim_results_map=interim_pricing_map,
        final_season_recovery=final_season_recovery,
        season_close_date=season_close_date,
        grower_ledgers_map=allocation_engine.grower_ledgers,
    )

    if recon_summary.settlement_deadline_date:
        print(
            f"   Season close: {recon_summary.season_close_date} | "
            f"Settlement deadline (30 days): "
            f"{recon_summary.settlement_deadline_date}"
        )

    # 6. Generate reports
    print(f"-> Generating output reports to {out_dir}...")
    out_dir.mkdir(parents=True, exist_ok=True)

    for fn_id, fn_deliveries in deliveries_by_fortnight.items():
        recovery_pct = recovery_map.get(
            fn_id, default_interim_recovery
        )

        bill_file = export_fortnightly_cane_bill(
            fortnight_id=fn_id,
            deliveries=fn_deliveries,
            growers_map=growers_map,
            pricing_map=interim_pricing_map,
            recovery_pct=recovery_pct,
            output_dir=out_dir,
        )

        print(f"   Generated: {bill_file.name}")

    for grower in growers:
        grower_deliveries = [
            d for d in deliveries
            if d.grower_id == grower.grower_id
        ]

        grower_ledgers = allocation_engine.grower_ledgers.get(
            grower.grower_id, []
        )
        grower_allocations = allocations_by_grower.get(
            grower.grower_id, []
        )
        grower_payments = [
            p for p in payments
            if p.grower_id == grower.grower_id
        ]

        grower_loan = loans_map.get(grower.grower_id)
        loan_deducted = loan_manager.get_total_recovered(
            grower.grower_id
        )

        loan_entries = loan_manager.recovery_history.get(
            grower.grower_id, []
        )

        instalments = instalment_validations_by_grower.get(
            grower.grower_id, []
        )

        reconciliation = recon_summary.grower_summaries.get(
            grower.grower_id
        )

        export_grower_statement(
            grower=grower,
            deliveries=grower_deliveries,
            pricing_map=interim_pricing_map,
            ledgers=grower_ledgers,
            allocations=grower_allocations,
            payments=grower_payments,
            loan=grower_loan,
            loan_deducted=loan_deducted,
            output_dir=out_dir,
            instalment_validations=instalments,
            loan_recovery_entries=loan_entries,
            reconciliation=reconciliation,
            settlement_deadline=recon_summary.settlement_deadline_date,
        )

    print(f"   Generated: {len(growers)} Grower Payment Statements")

    arrears_file = export_arrears_summary(recon_summary, out_dir)
    print(f"   Generated: {arrears_file.name}")

    print("=" * 70)
    print("SUCCESS: Engine run complete. All reports generated.")
    print("=" * 70)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "PS-202: Sugarcane FRP Payment and Recovery-Linked Pricing Engine"
        )
    )

    parser.add_argument(
        "--growers",
        type=Path,
        default=Path("data/growers.csv"),
    )
    parser.add_argument(
        "--weighments",
        type=Path,
        default=Path("data/weighments.csv"),
    )
    parser.add_argument(
        "--recovery",
        type=Path,
        default=Path("data/recovery.csv"),
    )
    parser.add_argument(
        "--payments",
        type=Path,
        default=Path("data/payments.csv"),
    )
    parser.add_argument(
        "--loans",
        type=Path,
        default=Path("data/loans.csv"),
    )
    parser.add_argument(
        "--season-recovery",
        type=positive_recovery,
        default=Decimal("10.35"),
        help="Final season sugar recovery percentage (e.g. 10.35)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("output/"),
        help="Directory to store generated reports",
    )

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        run_engine(
            growers_file=args.growers,
            weighments_file=args.weighments,
            recovery_file=args.recovery,
            payments_file=args.payments,
            loans_file=args.loans,
            final_season_recovery=args.season_recovery,
            out_dir=args.out_dir,
        )
        return 0

    except (FileNotFoundError, CSVValidationError, ValueError) as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
