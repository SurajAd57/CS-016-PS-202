from dataclasses import dataclass
from decimal import Decimal


@dataclass
class RecoveryRecord:
    season_year: int
    fortnight_id: str
    recovery_percentage: Decimal
    is_final_recovery: bool = False