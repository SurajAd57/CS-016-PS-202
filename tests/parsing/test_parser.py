from datetime import datetime
from decimal import Decimal
from pathlib import Path
import pytest

from src.parsing.parser import (
    CSVValidationError,
    load_validated_csv,
    parse_growers_csv,
    parse_loans_csv,
    parse_payments_csv,
    parse_recovery_csv,
    parse_weighments_csv,
    read_csv,
)


def test_read_csv_rejects_missing_and_non_csv(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_csv(tmp_path / "missing.csv")

    txt_file = tmp_path / "data.txt"
    txt_file.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(CSVValidationError, match=".csv extension"):
        read_csv(txt_file)


def test_read_csv_rejects_empty_duplicate_and_extra_columns(tmp_path):
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    with pytest.raises(CSVValidationError, match="empty"):
        read_csv(empty_file)

    dup_col = tmp_path / "dup_col.csv"
    dup_col.write_text("id,id\n1,2\n", encoding="utf-8")
    with pytest.raises(CSVValidationError, match="duplicate column"):
        read_csv(dup_col)

    blank_col = tmp_path / "blank_col.csv"
    blank_col.write_text("id,\n1,2\n", encoding="utf-8")
    with pytest.raises(CSVValidationError, match="blank column"):
        read_csv(blank_col)

    extra_val = tmp_path / "extra.csv"
    extra_val.write_text("id,name\n1,Alice,EXTRA\n", encoding="utf-8")
    with pytest.raises(CSVValidationError, match="Extra values"):
        read_csv(extra_val)


def test_load_validated_csv_missing_columns_and_blank_fields(tmp_path):
    csv_file = tmp_path / "sample.csv"
    csv_file.write_text("grower_id,grower_name\nG001,\n", encoding="utf-8")

    with pytest.raises(CSVValidationError, match="Missing required columns"):
        load_validated_csv(csv_file, required_columns=["grower_id", "village"])

    with pytest.raises(CSVValidationError, match="Missing value for 'grower_name'"):
        load_validated_csv(
            csv_file,
            required_columns=["grower_id", "grower_name"],
            required_fields=["grower_name"],
        )


def test_parse_all_project_sample_csvs():
    growers = parse_growers_csv(Path("data/growers.csv"))
    weighments = parse_weighments_csv(Path("data/weighments.csv"))
    recoveries = parse_recovery_csv(Path("data/recovery.csv"))
    payments = parse_payments_csv(Path("data/payments.csv"))
    loans = parse_loans_csv(Path("data/loans.csv"))

    assert len(growers) == 5
    assert growers[0].grower_id == "G001"
    assert growers[0].has_instalment_agreement is True

    assert len(weighments) == 5
    assert weighments[0].gross_weight_kg == Decimal("15000")

    assert len(recoveries) == 3
    assert recoveries[0].recovery_percentage == Decimal("10.25")

    assert len(payments) == 4
    assert payments[0].amount == Decimal("20000")

    assert len(loans) == 2
    assert loans[0].outstanding_amount == Decimal("8000")


def test_parse_growers_rejects_duplicate_and_negative_distance(tmp_path):
    dup_file = tmp_path / "growers_dup.csv"
    dup_file.write_text(
        "grower_id,grower_name,plot_distance_km\n"
        "G001,A,10\n"
        "G001,B,12\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="Duplicate grower_id"):
        parse_growers_csv(dup_file)

    neg_file = tmp_path / "growers_neg.csv"
    neg_file.write_text(
        "grower_id,grower_name,plot_distance_km\n"
        "G001,A,-5\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="cannot be less than 0"):
        parse_growers_csv(neg_file)


def test_parse_weighments_rejects_invalid_weights_and_timestamps(tmp_path):
    header = "weighment_id,grower_id,gross_weight_kg,tare_weight_kg,harvest_timestamp,delivery_timestamp\n"

    bad_tare = tmp_path / "w_tare.csv"
    bad_tare.write_text(
        header + "W1,G1,2000,5000,2026-11-01 08:00:00,2026-11-02 08:00:00\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="Tare weight exceeds gross weight"):
        parse_weighments_csv(bad_tare)

    bad_time = tmp_path / "w_time.csv"
    bad_time.write_text(
        header + "W1,G1,10000,2000,2026-11-02 08:00:00,2026-11-01 08:00:00\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="before harvest timestamp"):
        parse_weighments_csv(bad_time)

    bad_num = tmp_path / "w_num.csv"
    bad_num.write_text(
        header + "W1,G1,abc,2000,2026-11-01 08:00:00,2026-11-02 08:00:00\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="Invalid numeric value"):
        parse_weighments_csv(bad_num)


def test_parse_recovery_payments_and_loans_validation(tmp_path):
    bad_rec = tmp_path / "rec.csv"
    bad_rec.write_text("fortnight_id,recovery_percentage\nFN1,105\n", encoding="utf-8")
    with pytest.raises(CSVValidationError, match="cannot exceed 100"):
        parse_recovery_csv(bad_rec)

    bad_pay = tmp_path / "pay.csv"
    bad_pay.write_text(
        "payment_id,grower_id,payment_date,amount\nP1,G1,not-a-date,500\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="Invalid date/timestamp"):
        parse_payments_csv(bad_pay)

    bad_loan = tmp_path / "loan.csv"
    bad_loan.write_text(
        "loan_id,grower_id,loan_amount,outstanding_amount\nL1,G1,1000,-10\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVValidationError, match="cannot be less than 0"):
        parse_loans_csv(bad_loan)
