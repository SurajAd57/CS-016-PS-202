from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Grower:
    grower_id: str
    grower_name: str
    plot_distance_km: Decimal
    harvesting_mode: str
    zone: str = "Zone-1"
    variety: str = "Co-0238"
    has_instalment_agreement: bool = False
