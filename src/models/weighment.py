from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass
class WeighmentSlip:
    weighment_id: str
    grower_id: str
    gross_weight_kg: Decimal
    tare_weight_kg: Decimal
    harvest_timestamp: datetime
    delivery_timestamp: datetime