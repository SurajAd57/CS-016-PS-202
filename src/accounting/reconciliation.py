from dataclasses import dataclass
from decimal import Decimal
from typing import List, Dict

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.models.pricing_result import PricingResult
from src.pricing.pricing import price_delivery


@dataclass
class DeliveryReconciliation:
    weighment_id: str
    grower_id: str
    interim_recovery: Decimal
    final_recovery: Decimal
    interim_net_amount: Decimal
    final_net_amount: Decimal
    adjustment_amount: Decimal  # positive = arrears (due to grower), negative = clawback (debit from grower)
    is_clawback: bool


@dataclass
class SeasonReconciliationSummary:
    total_deliveries: int
    total_interim_amount: Decimal
    total_final_amount: Decimal
    net_adjustment: Decimal
    total_arrears_payable: Decimal
    total_clawback_receivable: Decimal
    delivery_records: List[DeliveryReconciliation]


def reconcile_season_end(
    deliveries: List[WeighedDelivery],
    growers_map: Dict[str, Grower],
    interim_results_map: Dict[str, PricingResult],
    final_season_recovery: Decimal,
) -> SeasonReconciliationSummary:
    """
    BR-02: Season-End True-Up and Clawback Reconciliation.
    - Interim deliveries used previous season's final recovery.
    - At season closure, all bills are recalculated using actual final season recovery.
    - True-up (positive) -> Arrears payable within 30 days of season close.
    - Clawback (negative) -> Overpayment debit ledger, settled without altering
      historic delay interest already paid on interim amounts.
    """
    records: List[DeliveryReconciliation] = []
    total_interim = Decimal("0")
    total_final = Decimal("0")
    total_arrears = Decimal("0")
    total_clawbacks = Decimal("0")

    for delivery in deliveries:
        grower = growers_map.get(delivery.grower_id)
        if not grower:
            continue

        interim_res = interim_results_map.get(delivery.weighment_id)
        if not interim_res:
            continue

        # Recalculate with final seasonal recovery
        final_res = price_delivery(delivery, grower, final_season_recovery)

        interim_net = interim_res.net_cane_amount
        final_net = final_res.net_cane_amount
        adjustment = final_net - interim_net
        is_clawback = adjustment < Decimal("0")

        total_interim += interim_net
        total_final += final_net

        if adjustment > Decimal("0"):
            total_arrears += adjustment
        else:
            total_clawbacks += abs(adjustment)

        records.append(
            DeliveryReconciliation(
                weighment_id=delivery.weighment_id,
                grower_id=delivery.grower_id,
                interim_recovery=interim_res.recovery_percentage,
                final_recovery=final_season_recovery,
                interim_net_amount=interim_net,
                final_net_amount=final_net,
                adjustment_amount=adjustment,
                is_clawback=is_clawback,
            )
        )

    return SeasonReconciliationSummary(
        total_deliveries=len(records),
        total_interim_amount=total_interim,
        total_final_amount=total_final,
        net_adjustment=total_final - total_interim,
        total_arrears_payable=total_arrears,
        total_clawback_receivable=total_clawbacks,
        delivery_records=records,
    )
