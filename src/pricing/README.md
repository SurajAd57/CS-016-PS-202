# Pricing module

Works out what a grower is owed for one delivery, before payments and loans.
Owner: Tarun M. Rules covered: BR-01, BR-04, BR-05 and the levies in BR-06.

## Functions

| Function | Rule | Returns |
|---|---|---|
| `calculate_frp_rate(recovery_pct)` | BR-01 | FRP per tonne |
| `calculate_harvesting_deduction_rate(harvesting_mode)` | BR-04 | Charge per tonne |
| `calculate_transport_deduction_rate(distance_km)` | BR-05 | Charge per tonne |
| `calculate_statutory_levies(tonnes)` | BR-06 | Development fund and society share, in rupees |
| `price_delivery(delivery, grower, recovery_pct)` | All | `PricingResult` with gross, deductions and net |

Pass numbers as `Decimal`, never `float`. Values out of range raise `ValueError`.

## Rates

**FRP:** Rs 3,550 at 10.25% recovery, plus or minus Rs 34.60 for each 0.1 point.
Part steps count in proportion. At 9.50% or below, the rate is Rs 3,290.50.

| Recovery | FRP per tonne |
|---|---|
| 9.50% | Rs 3,290.50 |
| 10.25% | Rs 3,550.00 |
| 10.30% | Rs 3,567.30 |

**Harvesting:** `manual` or `mill_manual` Rs 700; `mechanical` or
`mill_mechanical` Rs 550; `self`, `self_manual` or `self_mechanical` Rs 0.
Any other value is an error.

**Transport:**

| Distance | Charge per tonne |
|---|---|
| Up to 10 km | Rs 200 |
| Above 10 km, up to 25 km | Rs 300 |
| Above 25 km | Rs 400 + Rs 10 per km beyond 25 km, up to Rs 650 |

**Levies:** Rs 10 per tonne development fund and Rs 5 per tonne society share.

## Example

10 tonnes, harvested by the mill by hand, 25 km away, at 10.25% recovery:

| Item | Amount |
|---|---|
| Gross: 10 x 3,550 | Rs 35,500 |
| Harvesting: 10 x 700 | - Rs 7,000 |
| Transport: 10 x 300 | - Rs 3,000 |
| Levies: 10 x 10 and 10 x 5 | - Rs 150 |
| **Net** | **Rs 25,350** |

## Rounding

Rates are rounded to the paise. Each amount is rounded half-up to the rupee
before the deductions are added up.

## Tests

```bash
python -m pytest tests/test_pricing.py -v
```
