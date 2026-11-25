import sys
from pathlib import Path


import sys
from pathlib import Path

# Add project root to Python import path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.parsing.parser import (
    load_validated_csv,
    CSVValidationError
)


def test_grower_csv():

    records = load_validated_csv(
        "data/test_growers.csv",
        required_columns=[
            "grower_id",
            "grower_name",
            "village"
        ],
        required_fields=[
            "grower_id",
            "grower_name"
        ]
    )

    print("CSV validation successful!")
    print("Total growers:", len(records))
    print("Grower records:")

    for record in records:
        print(record)


if __name__ == "__main__":
    test_grower_csv()
