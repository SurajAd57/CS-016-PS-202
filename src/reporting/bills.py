"""
Reporting Engine - Cane Bills and Payment Statements
Project: CS-016-PS-202
"""

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Dict, List, Union

from src.models.grower import Grower
from src.models.payment import PaymentRecord
from src.models.pricing_result import PricingResult
from src.models.recovery import RecoveryRecord
from src.models.weighed_delivery import WeighedDelivery


OUTPUT_DIR = Path("output")


def format_money(amount: Decimal) -> str:
    """Format an amount to two decimal places."""
    rounded = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"Rs. {rounded:,.2f}"


def generate_fortnightly_cane_bill(
    grower: Grower,
    deliveries: list[WeighedDelivery],
    pricing_results: list[PricingResult],
    recovery_record: RecoveryRecord,
    fortnight_id: str,
    output_dir: str | Path = OUTPUT_DIR,
) -> Path:
    """Generate a fortnightly cane bill for one grower."""
    if not fortnight_id.strip():
        raise ValueError("Fortnight ID cannot be empty.")

    if any(d.grower_id != grower.grower_id for d in deliveries):
        raise ValueError("Delivery belongs to a different grower.")

    if any(p.grower_id != grower.grower_id for p in pricing_results):
        raise ValueError("Pricing result belongs to a different grower.")

    pricing_by_id = {}
    for result in pricing_results:
        if result.weighment_id in pricing_by_id:
            raise ValueError(f"Duplicate pricing result: {result.weighment_id}")
        pricing_by_id[result.weighment_id] = result

    delivery_ids = {d.weighment_id for d in deliveries}
    if len(delivery_ids) != len(deliveries):
        raise ValueError("Duplicate weighment delivery found.")

    missing = delivery_ids - pricing_by_id.keys()
    if missing:
        raise ValueError(f"Missing pricing results for weighments: {sorted(missing)}")

    total_weight = sum((d.billable_weight_kg for d in deliveries), Decimal("0"))
    total_tonnes = sum((d.billable_tonnes for d in deliveries), Decimal("0"))
    total_gross = sum(
        (pricing_by_id[d.weighment_id].gross_cane_amount for d in deliveries),
        Decimal("0"),
    )
    total_deductions = sum(
        (pricing_by_id[d.weighment_id].total_deductions for d in deliveries),
        Decimal("0"),
    )
    total_net = sum(
        (pricing_by_id[d.weighment_id].net_cane_amount for d in deliveries),
        Decimal("0"),
    )

    lines = [
        "=" * 65,
        "             FORTNIGHTLY SUGARCANE BILL",
        "=" * 65,
        f"Grower ID       : {grower.grower_id}",
        f"Grower Name     : {grower.grower_name}",
        f"Fortnight       : {fortnight_id}",
        f"Season Year     : {recovery_record.season_year}",
        f"Recovery Rate   : {recovery_record.recovery_percentage}%",
        f"Final Recovery  : {recovery_record.is_final_recovery}",
        "-" * 65,
        f"{'Weighment ID':<16}{'Weight (kg)':>15}"
        f"{'Tonnes':>12}{'Net Amount':>20}",
        "-" * 65,
    ]

    for delivery in deliveries:
        pricing = pricing_by_id[delivery.weighment_id]
        lines.append(
            f"{delivery.weighment_id:<16}"
            f"{delivery.billable_weight_kg:>15,.2f}"
            f"{delivery.billable_tonnes:>12,.3f}"
            f"{format_money(pricing.net_cane_amount):>20}"
        )

    lines.extend([
        "-" * 65,
        f"Total Billable Weight : {total_weight:,.2f} kg",
        f"Total Billable Tonnes : {total_tonnes:,.3f}",
        f"Gross Cane Amount     : {format_money(total_gross)}",
        f"Total Deductions      : {format_money(total_deductions)}",
        f"Net Cane Amount       : {format_money(total_net)}",
        "=" * 65,
        "                 END OF CANE BILL",
        "=" * 65,
    ])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    file_path = folder / f"CANE_BILL_FN_{fortnight_id}_{grower.grower_id}.txt"
    file_path.write_text("\n".join(lines), encoding="utf-8")
    return file_path


def generate_grower_payment_statement(
    grower: Grower,
    pricing_results: list[PricingResult],
    payments: list[PaymentRecord],
    output_dir: str | Path = OUTPUT_DIR,
) -> Path:
    """Generate a provisional grower payment statement."""
    if any(p.grower_id != grower.grower_id for p in pricing_results):
        raise ValueError("Pricing result belongs to a different grower.")

    if any(p.grower_id != grower.grower_id for p in payments):
        raise ValueError("Payment belongs to a different grower.")

    if any(p.amount < 0 for p in payments):
        raise ValueError("Payment amount cannot be negative.")

    total_cane_amount = sum(
        (p.net_cane_amount for p in pricing_results), Decimal("0")
    )
    total_payments = sum((p.amount for p in payments), Decimal("0"))
    balance = total_cane_amount - total_payments

    lines = [
        "=" * 60,
        "             GROWER PAYMENT STATEMENT",
        "=" * 60,
        f"Grower ID   : {grower.grower_id}",
        f"Grower Name : {grower.grower_name}",
        "-" * 60,
        "CANE PAYMENT DETAILS",
        "-" * 60,
        f"{'Weighment ID':<22}{'Net Cane Amount':>25}",
    ]

    for result in pricing_results:
        lines.append(
            f"{result.weighment_id:<22}"
            f"{format_money(result.net_cane_amount):>25}"
        )

    lines.extend([
        "-" * 60,
        f"Total Cane Amount : {format_money(total_cane_amount)}",
        "",
        "PAYMENT HISTORY",
        "-" * 60,
        f"{'Payment ID':<18}{'Payment Date':<22}{'Amount':>18}",
    ])

    for payment in sorted(payments, key=lambda p: p.payment_date):
        lines.append(
            f"{payment.payment_id:<18}"
            f"{payment.payment_date.strftime('%d-%m-%Y'):<22}"
            f"{format_money(payment.amount):>18}"
        )

    lines.extend([
        "-" * 60,
        f"Total Payments : {format_money(total_payments)}",
        f"Statement Balance : {format_money(balance)}",
        "",
        (
            "Status : OUTSTANDING"
            if balance > 0
            else "Status : CREDIT"
            if balance < 0
            else "Status : SETTLED"
        ),
        "",
        "Note: This is a simple statement balance.",
        "Final accounting balances are subject to",
        "accounting allocation and reconciliation.",
        "=" * 60,
        "              END OF STATEMENT",
        "=" * 60,
    ])

    folder = Path(output_dir)
    folder.mkdir(parents=True, exist_ok=True)
    file_path = folder / f"STATEMENT_GROWER_{grower.grower_id}.txt"
    file_path.write_text("\n".join(lines), encoding="utf-8")
    return file_path


def export_fortnightly_cane_bill(
    fortnight_id: str,
    deliveries: List[WeighedDelivery],
    growers_map: Dict[str, Grower],
    pricing_map: Dict[str, PricingResult],
    recovery_pct: Decimal,
    output_dir: Union[str, Path],
) -> Path:
    """Generate consolidated fortnightly cane bill across all deliveries in a fortnight."""
    out_path = Path(output_dir) / f"CANE_BILL_FN_{fortnight_id}.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total_tonnes = Decimal("0")
    total_gross = Decimal("0")
    total_harvest = Decimal("0")
    total_transport = Decimal("0")
    total_cess = Decimal("0")
    total_net = Decimal("0")

    lines = [
        "=" * 110,
        "SUGAR MILL CANE ACCOUNTS DEPARTMENT — FORTNIGHTLY CANE BILL",
        f"Fortnight: {fortnight_id} | Recovery Applied: {recovery_pct:.2f}% | FRP Floor: ₹3,290.50/t",
        "=" * 110,
        (
            f"{'Weighment ID':<13} {'Grower ID':<10} {'Grower Name':<20} {'Tonnes':>8} {'FRP/t':>9} "
            f"{'Gross (₹)':>11} {'Hrv (₹)':>8} {'Trn (₹)':>8} {'Cess (₹)':>8} {'Net (₹)':>11}"
        ),
        "-" * 110,
    ]

    for delivery in deliveries:
        pricing = pricing_map.get(delivery.weighment_id)
        grower = growers_map.get(delivery.grower_id)
        if not pricing or not grower:
            continue

        tonnes = delivery.billable_tonnes
        gross = pricing.gross_cane_amount
        hrv = (tonnes * pricing.harvesting_deduction_per_tonne).quantize(Decimal("1"))
        trn = (tonnes * pricing.transport_deduction_per_tonne).quantize(Decimal("1"))
        cess = (
            tonnes * (pricing.cane_development_fund_per_tonne + pricing.society_share_per_tonne)
        ).quantize(Decimal("1"))
        net = pricing.net_cane_amount

        total_tonnes += tonnes
        total_gross += gross
        total_harvest += hrv
        total_transport += trn
        total_cess += cess
        total_net += net

        grower_name_trunc = grower.grower_name[:19]
        lines.append(
            f"{delivery.weighment_id:<13} {grower.grower_id:<10} {grower_name_trunc:<20} "
            f"{tonnes:>8.3f} {pricing.frp_rate_per_tonne:>9.2f} {gross:>11} {hrv:>8} {trn:>8} {cess:>8} {net:>11}"
        )

    lines.extend([
        "-" * 110,
        (
            f"{'TOTALS':<45} {total_tonnes:>8.3f} {'-':>9} "
            f"{total_gross:>11} {total_harvest:>8} {total_transport:>8} {total_cess:>8} {total_net:>11}"
        ),
        "=" * 110,
    ])

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path
