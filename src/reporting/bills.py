from decimal import Decimal
from pathlib import Path
from typing import List, Dict, Union

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.models.pricing_result import PricingResult


def export_fortnightly_cane_bill(
    fortnight_id: str,
    deliveries: List[WeighedDelivery],
    growers_map: Dict[str, Grower],
    pricing_map: Dict[str, PricingResult],
    recovery_pct: Decimal,
    output_dir: Union[str, Path],
) -> Path:
    out_path = Path(output_dir) / f"CANE_BILL_FN_{fortnight_id}.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total_tonnes = Decimal("0")
    total_gross = Decimal("0")
    total_harvest = Decimal("0")
    total_transport = Decimal("0")
    total_cess = Decimal("0")
    total_net = Decimal("0")

    lines = []
    lines.append("=" * 110)
    lines.append(f"SUGAR MILL CANE ACCOUNTS DEPARTMENT — FORTNIGHTLY CANE BILL")
    lines.append(f"Fortnight: {fortnight_id} | Recovery Applied: {recovery_pct:.2f}% | FRP Floor: ₹3,290.50/t")
    lines.append("=" * 110)
    lines.append(
        f"{'Weighment ID':<13} {'Grower ID':<10} {'Grower Name':<20} {'Tonnes':>8} {'FRP/t':>9} "
        f"{'Gross (₹)':>11} {'Hrv (₹)':>8} {'Trn (₹)':>8} {'Cess (₹)':>8} {'Net (₹)':>11}"
    )
    lines.append("-" * 110)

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

    lines.append("-" * 110)
    lines.append(
        f"{'TOTALS':<45} {total_tonnes:>8.3f} {'-':>9} "
        f"{total_gross:>11} {total_harvest:>8} {total_transport:>8} {total_cess:>8} {total_net:>11}"
    )
    lines.append("=" * 110)

    with open(out_path, mode="w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return out_path
