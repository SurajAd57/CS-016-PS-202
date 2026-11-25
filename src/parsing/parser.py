
import csv
from pathlib import Path


class CSVValidationError(ValueError):
    """Raised when a CSV file fails validation."""


def read_csv(file_path):
    """Read a CSV file and return its rows as dictionaries."""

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

            records = []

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


def validate_csv_columns(records, required_columns):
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


def validate_required_values(records, required_fields):
    """Check that required fields are not blank."""

    for row_number, record in enumerate(records, start=2):
        for field in required_fields:
            if not record.get(field, "").strip():
                raise CSVValidationError(
                    f"Missing value for '{field}' in row {row_number}."
                )

    return True


def load_validated_csv(file_path, required_columns, required_fields=None):
    """Read and validate a CSV file."""

    records = read_csv(file_path)

    validate_csv_columns(records, required_columns)

    if required_fields:
        validate_required_values(records, required_fields)

    return records
