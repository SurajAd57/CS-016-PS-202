
"""
Season-End Arrears Reporting Engine
Project: CS-016-PS-202
Developer: Tarun S

Generates:
1. Grower-wise season-end statements
2. Total cane amount
3. Total payments received
4. Outstanding balances
5. Season-end financial summary

Note:
This is a provisional reporting calculation.
Final balances must be reconciled with the accounting
engine's FIFO allocation, interest and clawback results.
"""

from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP

from src.models.grower import Grower
from src.models.pricing_result import PricingResult
from src.models.payment import PaymentRecord


OUTPUT_DIR = Path("output")


def format_amount(amount: Decimal) -> str:
    """Format monetary amounts to two decimal places."""
    rounded = amount.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )
    return f"Rs. {rounded:,.2f}"


def generate_season_end_arrears_report(
    growers: list[Grower],
    pricing_results: list[PricingResult],
    payments: list[PaymentRecord],
    season_year: int,
    output_dir: str | Path = OUTPUT_DIR
) -> Path:
    """
    Generate a provisional season-end arrears report.

    Inputs must contain records belonging to the requested
    season. PaymentRecord does not contain a season identifier,
    so the caller must supply the correct season's payments.

    Outstanding = Net cane amount - Payments received.

    Positive balance means outstanding.
    Negative balance means excess payment / credit.

    Returns:
        Path of the generated report.
    """

    if season_year < 1:
        raise ValueError("Season year must be a positive year.")

    if any(p.amount < 0 for p in payments):
        raise ValueError("Payment amount cannot be negative.")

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

    cane_amounts = {
        grower_id: Decimal("0")
        for grower_id in grower_ids
    }

    payment_amounts = {
        grower_id: Decimal("0")
        for grower_id in grower_ids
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
        "-" * 85,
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
        "and applicable clawback adjustments.",
    ])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)

    file_path = folder / f"ARREARS_SUMMARY_{season_year}.txt"

    file_path.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    return file_path
