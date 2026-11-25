"""
CSV Ingestion and Validation Engine
Combines generic CSV structural validation (Tarun S) with domain model parsers.
"""

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Sequence, Union

from src.models.grower import Grower
from src.models.loan import LoanRecord
from src.models.payment import PaymentRecord
from src.models.recovery import RecoveryRecord
from src.models.weighment import WeighmentSlip


class CSVValidationError(ValueError):
    """Raised when a CSV file fails validation."""


def read_csv(file_path: Union[str, Path]) -> List[dict[str, str]]:
    """Read a CSV file and return its rows as cleaned dictionaries."""
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if path.suffix.lower() != ".csv":
        raise CSVValidationError("Input file must have a .csv extension.")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            # Ignore blank lines before the header.
            lines = (line for line in file if line.strip())

            reader = csv.DictReader(lines)

            if not reader.fieldnames:
                raise CSVValidationError("CSV file is empty or has no header.")

            headers = [header.strip() for header in reader.fieldnames]

            if any(not header for header in headers):
                raise CSVValidationError("CSV contains a blank column name.")

            if len(headers) != len(set(headers)):
                raise CSVValidationError("CSV contains duplicate column names.")

            records: List[dict[str, str]] = []

            for row_number, row in enumerate(reader, start=2):
                if None in row:
                    raise CSVValidationError(
                        f"Extra values found in row {row_number}."
                    )

                cleaned = {
                    key.strip(): (value.strip() if value else "")
                    for key, value in row.items()
                }

                if not any(cleaned.values()):
                    continue

                records.append(cleaned)

            return records

    except UnicodeDecodeError as error:
        raise CSVValidationError("CSV must use UTF-8 encoding.") from error
    except csv.Error as error:
        raise CSVValidationError(f"Invalid CSV format: {error}") from error


def validate_csv_columns(
    records: Sequence[dict[str, str]],
    required_columns: Sequence[str],
) -> bool:
    """Check whether all required columns are present."""
    if not records:
        raise CSVValidationError("CSV contains no data records.")

    actual_columns = set(records[0].keys())
    missing = set(required_columns) - actual_columns

    if missing:
        raise CSVValidationError(
            f"Missing required columns: {', '.join(sorted(missing))}"
        )

    return True


def validate_required_values(
    records: Sequence[dict[str, str]],
    required_fields: Sequence[str],
) -> bool:
    """Check that required fields are not blank."""
    for row_number, record in enumerate(records, start=2):
        for field in required_fields:
            if not record.get(field, "").strip():
                raise CSVValidationError(
                    f"Missing value for '{field}' in row {row_number}."
                )

    return True


def load_validated_csv(
    file_path: Union[str, Path],
    required_columns: Sequence[str],
    required_fields: Optional[Sequence[str]] = None,
) -> List[dict[str, str]]:
    """Read and validate a CSV file."""
    records = read_csv(file_path)
    validate_csv_columns(records, required_columns)

    if required_fields:
        validate_required_values(records, required_fields)

    return records


def parse_datetime(dt_str: str) -> datetime:
    """Parses date/datetime strings supporting multiple common formats."""
    s = dt_str.strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y",
    ):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return datetime.fromisoformat(s)


def parse_growers_csv(file_path: Union[str, Path]) -> List[Grower]:
    records = load_validated_csv(
        file_path,
        required_columns=["grower_id"],
        required_fields=["grower_id"],
    )
    growers: List[Grower] = []
    for row in records:
        grower_id = row["grower_id"]
        name = row.get("grower_name") or row.get("name", "")
        distance = Decimal(row.get("plot_distance_km") or row.get("distance_km") or "0")
        harvest_mode = row.get("harvesting_mode") or row.get("harvest_mode") or "self"
        zone = row.get("zone", "Zone-1").strip() or "Zone-1"
        variety = row.get("variety", "Co-0238").strip() or "Co-0238"
        has_agreement_raw = str(row.get("has_instalment_agreement", "false")).strip().lower()
        has_agreement = has_agreement_raw in ("true", "1", "yes")

        growers.append(
            Grower(
                grower_id=grower_id,
                grower_name=name.strip(),
                plot_distance_km=distance,
                harvesting_mode=harvest_mode.strip(),
                zone=zone,
                variety=variety,
                has_instalment_agreement=has_agreement,
            )
        )
    return growers


def parse_weighments_csv(file_path: Union[str, Path]) -> List[WeighmentSlip]:
    required = [
        "weighment_id",
        "grower_id",
        "gross_weight_kg",
        "tare_weight_kg",
        "harvest_timestamp",
        "delivery_timestamp",
    ]
    records = load_validated_csv(
        file_path,
        required_columns=required,
        required_fields=required,
    )
    weighments: List[WeighmentSlip] = []
    for row in records:
        weighments.append(
            WeighmentSlip(
                weighment_id=row["weighment_id"],
                grower_id=row["grower_id"],
                gross_weight_kg=Decimal(row["gross_weight_kg"]),
                tare_weight_kg=Decimal(row["tare_weight_kg"]),
                harvest_timestamp=parse_datetime(row["harvest_timestamp"]),
                delivery_timestamp=parse_datetime(row["delivery_timestamp"]),
            )
        )
    return weighments


def parse_recovery_csv(file_path: Union[str, Path]) -> List[RecoveryRecord]:
    records = load_validated_csv(
        file_path,
        required_columns=["fortnight_id", "recovery_percentage"],
        required_fields=["fortnight_id", "recovery_percentage"],
    )
    recoveries: List[RecoveryRecord] = []
    for row in records:
        season = int(row.get("season_year") or 2026)
        is_final_raw = str(row.get("is_final_recovery", "false")).strip().lower()
        is_final = is_final_raw in ("true", "1", "yes")
        recoveries.append(
            RecoveryRecord(
                season_year=season,
                fortnight_id=row["fortnight_id"],
                recovery_percentage=Decimal(row["recovery_percentage"]),
                is_final_recovery=is_final,
            )
        )
    return recoveries


def parse_payments_csv(file_path: Union[str, Path]) -> List[PaymentRecord]:
    required = ["payment_id", "grower_id", "payment_date", "amount"]
    records = load_validated_csv(
        file_path,
        required_columns=required,
        required_fields=required,
    )
    payments: List[PaymentRecord] = []
    for row in records:
        payments.append(
            PaymentRecord(
                payment_id=row["payment_id"],
                grower_id=row["grower_id"],
                payment_date=parse_datetime(row["payment_date"]),
                amount=Decimal(row["amount"]),
            )
        )
    return payments


def parse_loans_csv(file_path: Union[str, Path]) -> List[LoanRecord]:
    required = ["loan_id", "grower_id", "loan_amount", "outstanding_amount"]
    records = load_validated_csv(
        file_path,
        required_columns=required,
        required_fields=required,
    )
    loans: List[LoanRecord] = []
    for row in records:
        loans.append(
            LoanRecord(
                loan_id=row["loan_id"],
                grower_id=row["grower_id"],
                loan_amount=Decimal(row["loan_amount"]),
                outstanding_amount=Decimal(row["outstanding_amount"]),
            )
        )
    return loans
