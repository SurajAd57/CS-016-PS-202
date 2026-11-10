from dataclasses import dataclass
from decimal import Decimal


@dataclass
class WeighedDelivery:
    weighment_id: str
    grower_id: str
    gross_weight_kg: Decimal
    tare_weight_kg: Decimal
    trash_reduction_pct: Decimal
    staling_reduction_pct: Decimal
    net_weight_kg: Decimal
    billable_weight_kg: Decimal
    billable_tonnes: Decimal