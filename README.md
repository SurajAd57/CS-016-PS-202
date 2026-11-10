# PS-202: Sugarcane FRP Payment & Recovery-Linked Pricing Engine

**Project Code:** PS-202  
**Team ID:** CS-016  
**Section:** 6BTCS A  
**Repository:** CS-016-PS-202  
**Domain:** Agriculture – Sugar Industry

---

## 1. Project Overview

The Sugarcane FRP Payment and Recovery-Linked Pricing Engine is a Python-based, deterministic, batch-oriented Command Line Interface (CLI) application designed for sugar mill cane accounts departments.

Sugar mills purchase sugarcane directly from growers. The payment made to growers is governed by the Fair and Remunerative Price (FRP) framework, which is linked to the sugar recovery percentage.

The system automates sugarcane pricing, harvesting and transportation deductions, statutory levies, payment scheduling, delayed payment interest, crop loan recovery, and season-end financial reconciliation.

The application processes structured CSV input files, validates records, executes predefined financial business rules, and generates standardized financial bills, grower payment statements, and arrears reports.

The system operates through command-line execution without a graphical user interface.

## 2. Project Objectives

The primary objectives of this project are:

- Calculate Fair and Remunerative Price (FRP) based on sugar recovery percentages.
- Process grower information and sugarcane weighment records.
- Calculate billable net weight after trash and staling deductions.
- Determine harvesting and distance-based transportation deductions.
- Apply statutory and cooperative society levies.
- Enforce the statutory 14-calendar-day payment deadline.
- Calculate simple interest on delayed payments.
- Validate instalment agreements and payment thresholds.
- Manage crop loan recovery with a maximum 50% deduction limit.
- Allocate incoming payments using the First-In-First-Out (FIFO) method.
- Reconcile interim payments against final seasonal recovery rates.
- Generate fortnightly cane bills, grower payment statements, and season-end arrears reports.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python 3.10+ |
| Financial Calculations | decimal.Decimal |
| Financial Rounding | ROUND_HALF_UP |
| Input Processing | CSV |
| Application Architecture | Command Line Interface (CLI) |
| Automated Testing | Pytest |
| Version Control | Git |
| Repository Hosting | GitHub |

### 3.1 Technology Selection

Python is selected because it provides built-in support for CSV processing, structured data handling, date calculations, and financial computations.

The `decimal.Decimal` module will be used for financial calculations to maintain precision and avoid floating-point inaccuracies.

The `ROUND_HALF_UP` rounding strategy will be applied according to the specified business rules.

## 4. Team Structure and Module Ownership

The project is divided into three major areas of responsibility.

### 4.1 Suraj Adhikari

**Registration Number:** 2460457  
**Role:** Financial Accounting & Payment Allocation

**Assigned Responsibilities:**

- BR-02: Recovery Pricing Basis and Season-End True-Up / Clawback Reconciliation.
- BR-06: Crop Loan Recovery and 50% Deduction Limit.
- BR-07: Statutory Payment Deadline and Delay Interest Calculation.
- BR-08: FIFO Payment Allocation.
- BR-09: Instalment Agreement Validation.
- BR-11: Financial Rounding Protocol.

**Module Ownership:**

- Core Financial Accounting.
- Payment Allocation Engine.
- Delay Interest Calculation Engine.
- Crop Loan Recovery Manager.
- Instalment Compliance Engine.
- Season-End True-Up and Clawback Reconciler.

**Primary Directory:** `src/accounting/`

### 4.2 Tarun M

**Registration Number:** 2460460  
**Role:** FRP Pricing & Deductions Engine

**Assigned Responsibilities:**

- BR-01: FRP Base and Recovery Banding.
- BR-04: Harvesting Deductions.
- BR-05: Distance-Tiered Transportation Deductions.
- BR-06: Statutory Cess and Levies.

**Module Ownership:**

- FRP Pricing Calculator.
- Harvesting Deduction Engine.
- Transportation Deduction Engine.
- Statutory Levies Engine.

**Primary Directory:** `src/pricing/`

### 4.3 Tarun S

**Registration Number:** 2460461  
**Role:** Ingestion, Weighment Physics & Reporting Engine

**Assigned Responsibilities:**

- BR-03: Net Weight and Trash Allowance Determination.
- BR-10: Cane Staling and Deterioration Penalty.
- BR-11: Weight Rounding.
- CSV File Parsing and Input Validation.
- CLI Command Parsing.
- Financial Report Generation.

**Module Ownership:**

- File Ingestion and Validation Engine.
- Weighment and Aging Engine.
- Reporting and Export Engine.
- CLI Command Processing.

**Primary Directories:**

- `src/parsing/`
- `src/weighment/`
- `src/reporting/`

## 5. System Architecture

The application follows a sequential, batch-oriented processing architecture.

### 5.1 Processing Workflow

1. **File Ingestion and Validation:** Read and validate grower profiles, weighment records, recovery data, payment records, and loan information.
2. **Weighment and Aging Processing:** Calculate trash deductions, staling penalties, and final billable net weight.
3. **FRP Pricing and Deductions:** Calculate recovery-linked FRP, harvesting charges, transportation deductions, and statutory levies.
4. **Financial Accounting:** Calculate payment deadlines, delay interest, loan recovery, instalment compliance, and FIFO payment allocation.
5. **Season-End Reconciliation:** Recalculate delivery prices using final seasonal recovery and determine additional arrears or clawbacks.
6. **Reporting and Export:** Generate fortnightly bills, grower statements, and arrears audit reports.

### 5.2 Input Files

The system accepts the following structured CSV datasets:

| Input File | Description |
|---|---|
| `growers.csv` | Grower profiles, plot information, harvesting mode and distance |
| `weighments.csv` | Delivery dates, harvest timestamps, gross weight and tare weight |
| `recovery.csv` | Fortnightly and final season recovery percentages |
| `payments.csv` | Payment records, dates and amounts |
| `loans.csv` | Outstanding cooperative crop loan records |

### 5.3 Output Files

The application generates three primary reports:

1. `CANE_BILL_FN_<X>.txt` – Fortnightly Cane Bill.
2. `STATEMENT_GROWER_<ID>.txt` – Grower Payment Statement.
3. `ARREARS_SUMMARY.txt` – Season-End Arrears and Audit Summary.

## 6. Business Rules Register

The system implements eleven formally defined business rules.

### BR-01: FRP Base and Recovery Banding

- Base FRP: ₹3,550.00 per tonne at 10.25% recovery.
- Recovery premium: ₹34.60 per tonne for every 0.1 percentage point above 10.25%.
- Recovery discount: ₹34.60 per tonne for every 0.1 percentage point below 10.25%.
- Statutory floor: ₹3,290.50 per tonne for recovery at or below 9.50%.

### BR-02: Recovery Pricing and Season-End True-Up

- Interim payments use the previous season's final recovery percentage.
- At season closure, all deliveries are recalculated using the actual final season recovery.
- Positive differences create additional arrears payable to growers.
- Negative differences create clawback adjustments against grower accounts.
- Final reconciliation must be settled within 30 days of season closure.

### BR-03: Net Weight and Trash Allowance

- Mechanically harvested cane: 2% trash deduction.
- Manually harvested cane: 1% trash deduction.
- Net weight is calculated after applicable trash and staling deductions.
- Final billable weight is rounded half-up to the nearest 10 kg.

### BR-04: Harvesting Deductions

When harvesting is performed by the mill:

- Manual harvesting: ₹700 per tonne.
- Mechanical harvesting: ₹550 per tonne.
- Self-harvested cane: ₹0 deduction.

### BR-05: Distance-Tiered Transportation Deductions

Transportation deductions depend on the distance between the grower's registered plot and the mill.

- Tier 1: Distance up to 10 km – ₹200 per tonne.
- Tier 2: Above 10 km up to 25 km – ₹300 per tonne.
- Tier 3: Above 25 km – ₹400 plus ₹10 per km beyond 25 km.
- Maximum transportation deduction: ₹650 per tonne.

### BR-06: Statutory Levies and Crop Loan Recovery

- Cane Development Fund: ₹10 per tonne.
- Cooperative Society Share: ₹5 per tonne.
- Crop loan recovery is limited to a maximum of 50% of each disbursement.

### BR-07: Statutory Payment Deadline and Delay Interest

- Full net payable must be settled within 14 calendar days of delivery.
- Payments made on or before Day 14 incur no delay interest.
- From Day 15 onwards, simple interest accrues at 15% per annum.

Interest Formula:

Interest = Principal Balance × (15 / 100) × (Days of Delay / 365)

### BR-08: FIFO Payment Allocation

Incoming payments are allocated chronologically:

1. Oldest unpaid delivery is settled first.
2. Accrued delay interest is cleared before principal.
3. Remaining payment is applied to the outstanding principal.
4. Any surplus is carried forward to the next oldest delivery.

### BR-09: Instalment Agreement Validation

- A maximum of three instalments is permitted.
- A formal written agreement with the grower must exist.
- At least 60% of the net billable amount must be paid by Day 14.
- If the threshold is not met, the agreement becomes void.
- Interest applies to the entire outstanding principal from Day 15.

### BR-10: Cane Staling and Deterioration Penalty

- First 48 hours after harvesting: No weight penalty.
- Every additional 24-hour block or fraction thereof: 1% net weight reduction.
- Maximum staling penalty: 5%.

### BR-11: Currency and Unit Precision Rounding

- Per-tonne rates are maintained to two decimal places.
- Final delivery bill amounts, interest charges, and loan deductions use half-up rounding to the nearest integer rupee.
- Billable weight is rounded half-up to the nearest 10 kg.

## 7. Edge Cases and Boundary Testing

The following conditions will be explicitly validated through automated testing.

| Test Scenario | Expected Behaviour |
|---|---|
| Recovery at 10.25% | Base FRP of ₹3,550 |
| Recovery at 10.30% | Validate the specified recovery step calculation |
| Recovery at 9.50% | FRP floor of ₹3,290.50 |
| Distance at 25 km | ₹300 per tonne |
| Distance at 50 km | ₹650 per tonne |
| Payment on Day 14 | Zero interest |
| Payment on Day 15 | One day of simple interest |
| Only 59% paid by Day 14 | Instalment agreement becomes void |
| Crop loan exceeds 50% | Deduction restricted to 50% |
| Delivery after 72 hours | 1% staling penalty |
| Final recovery below interim recovery | Clawback adjustment without retroactive alteration of historical interest |

## 8. Project Directory Structure

The project follows a modular Python package structure.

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
│   └── CS-016_Design_Document.pdf
│
├── output/
│
├── src/
│   ├── __init__.py
│   ├── main.py
│   │
│   ├── models/
│   │
│   ├── parsing/
│   │
│   ├── weighment/
│   │
│   ├── pricing/
│   │
│   ├── accounting/
│   │
│   └── reporting/
│
├── tests/
│
├── decision_log.md
├── README.md
├── .gitignore
└── requirements.txt
```

## 9. Week-Wise Project Timeline

### Week 1: Project Design and Environment Setup

- Finalize the programming language and technology stack.
- Study and document all eleven business rules.
- Establish the system architecture and module ownership.
- Initialize the Git repository.
- Create the project directory structure.
- Prepare the initial design documentation.

### Week 2: Data Processing and Pricing Engines

- Implement CSV ingestion and input validation.
- Develop weighment and cane deterioration calculations.
- Implement FRP pricing and operational deductions.
- Integrate the initial processing modules.
- Validate the implementation against sample datasets and visible expected outputs.

### Week 3: Financial Accounting and Integration

- Implement FIFO payment allocation.
- Develop the statutory deadline and delay interest engine.
- Implement instalment validation and crop loan recovery.
- Develop season-end true-up and clawback reconciliation.
- Integrate the reporting and CLI components.
- Perform functional and boundary testing.

### Week 4: Testing and Final Submission

- Complete automated unit and integration testing.
- Validate all business rules and specified edge cases.
- Finalize the README and decision log.
- Prepare the formal design document in PDF format.
- Record the five-minute project demonstration video.
- Verify the final repository and submission artifacts.

## 10. Eight-Phase Technical Implementation Roadmap

The project follows the approved eight-phase implementation roadmap.

**Phase 1: Environment Setup and Project Scaffolding**

- Finalize Python 3.10+ and the development environment.
- Establish the Git repository and branching strategy.
- Create the modular directory structure.
- Prepare README and decision log.

**Phase 2: Ingestion, Validation and Weighment Physics**

- Implement CSV parsing and input validation.
- Develop grower and weighment data models.
- Calculate trash deductions and staling penalties.
- Determine rounded billable net weight.

**Phase 3: FRP Pricing and Operational Deductions**

- Implement recovery-linked FRP calculation.
- Apply the statutory FRP floor.
- Calculate harvesting and transportation deductions.
- Apply statutory levies.

**Phase 4: Financial Accounting and Payment Allocation**

- Implement the 14-day statutory payment deadline.
- Calculate daily delay interest.
- Validate instalment agreements.
- Implement the 50% crop loan deduction cap.
- Develop FIFO payment allocation.
- Apply financial rounding.

**Phase 5: Season-End True-Up and Clawback**

- Recalculate delivery prices using final season recovery.
- Calculate positive arrears and negative clawbacks.
- Maintain grower financial balances.
- Preserve historical interest already paid on interim amounts.

**Phase 6: Reporting and CLI Driver**

- Develop the command-line execution interface.
- Generate fortnightly cane bills.
- Generate grower payment statements.
- Generate season-end arrears reports.

**Phase 7: Automated Test Suite and Edge-Case Calibration**

- Implement unit and integration tests.
- Validate BR-01 through BR-11.
- Test all specified boundary conditions.
- Verify financial calculations and output consistency.

**Phase 8: Submission Artifacts and Viva Preparation**

- Finalize the decision log.
- Prepare the comprehensive README.
- Complete the formal design document.
- Prepare the five-minute demonstration video.
- Verify the repository and submission requirements.

## 11. Application Setup and Execution

### 11.1 Prerequisites

- Python 3.10 or later.
- Git.
- Visual Studio Code or another Python-compatible editor.

### 11.2 Clone the Repository

```bash
git clone <repository-url>
cd CS-016-PS-202
```

### 11.3 Create a Virtual Environment

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
py -m venv .venv
```

### 11.4 Activate the Virtual Environment

On Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 11.5 Install Dependencies

```bash
python -m pip install -r requirements.txt
```

On the current Windows development environment, the equivalent command is:

```powershell
py -m pip install -r requirements.txt
```

### 11.6 Run the Application

The planned CLI execution syntax is:

```bash
python -m src.main \
  --growers data/growers.csv \
  --weighments data/weighments.csv \
  --recovery data/recovery.csv \
  --payments data/payments.csv \
  --loans data/loans.csv \
  --season-recovery 10.35 \
  --out-dir output/
```

### 11.7 Run Automated Tests

```bash
python -m pytest tests/ -v
```

Note: The execution commands represent the planned application interface and will be verified during implementation.

## 12. Expected Project Deliverables

The final project repository will contain:

1. Complete Python source code.
2. Modular application architecture.
3. CSV input processing and validation.
4. Financial calculation and reconciliation engines.
5. Automated unit and integration test suites.
6. Comprehensive README documentation.
7. Formal design document in PDF format.
8. Technical decision log (`decision_log.md`).
9. Five-minute recorded demonstration video link.
10. Generated financial reports.

## 13. Evaluation Criteria

The project will be evaluated according to the following criteria specified in the assignment brief.

| Evaluation Component | Marks |
|---|---:|
| Business Rule Correctness | 40 |
| Domain Design | 20 |
| Validation | 15 |
| Automated Testing | 10 |
| Code Quality | 5 |
| Individual Viva | 10 |
| **Total** | **100** |

## 14. Project Status

**Project:** PS-202 – Sugarcane FRP Payment & Recovery-Linked Pricing Engine

**Current Development Stage:** Phase 1 – Environment Setup and Project Scaffolding.

**Programming Language:** Python 3.13.5

**Version Control:** Git

**Active Development Branch:** dev

The project is being developed according to the eight-phase technical implementation roadmap and the four-week academic submission timeline.

---

**Team CS-016**  
**Section: 6BTCS A**  
**PS-202 Capstone Project**
