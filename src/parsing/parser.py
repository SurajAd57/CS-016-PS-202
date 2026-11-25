
"""
CSV Parsing and Validation Module
Project: CS-016-PS-202
Developer: Tarun S

Responsibilities:
- CSV file reading
- Header validation
- Empty value validation
- CSV row validation
- Data loading
"""

import csv
from pathlib import Path
from typing import Optional


class CSVValidationError(Exception):
    """Raised when CSV input validation fails."""
    pass


def read_csv(file_path: str) -> list[dict]:
    """
    Read a CSV file and return its records as dictionaries.

    Args:
        file_path: Path to the CSV file.

    Returns:
        List of dictionaries containing CSV records.
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")

    if not path.is_file():
        raise CSVValidationError("The supplied path is not a file.")

    if path.suffix.lower() != ".csv":
        raise CSVValidationError("Only CSV files are supported.")

    try:
        with path.open(
            mode="r",
            encoding="utf-8-sig",
            newline=""
        ) as file:
            reader = csv.DictReader(file)

            if not reader.fieldnames:
                raise CSVValidationError(
                    "CSV file is empty or has no header."
                )

            headers = [
                header.strip() if header else ""
                for header in reader.fieldnames
            ]

            if any(not header for header in headers):
                raise CSVValidationError(
                    "CSV contains an empty column name."
                )

            if len(headers) != len(set(headers)):
                raise CSVValidationError(
                    "CSV contains duplicate column names."
                )

            records = []

            for row_number, row in enumerate(reader, start=2):
                if None in row:
                    raise CSVValidationError(
                        f"Unexpected extra columns at row {row_number}."
                    )

                cleaned_row = {
                    key.strip(): (
                        value.strip() if value is not None else ""
                    )
                    for key, value in row.items()
                }

                # Ignore completely empty rows.
                if not any(cleaned_row.values()):
                    continue

                records.append(cleaned_row)

            return records

    except UnicodeDecodeError as error:
        raise CSVValidationError(
            "CSV file must use UTF-8 encoding."
        ) from error

    except csv.Error as error:
        raise CSVValidationError(
            f"Unable to parse CSV: {error}"
        ) from error


def validate_csv_columns(
    records: list[dict],
    required_columns: list[str]
) -> bool:
    """
    Validate whether required columns exist in the CSV.
    """
    if not records:
        raise CSVValidationError("CSV contains no data records.")

    actual_columns = set(records[0].keys())
    missing_columns = set(required_columns) - actual_columns

    if missing_columns:
        raise CSVValidationError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    return True


def validate_required_values(
    records: list[dict],
    required_fields: list[str]
) -> bool:
    """
    Validate that required fields are not empty.
    """
    for row_number, record in enumerate(records, start=2):
        for field in required_fields:
            if not record.get(field, "").strip():
                raise CSVValidationError(
                    f"Missing value for '{field}' at row {row_number}."
                )

    return True


def load_validated_csv(
    file_path: str,
    required_columns: list[str],
    required_fields: Optional[list[str]] = None
) -> list[dict]:
    """
    Read and validate a CSV file in one operation.
    """
    records = read_csv(file_path)

    validate_csv_columns(records, required_columns)

    if required_fields:
        validate_required_values(records, required_fields)

    return records
