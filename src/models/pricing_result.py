from dataclasses import dataclass
from decimal import Decimal


@dataclass
class PricingResult:
    weighment_id: str
    grower_id: str
    recovery_percentage: Decimal
    frp_rate_per_tonne: Decimal
    harvesting_deduction_per_tonne: Decimal
    transport_deduction_per_tonne: Decimal
    cane_development_fund_per_tonne: Decimal
    society_share_per_tonne: Decimal
    gross_cane_amount: Decimal
    total_deductions: Decimal
    net_cane_amount: Decimal