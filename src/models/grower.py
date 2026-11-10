from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Grower:
    grower_id: str
    grower_name: str
    plot_distance_km: Decimal
    harvesting_mode: str
    has_instalment_agreement: bool = False