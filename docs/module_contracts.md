# Module Integration Contracts

## 1. General Guidelines

- Python 3.10+ compatibility.
- Use Decimal for financial calculations.
- Use ROUND_HALF_UP for rounding.
- Use descriptive function and variable names.
- Validate inputs before processing.
- Raise meaningful exceptions for invalid records.
- Avoid hardcoding input file paths.

## 2. Module Responsibilities

### Parsing – Tarun S
Input: CSV files.
Output: Validated records.

### Weighment – Tarun S
Input: Gross weight, tare weight, harvesting mode,
harvest timestamp and delivery timestamp.
Output: Billable net weight in kilograms and tonnes.

### Pricing – Tarun M
Input: Recovery percentage, harvesting mode,
plot distance and net weight.
Output: FRP rate, harvesting deduction,
transport deduction and statutory levies.

### Accounting – Suraj
Input: Grower records, delivery amounts,
payment records and loan records.
Output: Payment allocations, interest,
loan recovery, account balances and reconciliation.

### Reporting – Tarun S
Input: Processed delivery and financial records.
Output:
- Fortnightly Cane Bill.
- Grower Payment Statement.
- Arrears Audit Summary.