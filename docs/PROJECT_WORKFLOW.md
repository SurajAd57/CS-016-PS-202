
# Sugarcane FRP Payment & Recovery-Linked Pricing Engine

## Project Overview

The Sugarcane FRP Payment & Recovery-Linked Pricing Engine is a Python-based application designed to automate sugarcane weighment processing, Fair and Remunerative Price (FRP) calculations, grower payments, recovery deductions, loan adjustments, and financial reporting.

The system ensures accurate payment calculations and transparent financial records for sugar mills and sugarcane growers.

## Project Objectives

- Automate sugarcane weighment and billing operations.
- Calculate net billable cane weight after trash and staling deductions.
- Calculate FRP based on sugar recovery percentage.
- Manage grower payments using FIFO allocation.
- Track crop loans and recovery deductions.
- Validate instalment agreement compliance.
- Perform season-end true-up and clawback reconciliation.
- Generate fortnightly bills and grower payment statements.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Data Processing | CSV |
| Financial Calculations | Decimal |
| Testing Framework | Pytest |
| Version Control | Git and GitHub |
| Development Environment | Visual Studio Code |

## System Architecture

The application consists of the following modules:

### 1. Data Ingestion and Validation

**Location:** `src/parsing/`

- Reads grower details from CSV files.
- Imports weighment records.
- Processes recovery percentage data.
- Reads grower payment transactions.
- Imports crop loan information.
- Validates required columns and data values.
- Detects duplicate identifiers and invalid records.

### 2. Weighment Processing

**Location:** `src/weighment/`

Processes the gross and tare weight of sugarcane deliveries.

Key operations:

- Calculates net cane weight.
- Applies mechanical trash deduction of 2%.
- Applies manual harvesting trash deduction of 1%.
- Calculates staling penalties.
- Applies the first 48-hour penalty-free period.
- Applies 1% for every additional 24-hour block or fraction, subject to a 5% maximum.
- Rounds billable weight to the nearest 10 kg using half-up rounding.

### 3. FRP Pricing Engine

**Location:** `src/pricing/`

Calculates the payable cane amount based on:

- Net billable cane weight.
- Base FRP rate.
- Sugar recovery percentage.
- Applicable recovery-linked pricing adjustments.
- Relevant deductions.

Financial calculations use Python Decimal to maintain accuracy.

### 4. Accounting and Payment Allocation

**Location:** `src/accounting/`

This module manages the financial operations of the system.

Features:

- FIFO-based payment allocation.
- Grower payment tracking.
- Payment deadline validation.
- Delay interest calculations.
- Instalment agreement validation.
- Crop loan recovery.
- Recovery limits and financial adjustments.

### 5. Season-End Reconciliation

**Location:** `src/accounting/reconciliation.py`

Performs final season reconciliation by comparing interim and final recovery-based pricing.

Key operations:

- Calculates final payable amounts.
- Identifies additional arrears.
- Identifies excess payments and clawbacks.
- Calculates grower-wise reconciliation balances.
- Establishes the 30-day settlement deadline after season closure.
- Preserves applicable historical delay interest.

### 6. Reporting System

**Location:** `src/reporting/`

Generates financial reports for sugar mills and growers.

Reports include:

- Fortnightly cane bills.
- Individual grower payment statements.
- Season-end arrears summaries.
- True-up and clawback audit reports.
- Financial reconciliation summaries.

## Input Datasets

The system accepts CSV files containing the following information:

| File | Description |
|---|---|
| `growers.csv` | Grower identification and farm details |
| `weighments.csv` | Gross weight, tare weight and delivery timestamps |
| `recovery.csv` | Fortnightly sugar recovery percentages |
| `payments.csv` | Grower payment transactions |
| `loans.csv` | Crop loan and outstanding balance details |

## Processing Workflow

1. Import input CSV datasets.
2. Validate grower, payment, loan and weighment records.
3. Calculate net cane weight after applicable deductions.
4. Apply FRP and recovery-linked pricing.
5. Register delivery amounts in the accounting system.
6. Allocate grower payments using FIFO.
7. Validate instalment agreement compliance.
8. Process crop loan recovery.
9. Perform season-end true-up and clawback reconciliation.
10. Generate fortnightly bills and grower statements.
11. Export final arrears and reconciliation reports.

## Project Directory Structure

```text
CS-016-PS-202/
│
├── data/
│   ├── growers.csv
│   ├── weighments.csv
│   ├── recovery.csv
│   ├── payments.csv
│   └── loans.csv
│
├── docs/
│   └── PROJECT_WORKFLOW.md
│
├── src/
│   ├── accounting/
│   ├── models/
│   ├── parsing/
│   ├── pricing/
│   ├── reporting/
│   ├── weighment/
│   └── main.py
│
├── tests/
│   ├── parsing/
│   ├── reporting/
│   ├── weighment/
│   └── test_accounting.py
│
├── output/
├── README.md
└── requirements.txt
```

## Running the Application

Install the project dependencies:

```bash
pip install -r requirements.txt
```

Run the pricing engine:

```bash
python -m src.main
```

Run the complete test suite:

```bash
python -m pytest -v
```

## Expected Outputs

The application generates reports in the `output/` directory.

Examples:

- Fortnightly cane bills.
- Individual grower payment statements.
- Season-end arrears summaries.
- Reconciliation and clawback audit reports.

## Testing and Validation

Pytest is used to validate the different project modules.

Testing covers:

- CSV ingestion and validation.
- Weighment and deduction calculations.
- FRP pricing.
- FIFO payment allocation.
- Instalment agreement compliance.
- Crop loan recovery.
- Season-end reconciliation.
- Report generation.
- End-to-end engine execution.

## Conclusion

The Sugarcane FRP Payment & Recovery-Linked Pricing Engine provides an integrated approach to sugarcane billing and grower financial management.

By combining data validation, weighment processing, recovery-linked pricing, payment allocation, loan recovery and season-end reconciliation, the application improves calculation accuracy, transparency and reporting efficiency.
