
"""
Season-End Arrears Reporting Engine
Project: CS-016-PS-202

Supports:
1. Provisional grower arrears reporting.
2. Final season reconciliation and clawback reporting.
"""

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Union

from src.accounting.reconciliation import SeasonReconciliationSummary
from src.models.grower import Grower
from src.models.payment import PaymentRecord
from src.models.pricing_result import PricingResult


OUTPUT_DIR = Path("output")


def format_amount(amount: Decimal) -> str:
    """Format monetary amounts to two decimal places."""
    rounded = amount.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )
    return f"{rounded:,.2f}"


def generate_season_end_arrears_report(
    growers: list[Grower],
    pricing_results: list[PricingResult],
    payments: list[PaymentRecord],
    season_year: int,
    output_dir: Union[str, Path] = OUTPUT_DIR,
) -> Path:
    """Generate a provisional season-end arrears report."""

    if season_year < 1:
        raise ValueError("Season year must be positive.")

    grower_ids = [g.grower_id for g in growers]

    if len(grower_ids) != len(set(grower_ids)):
        raise ValueError("Duplicate grower IDs found.")

    known_growers = set(grower_ids)

    for result in pricing_results:
        if result.grower_id not in known_growers:
            raise ValueError(
                f"Unknown grower in pricing result: {result.grower_id}"
            )
        if result.net_cane_amount < 0:
            raise ValueError("Net cane amount cannot be negative.")

    for payment in payments:
        if payment.grower_id not in known_growers:
            raise ValueError(
                f"Unknown grower in payment: {payment.grower_id}"
            )
        if payment.amount < 0:
            raise ValueError("Payment amount cannot be negative.")

    cane_amounts = {
        grower_id: Decimal("0") for grower_id in grower_ids
    }
    payment_amounts = {
        grower_id: Decimal("0") for grower_id in grower_ids
    }

    for result in pricing_results:
        cane_amounts[result.grower_id] += result.net_cane_amount

    for payment in payments:
        payment_amounts[payment.grower_id] += payment.amount

    lines = [
        "=" * 85,
        "                    SEASON-END ARREARS REPORT",
        "=" * 85,
        f"Season Year: {season_year}",
        "",
        f"{'Grower ID':<14}"
        f"{'Grower Name':<22}"
        f"{'Cane Amount':>16}"
        f"{'Payments':>16}"
        f"{'Balance':>17}",
        "-" * 85
    ]

    total_cane = Decimal("0")
    total_payments = Decimal("0")
    total_outstanding = Decimal("0")
    total_credit = Decimal("0")

    for grower in sorted(growers, key=lambda g: g.grower_id):
        cane_amount = cane_amounts[grower.grower_id]
        payment_amount = payment_amounts[grower.grower_id]
        balance = cane_amount - payment_amount

        total_cane += cane_amount
        total_payments += payment_amount

        if balance > 0:
            total_outstanding += balance
        elif balance < 0:
            total_credit += abs(balance)

        lines.append(
            f"{grower.grower_id:<14}"
            f"{grower.grower_name[:21]:<22}"
            f"{format_amount(cane_amount):>16}"
            f"{format_amount(payment_amount):>16}"
            f"{format_amount(balance):>17}"
        )

    lines.extend([
        "-" * 85,
        f"Total Cane Amount       : {format_amount(total_cane)}",
        f"Total Payments Received : {format_amount(total_payments)}",
        f"Total Outstanding       : {format_amount(total_outstanding)}",
        f"Total Grower Credits    : {format_amount(total_credit)}",
        "=" * 85,
        "                         END OF REPORT",
        "=" * 85,
        "",
        "IMPORTANT:",
        "This is a provisional season-end summary.",
        "Final balances must be reconciled with accounting records",
        "including FIFO allocation, delay interest, recoveries",
        "and applicable clawback adjustments."
    ])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)

    file_path = folder / "ARREARS_SUMMARY.txt"
    file_path.write_text("\n".join(lines), encoding="utf-8")

    return file_path


def export_arrears_summary(
    summary: SeasonReconciliationSummary,
    output_dir: Union[str, Path] = OUTPUT_DIR,
) -> Path:
    """Export reconciled season-end arrears and clawback audit summary."""

    out_path = Path(output_dir) / "ARREARS_SUMMARY.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "=" * 105,
        "SUGAR MILL CANE ACCOUNTS DEPARTMENT — SEASON-END ARREARS & CLAWBACK AUDIT SUMMARY",
        "BR-02: True-up/Clawback settled within 30 days of season close",
    ]

    if summary.season_close_date and summary.settlement_deadline_date:
        lines.append(
            f"Season Close Date: {summary.season_close_date} | "
            f"Settlement Deadline (30 Days): {summary.settlement_deadline_date}"
        )

    lines.extend([
        "=" * 105,
        (
            f"{'Weighment ID':<14} {'Grower ID':<12} "
            f"{'Interim Rec%':>13} {'Final Rec%':>11} "
            f"{'Interim Net(₹)':>15} {'Final Net(₹)':>13} "
            f"{'Adjustment(₹)':>14} {'Type':<10}"
        ),
        "-" * 105,
    ])

    for rec in summary.delivery_records:
        adj_type = "CLAWBACK" if rec.is_clawback else "TRUE-UP"

        sign_str = (
            f"+₹{rec.adjustment_amount}"
            if rec.adjustment_amount >= Decimal("0")
            else f"-₹{abs(rec.adjustment_amount)}"
        )

        lines.append(
            f"{rec.weighment_id:<14} {rec.grower_id:<12} "
            f"{rec.interim_recovery:>12.2f}% "
            f"{rec.final_recovery:>10.2f}% "
            f"{rec.interim_net_amount:>15} "
            f"{rec.final_net_amount:>13} "
            f"{sign_str:>14} {adj_type:<10}"
        )

    lines.extend([
        "-" * 105,
        "AUDIT RECONCILIATION SUMMARY:",
        f"Total Deliveries Reconciled    : {summary.total_deliveries}",
        f"Total Interim Billed Amount    : ₹{summary.total_interim_amount}",
        f"Total Final Reconciled Amount  : ₹{summary.total_final_amount}",
        f"Total Arrears Payable (Mill)   : ₹{summary.total_arrears_payable}",
        f"Total Clawback Debit (Growers) : ₹{summary.total_clawback_receivable}",
        f"Net Season Adjustment          : ₹{summary.net_adjustment}",
    ])

    if summary.grower_summaries:
        lines.extend([
            "-" * 105,
            "GROWER-WISE RECONCILED BALANCES (HISTORICAL DELAY INTEREST PRESERVED):",
            (
                f"{'Grower ID':<12} {'Interim Due(₹)':>15} "
                f"{'Adj(₹)':>12} {'Hist Int(₹)':>13} "
                f"{'Final Balance(₹)':>18} {'Type':<12}"
            ),
            "-" * 105,
        ])

        for g_id in sorted(summary.grower_summaries.keys()):
            gs = summary.grower_summaries[g_id]

            adj_str = (
                f"+₹{gs.adjustment_amount}"
                if gs.adjustment_amount >= Decimal("0")
                else f"-₹{abs(gs.adjustment_amount)}"
            )

            lines.append(
                f"{gs.grower_id:<12} "
                f"{gs.interim_balance_due:>15} "
                f"{adj_str:>12} "
                f"{gs.historical_interest_accrued:>13} "
                f"{gs.final_reconciled_balance:>18} "
                f"{gs.settlement_type:<12}"
            )

    lines.extend([
        "=" * 105,
        "NOTE: True-up arrears are payable within 30 days of season closure.",
        "Clawback adjustments do not retroactively alter historical delay interest already settled.",
        "=" * 105,
    ])

    out_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    return out_path
