
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import List, Dict, Union

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.models.pricing_result import PricingResult
from src.models.payment import PaymentRecord
from src.models.recovery import RecoveryRecord


OUTPUT_DIR = Path("output")


# ============================================================
# COMMON MONEY FORMATTER
# ============================================================

def format_money(amount: Decimal) -> str:
    """Format monetary amounts to two decimal places."""

    rounded = amount.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    return f"{rounded:,.2f}"


# ============================================================
# TEAM IMPLEMENTATION: FORTNIGHTLY CANE BILL
# ============================================================

def export_fortnightly_cane_bill(
    fortnight_id: str,
    deliveries: List[WeighedDelivery],
    growers_map: Dict[str, Grower],
    pricing_map: Dict[str, PricingResult],
    recovery_pct: Decimal,
    output_dir: Union[str, Path],
) -> Path:
    """
    Generate a consolidated fortnightly cane bill.

    Uses the team's pricing and delivery models.
    """

    if not fortnight_id.strip():
        raise ValueError("Fortnight ID cannot be empty.")

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)

    out_path = folder / f"CANE_BILL_FN_{fortnight_id}.txt"

    total_tonnes = Decimal("0")
    total_gross = Decimal("0")
    total_harvest = Decimal("0")
    total_transport = Decimal("0")
    total_cess = Decimal("0")
    total_net = Decimal("0")

    lines = [
        "=" * 110,
        "SUGAR MILL CANE ACCOUNTS DEPARTMENT - FORTNIGHTLY CANE BILL",
        f"Fortnight: {fortnight_id} | Recovery Applied: {recovery_pct:.2f}%",
        "=" * 110,
        (
            f"{'Weighment ID':<13} {'Grower ID':<10} "
            f"{'Grower Name':<20} {'Tonnes':>8} {'FRP/t':>9} "
            f"{'Gross (Rs.)':>11} {'Hrv (Rs.)':>8} "
            f"{'Trn (Rs.)':>8} {'Cess (Rs.)':>8} {'Net (Rs.)':>11}"
        ),
        "-" * 110
    ]

    for delivery in deliveries:

        pricing = pricing_map.get(delivery.weighment_id)
        grower = growers_map.get(delivery.grower_id)

        if pricing is None:
            raise ValueError(
                f"Missing pricing result for {delivery.weighment_id}"
            )

        if grower is None:
            raise ValueError(
                f"Missing grower details for {delivery.grower_id}"
            )

        tonnes = delivery.billable_tonnes
        gross = pricing.gross_cane_amount

        hrv = (
            tonnes * pricing.harvesting_deduction_per_tonne
        ).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP
        )

        trn = (
            tonnes * pricing.transport_deduction_per_tonne
        ).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP
        )

        cess = (
            tonnes * (
                pricing.cane_development_fund_per_tonne
                + pricing.society_share_per_tonne
            )
        ).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP
        )

        net = pricing.net_cane_amount

        total_tonnes += tonnes
        total_gross += gross
        total_harvest += hrv
        total_transport += trn
        total_cess += cess
        total_net += net

        grower_name = grower.grower_name[:19]

        lines.append(
            f"{delivery.weighment_id:<13} "
            f"{grower.grower_id:<10} "
            f"{grower_name:<20} "
            f"{tonnes:>8.3f} "
            f"{pricing.frp_rate_per_tonne:>9.2f} "
            f"{gross:>11,.2f} "
            f"{hrv:>8,.0f} "
            f"{trn:>8,.0f} "
            f"{cess:>8,.0f} "
            f"{net:>11,.2f}"
        )

    lines.extend([
        "-" * 110,
        (
            f"{'TOTALS':<45} "
            f"{total_tonnes:>8.3f} {'-':>9} "
            f"{total_gross:>11,.2f} "
            f"{total_harvest:>8,.0f} "
            f"{total_transport:>8,.0f} "
            f"{total_cess:>8,.0f} "
            f"{total_net:>11,.2f}"
        ),
        "=" * 110
    ])

    out_path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8"
    )

    return out_path


# ============================================================
# BACKWARD-COMPATIBLE: INDIVIDUAL GROWER CANE BILL
# ============================================================

def generate_fortnightly_cane_bill(
    grower: Grower,
    deliveries: List[WeighedDelivery],
    pricing_results: List[PricingResult],
    recovery_record: RecoveryRecord,
    fortnight_id: str,
    output_dir: Union[str, Path] = OUTPUT_DIR
) -> Path:
    """
    Generate a fortnightly cane bill for an individual grower.
    """

    if not fortnight_id.strip():
        raise ValueError("Fortnight ID cannot be empty.")

    if any(
        d.grower_id != grower.grower_id
        for d in deliveries
    ):
        raise ValueError("Delivery belongs to another grower.")

    if any(
        p.grower_id != grower.grower_id
        for p in pricing_results
    ):
        raise ValueError("Pricing result belongs to another grower.")

    pricing_map = {
        p.weighment_id: p
        for p in pricing_results
    }

    if len(pricing_map) != len(pricing_results):
        raise ValueError("Duplicate pricing results found.")

    delivery_ids = {
        d.weighment_id for d in deliveries
    }

    if len(delivery_ids) != len(deliveries):
        raise ValueError("Duplicate deliveries found.")

    missing = delivery_ids - pricing_map.keys()

    if missing:
        raise ValueError(
            f"Missing pricing results: {sorted(missing)}"
        )

    total_weight = sum(
        (d.billable_weight_kg for d in deliveries),
        Decimal("0")
    )

    total_tonnes = sum(
        (d.billable_tonnes for d in deliveries),
        Decimal("0")
    )

    total_gross = sum(
        (
            pricing_map[d.weighment_id].gross_cane_amount
            for d in deliveries
        ),
        Decimal("0")
    )

    total_deductions = sum(
        (
            pricing_map[d.weighment_id].total_deductions
            for d in deliveries
        ),
        Decimal("0")
    )

    total_net = sum(
        (
            pricing_map[d.weighment_id].net_cane_amount
            for d in deliveries
        ),
        Decimal("0")
    )

    lines = [
        "=" * 70,
        "             FORTNIGHTLY SUGARCANE BILL",
        "=" * 70,
        f"Grower ID      : {grower.grower_id}",
        f"Grower Name    : {grower.grower_name}",
        f"Fortnight      : {fortnight_id}",
        f"Season Year    : {recovery_record.season_year}",
        f"Recovery Rate  : {recovery_record.recovery_percentage}%",
        f"Final Recovery : {recovery_record.is_final_recovery}",
        "-" * 70,
        (
            f"{'Weighment ID':<18}"
            f"{'Weight (kg)':>15}"
            f"{'Tonnes':>12}"
            f"{'Net Amount':>25}"
        ),
        "-" * 70
    ]

    for delivery in deliveries:

        pricing = pricing_map[delivery.weighment_id]

        lines.append(
            f"{delivery.weighment_id:<18}"
            f"{delivery.billable_weight_kg:>15,.2f}"
            f"{delivery.billable_tonnes:>12,.3f}"
            f"{format_money(pricing.net_cane_amount):>25}"
        )

    lines.extend([
        "-" * 70,
        f"Total Billable Weight : {total_weight:,.2f} kg",
        f"Total Billable Tonnes : {total_tonnes:,.3f}",
        f"Gross Cane Amount     : {format_money(total_gross)}",
        f"Total Deductions      : {format_money(total_deductions)}",
        f"Net Cane Amount       : {format_money(total_net)}",
        "=" * 70,
        "                 END OF CANE BILL",
        "=" * 70
    ])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)

    file_path = folder / (
        f"CANE_BILL_FN_{fortnight_id}_{grower.grower_id}.txt"
    )

    file_path.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    return file_path


# ============================================================
# GROWER PAYMENT STATEMENT
# ============================================================

def generate_grower_payment_statement(
    grower: Grower,
    pricing_results: List[PricingResult],
    payments: List[PaymentRecord],
    output_dir: Union[str, Path] = OUTPUT_DIR
) -> Path:
    """
    Generate an individual grower payment statement.

    Balance = Total net cane amount - Total payments.
    This is a provisional balance, not final FIFO accounting.
    """

    if any(
        p.grower_id != grower.grower_id
        for p in pricing_results
    ):
        raise ValueError(
            "Pricing result belongs to another grower."
        )

    if any(
        p.grower_id != grower.grower_id
        for p in payments
    ):
        raise ValueError(
            "Payment belongs to another grower."
        )

    if any(p.amount < 0 for p in payments):
        raise ValueError("Payment amount cannot be negative.")

    total_cane = sum(
        (p.net_cane_amount for p in pricing_results),
        Decimal("0")
    )

    total_payments = sum(
        (p.amount for p in payments),
        Decimal("0")
    )

    balance = total_cane - total_payments

    lines = [
        "=" * 65,
        "             GROWER PAYMENT STATEMENT",
        "=" * 65,
        f"Grower ID   : {grower.grower_id}",
        f"Grower Name : {grower.grower_name}",
        "-" * 65,
        "CANE PAYMENT DETAILS",
        "-" * 65,
        f"{'Weighment ID':<25}{'Net Cane Amount':>25}"
    ]

    for result in pricing_results:
        lines.append(
            f"{result.weighment_id:<25}"
            f"{format_money(result.net_cane_amount):>25}"
        )

    lines.extend([
        "-" * 65,
        f"Total Cane Amount : {format_money(total_cane)}",
        "",
        "PAYMENT HISTORY",
        "-" * 65,
        f"{'Payment ID':<18}{'Payment Date':<22}{'Amount':>20}"
    ])

    for payment in sorted(
        payments,
        key=lambda p: p.payment_date
    ):
        lines.append(
            f"{payment.payment_id:<18}"
            f"{payment.payment_date.strftime('%d-%m-%Y'):<22}"
            f"{format_money(payment.amount):>20}"
        )

    status = (
        "OUTSTANDING" if balance > 0
        else "CREDIT" if balance < 0
        else "SETTLED"
    )

    lines.extend([
        "-" * 65,
        f"Total Payments    : {format_money(total_payments)}",
        f"Statement Balance : {format_money(balance)}",
        "",
        f"Status : {status}",
        "",
        "Note: This is a provisional statement balance.",
        "Final balances are subject to accounting reconciliation.",
        "=" * 65,
        "              END OF STATEMENT",
        "=" * 65
    ])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)

    file_path = folder / (
        f"STATEMENT_GROWER_{grower.grower_id}.txt"
    )

    file_path.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    return file_path
