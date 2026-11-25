
"""
PS-202: Sugarcane FRP Payment & Recovery-Linked Pricing Engine
CLI Driver
Developer: Tarun S
"""

import argparse
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from src.parsing.parser import (
    load_validated_csv,
    CSVValidationError,
)


def positive_recovery(value: str) -> Decimal:
    """Validate the season recovery percentage."""
    try:
        recovery = Decimal(value)
    except InvalidOperation as error:
        raise argparse.ArgumentTypeError(
            "Season recovery must be a valid number."
        ) from error

    if not recovery.is_finite() or not Decimal("0") <= recovery <= Decimal("100"):
        raise argparse.ArgumentTypeError(
            "Season recovery must be between 0 and 100."
        )

    return recovery


def build_parser() -> argparse.ArgumentParser:
    """Build the application command-line interface."""
    parser = argparse.ArgumentParser(
        description=(
            "Sugarcane FRP Payment and Recovery-Linked "
            "Pricing Engine"
        )
    )

    parser.add_argument(
        "--growers",
        required=True,
        help="Path to growers.csv",
    )

    parser.add_argument(
        "--weighments",
        required=True,
        help="Path to weighments.csv",
    )

    parser.add_argument(
        "--recovery",
        required=True,
        help="Path to recovery.csv",
    )

    parser.add_argument(
        "--payments",
        required=True,
        help="Path to payments.csv",
    )

    parser.add_argument(
        "--loans",
        required=True,
        help="Path to loans.csv",
    )

    parser.add_argument(
        "--season-recovery",
        required=True,
        type=positive_recovery,
        help="Final season recovery percentage",
    )

    parser.add_argument(
        "--out-dir",
        default="output",
        help="Directory for generated reports",
    )

    return parser


def validate_input_files(args) -> dict:
    """
    Read all five input CSV files.

    Exact business-specific column validation and
    model conversion will be added after confirming
    the supplied CSV schemas.
    """
    input_paths = {
        "growers": args.growers,
        "weighments": args.weighments,
        "recovery": args.recovery,
        "payments": args.payments,
        "loans": args.loans,
    }

    datasets = {}

    for name, path in input_paths.items():
        print(f"Reading {name}: {path}")

        records = load_validated_csv(
            file_path=path,
            required_columns=[],
        )

        datasets[name] = records

        print(f"  Loaded {len(records)} records")

    return datasets


def main() -> int:
    """Application entry point."""
    parser = build_parser()
    args = parser.parse_args()

    try:
        print("=" * 65)
        print(" SUGARCANE FRP PAYMENT & RECOVERY-LINKED PRICING ENGINE")
        print("=" * 65)

        datasets = validate_input_files(args)

        output_dir = Path(args.out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        print("\nInput validation completed.")
        print(f"Season recovery: {args.season_recovery}%")
        print(f"Output directory: {output_dir.resolve()}")

        print("\nLoaded dataset summary:")
        for name, records in datasets.items():
            print(f"  {name}: {len(records)} records")

        print("\nNOTE:")
        print(
            "Pricing, accounting and final report generation "
            "will run after their module interfaces and CSV "
            "schemas are integrated."
        )

        return 0

    except (FileNotFoundError, CSVValidationError, ValueError) as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
