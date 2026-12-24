from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Optional

from src.accounting.allocation import DeliveryLedger
from src.models.grower import Grower
from src.models.pricing_result import PricingResult
from src.models.weighed_delivery import WeighedDelivery
from src.pricing.pricing import price_delivery

RECONCILIATION_SETTLEMENT_DAYS = 30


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
class GrowerReconciliationBalance:
    grower_id: str
    interim_net_amount: Decimal
    final_net_amount: Decimal
    adjustment_amount: Decimal
    historical_interest_accrued: Decimal
    interim_balance_due: Decimal
    final_reconciled_balance: Decimal
    settlement_type: str  # TRUE-UP, CLAWBACK, SETTLED


@dataclass
class SeasonReconciliationSummary:
    total_deliveries: int
    total_interim_amount: Decimal
    total_final_amount: Decimal
    net_adjustment: Decimal
    total_arrears_payable: Decimal
    total_clawback_receivable: Decimal
    delivery_records: List[DeliveryReconciliation]
    season_close_date: Optional[date] = None
    settlement_deadline_date: Optional[date] = None
    grower_summaries: Dict[str, GrowerReconciliationBalance] = field(default_factory=dict)


def reconcile_season_end(
    deliveries: List[WeighedDelivery],
    growers_map: Dict[str, Grower],
    interim_results_map: Dict[str, PricingResult],
    final_season_recovery: Decimal,
    season_close_date: Optional[date] = None,
    grower_ledgers_map: Optional[Dict[str, List[DeliveryLedger]]] = None,
) -> SeasonReconciliationSummary:
    """
    BR-02: Season-End True-Up and Clawback Reconciliation.
    - Interim deliveries used previous season's final recovery.
    - At season closure, all bills are recalculated using actual final season recovery.
    - True-up (positive) -> Arrears payable within 30 days of season close.
    - Clawback (negative) -> Overpayment debit ledger, settled without altering
      historic delay interest already paid or accrued on interim amounts.
    """
    records: List[DeliveryReconciliation] = []
    total_interim = Decimal("0")
    total_final = Decimal("0")
    total_arrears = Decimal("0")
    total_clawbacks = Decimal("0")

    grower_interim: Dict[str, Decimal] = {}
    grower_final: Dict[str, Decimal] = {}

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
        grower_interim[delivery.grower_id] = grower_interim.get(delivery.grower_id, Decimal("0")) + interim_net
        grower_final[delivery.grower_id] = grower_final.get(delivery.grower_id, Decimal("0")) + final_net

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

    grower_summaries: Dict[str, GrowerReconciliationBalance] = {}
    for g_id, g_interim in grower_interim.items():
        g_final = grower_final[g_id]
        g_adj = g_final - g_interim
        ledgers = (grower_ledgers_map or {}).get(g_id, [])
        # BR-02: Historical delay interest on interim balances is preserved unchanged
        hist_interest = sum((l.accrued_interest for l in ledgers), Decimal("0"))
        interim_due = sum((l.total_outstanding for l in ledgers), Decimal("0"))
        final_balance = interim_due + g_adj

        if g_adj > Decimal("0"):
            s_type = "TRUE-UP"
        elif g_adj < Decimal("0"):
            s_type = "CLAWBACK"
        else:
            s_type = "SETTLED"

        grower_summaries[g_id] = GrowerReconciliationBalance(
            grower_id=g_id,
            interim_net_amount=g_interim,
            final_net_amount=g_final,
            adjustment_amount=g_adj,
            historical_interest_accrued=hist_interest,
            interim_balance_due=interim_due,
            final_reconciled_balance=final_balance,
            settlement_type=s_type,
        )

    settlement_deadline = (
        season_close_date + timedelta(days=RECONCILIATION_SETTLEMENT_DAYS)
        if season_close_date is not None
        else None
    )

    return SeasonReconciliationSummary(
        total_deliveries=len(records),
        total_interim_amount=total_interim,
        total_final_amount=total_final,
        net_adjustment=total_final - total_interim,
        total_arrears_payable=total_arrears,
        total_clawback_receivable=total_clawbacks,
        delivery_records=records,
        season_close_date=season_close_date,
        settlement_deadline_date=settlement_deadline,
        grower_summaries=grower_summaries,
    )
