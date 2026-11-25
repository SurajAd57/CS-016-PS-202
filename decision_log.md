# PS-202: Architecture Decision Records & Technical Decision Log

## ADR-01: Financial Arithmetic & Precision Protocol (BR-11)
- **Status:** Approved
- **Context:** Currency and weight rounding discrepancies can produce ledger drift in batch agricultural settlement systems.
- **Decision:** All financial calculations strictly use Python's built-in `decimal.Decimal` with explicit `ROUND_HALF_UP` quantization. Per-tonne rates are maintained to two decimal places (paise, `Decimal('0.01')`), while delivery-level bills, interest accruals, loan recoveries, and payable totals are rounded to the nearest integer Rupee (`Decimal('1')`). Floating-point arithmetic (`float`) is strictly prohibited in financial paths.

## ADR-02: FRP Stepping and Recovery Banding (BR-01)
- **Status:** Approved
- **Context:** Base FRP is set at ₹3,550.00/t at a baseline recovery of 10.25%, with ₹34.60/t per 0.1 percentage point change and a statutory floor of ₹3,290.50/t at or below 9.50%.
- **Decision:** Implemented continuous proportional pro-rata adjustments for recovery above or below 10.25%: `adjustment = ((recovery - 10.25) / 0.1) * 34.60`.
  - Exactly 10.25% yields base ₹3,550.00/t.
  - Exactly 10.30% (+0.05% difference) yields ₹3,567.30/t.
  - At or below 9.50%, the value is clamped to the statutory floor of ₹3,290.50/t.

## ADR-03: Post-Harvest Deterioration and Staling Physics (BR-03, BR-10)
- **Status:** Approved
- **Context:** Sugarcane sucrose degrades after harvest. Delays beyond 48 hours incur penalties.
- **Decision:**
  - First 48 hours post-harvest: 0.0% staling penalty.
  - Delivered > 48 hours: 1.0% net weight deduction per additional 24-hour block or fraction thereof (`math.ceil((hours - 48) / 24)`), capped at 5.0%.
  - Exactly 72 hours post-harvest yields exactly 1.0% staling deduction.
  - Trash allowance is applied concurrently (2.0% for mechanical harvesting, 1.0% for manual harvesting).
  - Final billable weight is quantized to the nearest 10 kg half-up: `((weight / 10).quantize(1, ROUND_HALF_UP)) * 10`.

## ADR-04: FIFO Payment Liquidation Hierarchy (BR-08)
- **Status:** Approved
- **Context:** Payments from mills to growers arrive in batches or instalments and must settle outstanding debts fairly.
- **Decision:** Incoming payments are sorted chronologically and applied to the oldest unsettled delivery first (FIFO). For each delivery, any accumulated delay interest is liquidated first before reducing the outstanding delivery principal. Any unallocated surplus immediately rolls forward to the next delivery in sequence.

## ADR-05: Statutory 14-Day Deadline & Delay Interest (BR-07)
- **Status:** Approved
- **Context:** Cane pricing framework mandates settlement within 14 calendar days of delivery.
- **Decision:**
  - Day 1 to Day 14: 0 delay days, ₹0 interest.
  - Day 15 onwards: Delay days = `(payment_date - delivery_date).days - 14`.
  - Simple interest formula: `Principal * (15 / 100) * (delay_days / 365)`, rounded half-up to the nearest Rupee.

## ADR-06: Instalment Agreement Compliance (BR-09)
- **Status:** Approved
- **Context:** Sugar mills may pay in up to 3 instalments only if a written agreement is registered and at least 60% of net billable amount is disbursed by Day 14.
- **Decision:** If less than 60.0% is disbursed by Day 14, the agreement is automatically flagged as VOID. Simple interest at 15.0% p.a. accrues retroactively on the entire unpaid principal balance starting from Day 15.

## ADR-07: Crop Loan Recovery Ceiling (BR-06)
- **Status:** Approved
- **Context:** Cooperative crop loan recovery must protect grower cash flow.
- **Decision:** Loan deduction is capped at exactly 50.0% of net billable cane amount per disbursement: `min(outstanding_loan, round_half_up(net_payable * 0.50))`. Any remaining loan balance carries forward into the subsequent settlement cycle.

## ADR-08: Season-End True-Up, Clawback & Interest Immunity (BR-02 - Critical Viva Topic)
- **Status:** Approved
- **Context:** Interim delivery payments use the previous season's final recovery rate. At season closure, deliveries are repriced using the actual final season recovery rate.
- **Decision:**
  - Positive difference (True-up): Creates an arrears liability payable to the grower within 30 days of season closure.
  - Negative difference (Clawback): Creates an overpayment debit on the grower's ledger.
  - **Historical Interest Immunity:** Historical delay interest paid on interim payments is NOT recalculated, reversed, or clawed back. Statutory delay interest was legally due on the principal balance outstanding at that historical point in time.
