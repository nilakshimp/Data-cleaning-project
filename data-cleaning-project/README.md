# E-commerce Data Cleaning and Preparation

A reproducible Python project that audits, cleans, and validates 1,200 e-commerce order records for DecodeLabs Data Analytics Project 1.

## Project Overview

Reliable analysis depends on reliable source data. This project transforms the supplied Excel workbook into a validated CSV while preserving the raw file, explaining every major cleaning decision, and recording quality metrics before and after cleaning.

The workflow follows the assignment's verification gate: **zero duplicate order IDs and zero incorrectly formatted dates**.

## Objective

- Understand the dataset before changing it.
- Identify missing values, duplicates, invalid dates, numeric problems, and inconsistent text.
- Apply evidence-based cleaning rules without deleting valid records unnecessarily.
- Produce a reproducible notebook and command-line script.
- Verify and document the final data quality.

## Dataset Description

The source contains **1,200 rows and 14 columns**. Each row represents one e-commerce order.

| Column | Description | Clean type/rule |
|---|---|---|
| `OrderID` | Unique order identifier | String matching `ORD######`; unique |
| `Date` | Order date | Valid date exported as `YYYY-MM-DD` |
| `CustomerID` | Customer identifier | String matching `C#####`; repetition allowed |
| `Product` | Product purchased | Standardized category text |
| `Quantity` | Units purchased | Positive integer |
| `UnitPrice` | Price per unit | Positive decimal; two-decimal output |
| `ShippingAddress` | Delivery street address | Trimmed, normalized text |
| `PaymentMethod` | Payment method | Standardized category text |
| `OrderStatus` | Current order status | Standardized category text |
| `TrackingNumber` | Shipment tracking identifier | String matching `TRK########`; unique |
| `ItemsInCart` | Number of items in the cart | Positive integer |
| `CouponCode` | Coupon applied to the order | Uppercase; blank becomes `NO_COUPON` |
| `ReferralSource` | Acquisition/referral channel | Standardized category text |
| `TotalPrice` | Total order value | `Quantity × UnitPrice`; two-decimal output |

## Issues Found Before Cleaning

The initial audit was completed before any data was modified.

| Quality check | Result before cleaning | Interpretation |
|---|---:|---|
| Missing values | 309 | All are in `CouponCode` |
| Exact duplicate rows | 0 | No records removed |
| Duplicate `OrderID` rows | 0 | Unique-ID requirement already satisfied |
| Duplicate tracking numbers | 0 | Tracking identifiers are unique |
| Invalid/unparseable dates | 0 | All dates are valid Excel dates |
| Date display format | `YYYY-MM-DD` | Consistent in the source workbook |
| Invalid numeric values | 0 | All required numeric values are valid |
| Nonpositive numeric values | 0 | No zero or negative quantities/prices |
| Noninteger count values | 0 | `Quantity` and `ItemsInCart` are integers |
| `TotalPrice` mismatches | 0 | Every total equals quantity × unit price |
| Text whitespace/case variants | 0 | Categories are already consistent |
| Malformed IDs | 0 | Order, customer, and tracking formats are valid |

Eleven `CustomerID` repetitions are retained because repeat customers may place multiple valid orders. They are not duplicate order records.

## Cleaning Decisions

1. **Preserve the raw workbook.** The original file is stored unchanged in `data/raw_dataset.xlsx`.
2. **Handle missing coupons semantically.** The 309 blank coupon codes are replaced with `NO_COUPON`. A blank code means no coupon was applied; deleting those rows would discard otherwise complete orders.
3. **Standardize text defensively.** Text is trimmed, repeated spaces are collapsed, identifiers/coupons use uppercase, and known human-readable categories use title case.
4. **Convert data types.** Dates are parsed as datetimes; quantity fields become integers; monetary fields become decimals rounded to two places.
5. **Apply duplicate controls.** Exact duplicate rows are removed. If future data contains conflicting duplicate `OrderID` records, the most complete row is retained, with original source order as the documented tie-breaker.
6. **Validate arithmetic.** `TotalPrice` is checked against `Quantity × UnitPrice` and corrected only when the difference exceeds one cent.
7. **Fail on ambiguous errors.** Unparseable dates, invalid numerics, or missing required values stop the script for manual review instead of being guessed.

## Results

| Verification metric | Final result |
|---|---:|
| Rows before cleaning | 1,200 |
| Rows after cleaning | 1,200 |
| Missing values remaining | 0 |
| Duplicate rows remaining | 0 |
| Duplicate `OrderID` rows remaining | 0 |
| Duplicate tracking numbers remaining | 0 |
| Invalid dates remaining | 0 |
| Incorrect totals remaining | 0 |

No records were removed because the source contained no exact duplicate rows or duplicate order IDs.

## Technologies Used

- Python 3.10+
- pandas
- NumPy
- openpyxl
- JupyterLab

## Installation

Clone the repository and create an isolated environment:

```bash
git clone https://github.com/<your-username>/data-cleaning-project.git
cd data-cleaning-project
python -m venv .venv
```

Activate the environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS/Linux
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## How to Run

Run the complete command-line pipeline:

```bash
python scripts/cleaning.py
```

The script reads `data/raw_dataset.xlsx`, writes `data/cleaned_dataset.csv`, and updates `reports/quality_report.json`.

Custom paths can also be supplied:

```bash
python scripts/cleaning.py \
  --input data/raw_dataset.xlsx \
  --output data/cleaned_dataset.csv \
  --report reports/quality_report.json
```

Open the explained workflow in Jupyter:

```bash
jupyter lab notebooks/data_cleaning.ipynb
```

## Project Structure

```text
data-cleaning-project/
├── data/
│   ├── raw_dataset.xlsx
│   └── cleaned_dataset.csv
├── images/
│   └── .gitkeep
├── notebooks/
│   └── data_cleaning.ipynb
├── reports/
│   ├── change_log.pdf
│   └── quality_report.json
├── scripts/
│   └── cleaning.py
├── .gitignore
├── GIT_COMMANDS.md
├── README.md
└── requirements.txt
```

## Reproducibility and Validation

The notebook and script use the same functions from `scripts/cleaning.py`. The pipeline validates schema, missing values, duplicates, identifier patterns, date formats, numeric domains, allowed categories, and total-price arithmetic before saving the clean output.

The JSON report provides machine-readable audit evidence. The PDF change log provides a stakeholder-friendly record of what changed and why.

## Future Improvements

- Enforce unique `OrderID` and `TrackingNumber` constraints in the source system.
- Use dropdown lists or reference tables for controlled categorical fields.
- Make required-field validation part of order-entry processing.
- Add explicit coupon definitions and discount calculations when business rules are available.
- Add automated unit tests and continuous integration for future dataset versions.
- Add row-level quarantine output for invalid records that require business review.

## GitHub Upload

Complete commands are provided in [`GIT_COMMANDS.md`](GIT_COMMANDS.md). Replace `<your-username>` with your GitHub username before adding the remote.

