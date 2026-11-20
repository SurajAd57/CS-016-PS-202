from decimal import Decimal
from pathlib import Path
from typing import Union

from src.accounting.reconciliation import SeasonReconciliationSummary


def export_arrears_summary(
    summary: SeasonReconciliationSummary,
    output_dir: Union[str, Path],
) -> Path:
    out_path = Path(output_dir) / "ARREARS_SUMMARY.txt"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    lines.append("=" * 105)
    lines.append("SUGAR MILL CANE ACCOUNTS DEPARTMENT — SEASON-END ARREARS & CLAWBACK AUDIT SUMMARY")
    lines.append("BR-02: True-up/Clawback settled within 30 days of season close")
    lines.append("=" * 105)
    lines.append(
        f"{'Weighment ID':<14} {'Grower ID':<12} {'Interim Rec%':>13} {'Final Rec%':>11} "
        f"{'Interim Net(₹)':>15} {'Final Net(₹)':>13} {'Adjustment(₹)':>14} {'Type':<10}"
    )
    lines.append("-" * 105)

    for rec in summary.delivery_records:
        adj_type = "CLAWBACK" if rec.is_clawback else "TRUE-UP"
        sign_str = f"+₹{rec.adjustment_amount}" if rec.adjustment_amount >= Decimal("0") else f"-₹{abs(rec.adjustment_amount)}"
        lines.append(
            f"{rec.weighment_id:<14} {rec.grower_id:<12} {rec.interim_recovery:>12.2f}% {rec.final_recovery:>10.2f}% "
            f"{rec.interim_net_amount:>15} {rec.final_net_amount:>13} {sign_str:>14} {adj_type:<10}"
        )

    lines.append("-" * 105)
    lines.append("AUDIT RECONCILIATION SUMMARY:")
    lines.append(f"Total Deliveries Reconciled    : {summary.total_deliveries}")
    lines.append(f"Total Interim Billed Amount    : ₹{summary.total_interim_amount}")
    lines.append(f"Total Final Reconciled Amount  : ₹{summary.total_final_amount}")
    lines.append(f"Total Arrears Payable (Mill)   : ₹{summary.total_arrears_payable}")
    lines.append(f"Total Clawback Debit (Growers) : ₹{summary.total_clawback_receivable}")
    lines.append(f"Net Season Adjustment          : ₹{summary.net_adjustment}")
    lines.append("=" * 105)
    lines.append("NOTE: True-up arrears are payable within 30 days of season closure.")
    lines.append("Clawback adjustments do not retroactively alter historical delay interest already settled.")
    lines.append("=" * 105)

    with open(out_path, mode="w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    return out_path
