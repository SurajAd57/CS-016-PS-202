
from datetime import datetime
from decimal import Decimal

from src.models.grower import Grower
from src.models.weighed_delivery import WeighedDelivery
from src.models.pricing_result import PricingResult
from src.models.payment import PaymentRecord
from src.models.recovery import RecoveryRecord

from src.reporting.bills import (
    generate_fortnightly_cane_bill,
    generate_grower_payment_statement
)


def create_test_data():

    grower = Grower(
        grower_id="G001",
        grower_name="Ravi Kumar",
        plot_distance_km=Decimal("10"),
        harvesting_mode="manual"
    )

    delivery = WeighedDelivery(
        weighment_id="W001",
        grower_id="G001",
        gross_weight_kg=Decimal("10000"),
        tare_weight_kg=Decimal("2000"),
        trash_reduction_pct=Decimal("1"),
        staling_reduction_pct=Decimal("0"),
        net_weight_kg=Decimal("7920"),
        billable_weight_kg=Decimal("7920"),
        billable_tonnes=Decimal("7.92")
    )

    pricing = PricingResult(
        weighment_id="W001",
        grower_id="G001",
        recovery_percentage=Decimal("10"),
        frp_rate_per_tonne=Decimal("3550"),
        harvesting_deduction_per_tonne=Decimal("100"),
        transport_deduction_per_tonne=Decimal("50"),
        cane_development_fund_per_tonne=Decimal("50"),
        society_share_per_tonne=Decimal("52.5252525"),
        gross_cane_amount=Decimal("28116"),
        total_deductions=Decimal("2000"),
        net_cane_amount=Decimal("26116")
    )

    payment = PaymentRecord(
        payment_id="P001",
        grower_id="G001",
        payment_date=datetime(2026, 11, 24),
        amount=Decimal("20000")
    )

    recovery = RecoveryRecord(
        season_year=2026,
        fortnight_id="FN01",
        recovery_percentage=Decimal("10"),
        is_final_recovery=False
    )

    return grower, delivery, pricing, payment, recovery


def test_fortnightly_cane_bill(tmp_path):

    grower, delivery, pricing, payment, recovery = create_test_data()

    result = generate_fortnightly_cane_bill(
        grower,
        [delivery],
        [pricing],
        recovery,
        "FN01",
        tmp_path
    )

    assert result.exists()

    content = result.read_text(encoding="utf-8")

    assert "Ravi Kumar" in content
    assert "W001" in content
    assert "26,116.00" in content


def test_grower_payment_statement(tmp_path):

    grower, delivery, pricing, payment, recovery = create_test_data()

    result = generate_grower_payment_statement(
        grower,
        [pricing],
        [payment],
        tmp_path
    )

    assert result.exists()

    content = result.read_text(encoding="utf-8")

    assert "Ravi Kumar" in content
    assert "20,000.00" in content
    assert "6,116.00" in content
    assert "OUTSTANDING" in content

from src.reporting.arrears import generate_season_end_arrears_report


def test_season_end_arrears_report(tmp_path):

    grower, delivery, pricing, payment, recovery = create_test_data()

    result = generate_season_end_arrears_report(
        [grower],
        [pricing],
        [payment],
        2026,
        tmp_path
    )

    assert result.exists()

    content = result.read_text(encoding="utf-8")

    assert "Ravi Kumar" in content
    assert "26,116.00" in content
    assert "20,000.00" in content
    assert "6,116.00" in content


def test_arrears_report_with_no_payments(tmp_path):

    grower, delivery, pricing, payment, recovery = create_test_data()

    result = generate_season_end_arrears_report(
        [grower],
        [pricing],
        [],
        2026,
        tmp_path
    )

    content = result.read_text(encoding="utf-8")

    assert "26,116.00" in content


def test_arrears_report_rejects_unknown_grower(tmp_path):

    grower, delivery, pricing, payment, recovery = create_test_data()

    pricing.grower_id = "G999"

    import pytest

    with pytest.raises(ValueError):
        generate_season_end_arrears_report(
            [grower],
            [pricing],
            [],
            2026,
            tmp_path
        )


def test_arrears_report_rejects_negative_payment(tmp_path):

    grower, delivery, pricing, payment, recovery = create_test_data()

    payment.amount = Decimal("-100")

    import pytest

    with pytest.raises(ValueError):
        generate_season_end_arrears_report(
            [grower],
            [pricing],
            [payment],
            2026,
            tmp_path
        )
