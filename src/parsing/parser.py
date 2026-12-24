
"""
CSV Ingestion and Validation Engine
Project: CS-016-PS-202

Combines generic CSV structural validation with domain model parsers.
"""

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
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
            lines = (line for line in file if line.strip())
            reader = csv.DictReader(lines)

            if not reader.fieldnames:
                raise CSVValidationError(
                    "CSV file is empty or has no header."
                )

            headers = [header.strip() for header in reader.fieldnames]

            if any(not header for header in headers):
                raise CSVValidationError(
                    "CSV contains a blank column name."
                )

            if len(headers) != len(set(headers)):
                raise CSVValidationError(
                    "CSV contains duplicate column names."
                )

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
        raise CSVValidationError(
            "CSV must use UTF-8 encoding."
        ) from error
    except csv.Error as error:
        raise CSVValidationError(
            f"Invalid CSV format: {error}"
        ) from error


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
    """Parse date/datetime strings supporting common formats."""

    value = dt_str.strip()

    formats = (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d-%m-%Y %H:%M:%S",
        "%d-%m-%Y",
    )

    for fmt in formats:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue

    return datetime.fromisoformat(value)


def _parse_decimal(
    raw: str,
    field_name: str,
    row_num: int,
    min_val: Optional[Decimal] = None,
    max_val: Optional[Decimal] = None,
) -> Decimal:
    """Parse and validate a decimal value."""

    try:
        value = Decimal(raw.strip())
    except (InvalidOperation, ValueError) as error:
        raise CSVValidationError(
            f"Invalid numeric value for '{field_name}' "
            f"in row {row_num}: {raw!r}."
        ) from error

    if not value.is_finite():
        raise CSVValidationError(
            f"Non-finite numeric value for '{field_name}' "
            f"in row {row_num}."
        )

    if min_val is not None and value < min_val:
        raise CSVValidationError(
            f"Value for '{field_name}' in row {row_num} "
            f"cannot be less than {min_val}."
        )

    if max_val is not None and value > max_val:
        raise CSVValidationError(
            f"Value for '{field_name}' in row {row_num} "
            f"cannot exceed {max_val}."
        )

    return value


def _parse_datetime_field(
    raw: str,
    field_name: str,
    row_num: int,
) -> datetime:
    """Parse a timestamp and convert errors into CSVValidationError."""

    try:
        return parse_datetime(raw)
    except (ValueError, TypeError) as error:
        raise CSVValidationError(
            f"Invalid date/timestamp for '{field_name}' "
            f"in row {row_num}: {raw!r}."
        ) from error


def _check_unique_id(
    seen: set[str],
    value: str,
    field_name: str,
    row_num: int,
) -> None:
    """Reject duplicate identifiers."""

    if value in seen:
        raise CSVValidationError(
            f"Duplicate {field_name} '{value}' in row {row_num}."
        )

    seen.add(value)


def parse_growers_csv(
    file_path: Union[str, Path],
) -> List[Grower]:
    """Parse and validate grower records."""

    records = load_validated_csv(
        file_path,
        required_columns=["grower_id"],
        required_fields=["grower_id"],
    )

    growers: List[Grower] = []
    seen_ids: set[str] = set()

    for row_num, row in enumerate(records, start=2):
        grower_id = row["grower_id"]

        _check_unique_id(
            seen_ids, grower_id, "grower_id", row_num
        )

        name = row.get("grower_name") or row.get("name", "")

        raw_distance = (
            row.get("plot_distance_km")
            or row.get("distance_km")
            or "0"
        )

        distance = _parse_decimal(
            raw_distance,
            "plot_distance_km",
            row_num,
            min_val=Decimal("0"),
        )

        harvest_mode = (
            row.get("harvesting_mode")
            or row.get("harvest_mode")
            or "self"
        )

        zone = row.get("zone", "Zone-1").strip() or "Zone-1"
        variety = row.get("variety", "Co-0238").strip() or "Co-0238"

        agreement_raw = str(
            row.get("has_instalment_agreement", "false")
        ).strip().lower()

        has_agreement = agreement_raw in ("true", "1", "yes")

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


def parse_weighments_csv(
    file_path: Union[str, Path],
) -> List[WeighmentSlip]:
    """Parse and validate weighment records."""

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
    seen_ids: set[str] = set()

    for row_num, row in enumerate(records, start=2):
        weighment_id = row["weighment_id"]

        _check_unique_id(
            seen_ids, weighment_id, "weighment_id", row_num
        )

        gross = _parse_decimal(
            row["gross_weight_kg"],
            "gross_weight_kg",
            row_num,
            min_val=Decimal("0"),
        )

        tare = _parse_decimal(
            row["tare_weight_kg"],
            "tare_weight_kg",
            row_num,
            min_val=Decimal("0"),
        )

        if tare > gross:
            raise CSVValidationError(
                f"Tare weight exceeds gross weight "
                f"in row {row_num} ({tare} > {gross})."
            )

        harvest_ts = _parse_datetime_field(
            row["harvest_timestamp"],
            "harvest_timestamp",
            row_num,
        )

        delivery_ts = _parse_datetime_field(
            row["delivery_timestamp"],
            "delivery_timestamp",
            row_num,
        )

        if delivery_ts < harvest_ts:
            raise CSVValidationError(
                f"Delivery timestamp is before harvest timestamp "
                f"in row {row_num}."
            )

        weighments.append(
            WeighmentSlip(
                weighment_id=weighment_id,
                grower_id=row["grower_id"],
                gross_weight_kg=gross,
                tare_weight_kg=tare,
                harvest_timestamp=harvest_ts,
                delivery_timestamp=delivery_ts,
            )
        )

    return weighments


def parse_recovery_csv(
    file_path: Union[str, Path],
) -> List[RecoveryRecord]:
    """Parse and validate recovery records."""

    records = load_validated_csv(
        file_path,
        required_columns=["fortnight_id", "recovery_percentage"],
        required_fields=["fortnight_id", "recovery_percentage"],
    )

    recoveries: List[RecoveryRecord] = []
    seen_ids: set[str] = set()

    for row_num, row in enumerate(records, start=2):
        fortnight_id = row["fortnight_id"]

        _check_unique_id(
            seen_ids, fortnight_id, "fortnight_id", row_num
        )

        raw_season = row.get("season_year") or "2026"

        try:
            season = int(raw_season)
        except ValueError as error:
            raise CSVValidationError(
                f"Invalid season_year in row {row_num}: {raw_season!r}."
            ) from error

        if season < 1:
            raise CSVValidationError(
                f"season_year must be positive in row {row_num}."
            )

        pct = _parse_decimal(
            row["recovery_percentage"],
            "recovery_percentage",
            row_num,
            min_val=Decimal("0"),
            max_val=Decimal("100"),
        )

        is_final_raw = str(
            row.get("is_final_recovery", "false")
        ).strip().lower()

        is_final = is_final_raw in ("true", "1", "yes")

        recoveries.append(
            RecoveryRecord(
                season_year=season,
                fortnight_id=fortnight_id,
                recovery_percentage=pct,
                is_final_recovery=is_final,
            )
        )

    return recoveries


def parse_payments_csv(
    file_path: Union[str, Path],
) -> List[PaymentRecord]:
    """Parse and validate payment records."""

    required = [
        "payment_id",
        "grower_id",
        "payment_date",
        "amount",
    ]

    records = load_validated_csv(
        file_path,
        required_columns=required,
        required_fields=required,
    )

    payments: List[PaymentRecord] = []
    seen_ids: set[str] = set()

    for row_num, row in enumerate(records, start=2):
        payment_id = row["payment_id"]

        _check_unique_id(
            seen_ids, payment_id, "payment_id", row_num
        )

        payment_date = _parse_datetime_field(
            row["payment_date"],
            "payment_date",
            row_num,
        )

        amount = _parse_decimal(
            row["amount"],
            "amount",
            row_num,
            min_val=Decimal("0"),
        )

        payments.append(
            PaymentRecord(
                payment_id=payment_id,
                grower_id=row["grower_id"],
                payment_date=payment_date,
                amount=amount,
            )
        )

    return payments


def parse_loans_csv(
    file_path: Union[str, Path],
) -> List[LoanRecord]:
    """Parse and validate crop loan records."""

    required = [
        "loan_id",
        "grower_id",
        "loan_amount",
        "outstanding_amount",
    ]

    records = load_validated_csv(
        file_path,
        required_columns=required,
        required_fields=required,
    )

    loans: List[LoanRecord] = []
    seen_ids: set[str] = set()

    for row_num, row in enumerate(records, start=2):
        loan_id = row["loan_id"]

        _check_unique_id(
            seen_ids, loan_id, "loan_id", row_num
        )

        loan_amount = _parse_decimal(
            row["loan_amount"],
            "loan_amount",
            row_num,
            min_val=Decimal("0"),
        )

        outstanding_amount = _parse_decimal(
            row["outstanding_amount"],
            "outstanding_amount",
            row_num,
            min_val=Decimal("0"),
        )

        loans.append(
            LoanRecord(
                loan_id=loan_id,
                grower_id=row["grower_id"],
                loan_amount=loan_amount,
                outstanding_amount=outstanding_amount,
            )
        )

    return loans
