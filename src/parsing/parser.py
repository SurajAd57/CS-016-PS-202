import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Union

from src.models.grower import Grower
from src.models.weighment import WeighmentSlip
from src.models.recovery import RecoveryRecord
from src.models.payment import PaymentRecord
from src.models.loan import LoanRecord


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
    # Fallback to fromisoformat
    return datetime.fromisoformat(s)


def parse_growers_csv(file_path: Union[str, Path]) -> List[Grower]:
    growers = []
    with open(file_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            grower_id = row["grower_id"].strip()
            name = row.get("grower_name") or row.get("name", "")
            distance = Decimal(row.get("plot_distance_km") or row.get("distance_km", "0"))
            harvest_mode = row.get("harvesting_mode") or row.get("harvest_mode", "self")
            zone = row.get("zone", "Zone-1").strip()
            variety = row.get("variety", "Co-0238").strip()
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
    weighments = []
    with open(file_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            w_id = row["weighment_id"].strip()
            g_id = row["grower_id"].strip()
            gross = Decimal(row["gross_weight_kg"].strip())
            tare = Decimal(row["tare_weight_kg"].strip())
            h_time = parse_datetime(row["harvest_timestamp"])
            d_time = parse_datetime(row["delivery_timestamp"])

            weighments.append(
                WeighmentSlip(
                    weighment_id=w_id,
                    grower_id=g_id,
                    gross_weight_kg=gross,
                    tare_weight_kg=tare,
                    harvest_timestamp=h_time,
                    delivery_timestamp=d_time,
                )
            )
    return weighments


def parse_recovery_csv(file_path: Union[str, Path]) -> List[RecoveryRecord]:
    records = []
    with open(file_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            season = int(row.get("season_year", 2026))
            fn_id = row["fortnight_id"].strip()
            pct = Decimal(row["recovery_percentage"].strip())
            is_final_raw = str(row.get("is_final_recovery", "false")).strip().lower()
            is_final = is_final_raw in ("true", "1", "yes")

            records.append(
                RecoveryRecord(
                    season_year=season,
                    fortnight_id=fn_id,
                    recovery_percentage=pct,
                    is_final_recovery=is_final,
                )
            )
    return records


def parse_payments_csv(file_path: Union[str, Path]) -> List[PaymentRecord]:
    payments = []
    with open(file_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            p_id = row["payment_id"].strip()
            g_id = row["grower_id"].strip()
            p_date = parse_datetime(row["payment_date"])
            amt = Decimal(row["amount"].strip())

            payments.append(
                PaymentRecord(
                    payment_id=p_id,
                    grower_id=g_id,
                    payment_date=p_date,
                    amount=amt,
                )
            )
    return payments


def parse_loans_csv(file_path: Union[str, Path]) -> List[LoanRecord]:
    loans = []
    with open(file_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            l_id = row["loan_id"].strip()
            g_id = row["grower_id"].strip()
            l_amt = Decimal(row["loan_amount"].strip())
            out_amt = Decimal(row["outstanding_amount"].strip())

            loans.append(
                LoanRecord(
                    loan_id=l_id,
                    grower_id=g_id,
                    loan_amount=l_amt,
                    outstanding_amount=out_amt,
                )
            )
    return loans
