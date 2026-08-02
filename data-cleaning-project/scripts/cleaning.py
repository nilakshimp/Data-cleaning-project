"""Clean and validate the DecodeLabs e-commerce order dataset.

This module provides a reproducible, dataset-specific pipeline. It preserves
the original file, documents each decision through logging, and fails loudly
when an ambiguous problem cannot be repaired safely.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


LOGGER = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    "OrderID",
    "Date",
    "CustomerID",
    "Product",
    "Quantity",
    "UnitPrice",
    "ShippingAddress",
    "PaymentMethod",
    "OrderStatus",
    "TrackingNumber",
    "ItemsInCart",
    "CouponCode",
    "ReferralSource",
    "TotalPrice",
]

ID_PATTERNS = {
    "OrderID": r"^ORD\d{6}$",
    "CustomerID": r"^C\d{5}$",
    "TrackingNumber": r"^TRK\d{8}$",
}

CATEGORY_RULES = {
    "Product": {
        "Chair",
        "Desk",
        "Laptop",
        "Monitor",
        "Phone",
        "Printer",
        "Tablet",
    },
    "PaymentMethod": {
        "Cash",
        "Credit Card",
        "Debit Card",
        "Gift Card",
        "Online",
    },
    "OrderStatus": {
        "Cancelled",
        "Delivered",
        "Pending",
        "Returned",
        "Shipped",
    },
    "ReferralSource": {
        "Email",
        "Facebook",
        "Google",
        "Instagram",
        "Referral",
    },
}


def configure_logging() -> None:
    """Configure concise command-line logging."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
    )


def load_dataset(input_path: Path) -> pd.DataFrame:
    """Load the first worksheet and confirm the required schema."""

    if not input_path.exists():
        raise FileNotFoundError(f"Input dataset was not found: {input_path}")

    dataframe = pd.read_excel(input_path, engine="openpyxl")
    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(dataframe.columns))
    extra_columns = sorted(set(dataframe.columns) - set(REQUIRED_COLUMNS))

    if missing_columns:
        raise ValueError(f"Required columns are missing: {missing_columns}")
    if extra_columns:
        LOGGER.warning("Unexpected columns will be preserved: %s", extra_columns)

    return dataframe


def _normalize_for_comparison(series: pd.Series) -> pd.Series:
    """Create a case-insensitive comparison form without changing source data."""

    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .str.casefold()
    )


def analyze_dataset(dataframe: pd.DataFrame) -> dict[str, Any]:
    """Return JSON-serializable quality metrics for the current dataframe."""

    text_columns = dataframe.select_dtypes(include=["object", "string"]).columns
    whitespace_issues: dict[str, int] = {}
    inconsistent_text_groups: dict[str, int] = {}

    for column in text_columns:
        non_null = dataframe[column].dropna().astype("string")
        normalized = _normalize_for_comparison(non_null)
        compact_text = non_null.str.strip().str.replace(r"\s+", " ", regex=True)
        whitespace_issues[column] = int((non_null != compact_text).sum())
        inconsistent_text_groups[column] = int(
            non_null.nunique(dropna=True) - normalized.nunique(dropna=True)
        )

    parsed_dates = pd.to_datetime(dataframe["Date"], errors="coerce")
    numeric_columns = ["Quantity", "UnitPrice", "ItemsInCart", "TotalPrice"]
    invalid_numeric_values = {
        column: int(
            (
                pd.to_numeric(dataframe[column], errors="coerce").isna()
                & dataframe[column].notna()
            ).sum()
        )
        for column in numeric_columns
    }

    id_format_issues = {
        column: int(
            (~dataframe[column].astype("string").str.fullmatch(pattern, na=False)).sum()
        )
        for column, pattern in ID_PATTERNS.items()
    }
    id_format_issues = {
        column: count for column, count in id_format_issues.items() if count
    }

    quantity = pd.to_numeric(dataframe["Quantity"], errors="coerce")
    unit_price = pd.to_numeric(dataframe["UnitPrice"], errors="coerce")
    total_price = pd.to_numeric(dataframe["TotalPrice"], errors="coerce")
    price_mismatches = (
        (total_price - quantity * unit_price).abs().gt(0.01)
        & total_price.notna()
        & quantity.notna()
        & unit_price.notna()
    )

    return {
        "rows": int(len(dataframe)),
        "columns": int(dataframe.shape[1]),
        "column_names": dataframe.columns.tolist(),
        "data_types": {
            column: str(dtype) for column, dtype in dataframe.dtypes.items()
        },
        "missing_values": {
            column: int(count) for column, count in dataframe.isna().sum().items()
        },
        "duplicate_rows": int(dataframe.duplicated().sum()),
        "duplicate_order_ids": int(dataframe["OrderID"].duplicated(keep=False).sum()),
        "duplicate_order_id_values": int(
            dataframe.loc[
                dataframe["OrderID"].duplicated(keep=False), "OrderID"
            ].nunique()
        ),
        "duplicate_tracking_numbers": int(
            dataframe["TrackingNumber"].duplicated(keep=False).sum()
        ),
        "invalid_dates": int(parsed_dates.isna().sum()),
        "date_min": (
            parsed_dates.min().date().isoformat()
            if parsed_dates.notna().any()
            else None
        ),
        "date_max": (
            parsed_dates.max().date().isoformat()
            if parsed_dates.notna().any()
            else None
        ),
        "invalid_numeric_values": invalid_numeric_values,
        "nonpositive_numeric_values": {
            column: int(
                (pd.to_numeric(dataframe[column], errors="coerce") <= 0).sum()
            )
            for column in numeric_columns
        },
        "noninteger_counts": {
            column: int(
                (
                    pd.to_numeric(dataframe[column], errors="coerce").notna()
                    & (
                        pd.to_numeric(dataframe[column], errors="coerce") % 1
                        != 0
                    )
                ).sum()
            )
            for column in ["Quantity", "ItemsInCart"]
        },
        "total_price_mismatches": int(price_mismatches.sum()),
        "id_format_issues": id_format_issues,
        "whitespace_issues": whitespace_issues,
        "inconsistent_text_groups": inconsistent_text_groups,
    }


def standardize_text(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Trim text, collapse repeated spaces, and standardize known categories."""

    cleaned = dataframe.copy()
    text_columns = cleaned.select_dtypes(include=["object", "string"]).columns

    for column in text_columns:
        cleaned[column] = (
            cleaned[column]
            .astype("string")
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )

    # Identifiers and coupon codes use uppercase machine-readable conventions.
    for column in ["OrderID", "CustomerID", "TrackingNumber", "CouponCode"]:
        cleaned[column] = cleaned[column].str.upper()

    # Human-readable categorical fields use consistent title case.
    for column in CATEGORY_RULES:
        cleaned[column] = cleaned[column].str.title()

    # Title case keeps the address readable while retaining its number.
    cleaned["ShippingAddress"] = cleaned["ShippingAddress"].str.title()
    return cleaned


def handle_missing_values(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Fill only the optional coupon field and reject ambiguous missing data."""

    cleaned = dataframe.copy()

    # A blank coupon has a clear business meaning: no coupon was applied.
    cleaned["CouponCode"] = cleaned["CouponCode"].fillna("NO_COUPON")

    remaining_missing = cleaned.isna().sum()
    problematic = remaining_missing[remaining_missing > 0].to_dict()
    if problematic:
        raise ValueError(
            "Missing values remain in required fields and cannot be imputed "
            f"safely without business rules: {problematic}"
        )

    return cleaned


def convert_data_types(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Convert dates and numeric fields, rejecting unrepairable values."""

    cleaned = dataframe.copy()
    cleaned["Date"] = pd.to_datetime(cleaned["Date"], errors="coerce")
    invalid_date_count = int(cleaned["Date"].isna().sum())
    if invalid_date_count:
        message = (
            f"Found {invalid_date_count} unparseable date value(s); "
            "manual review is required."
        )
        raise ValueError(message)

    numeric_columns = ["Quantity", "UnitPrice", "ItemsInCart", "TotalPrice"]
    for column in numeric_columns:
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce")

    invalid_numeric = cleaned[numeric_columns].isna().sum()
    problematic = invalid_numeric[invalid_numeric > 0].to_dict()
    if problematic:
        raise ValueError(
            "Invalid numeric values require source correction or an approved "
            f"imputation rule: {problematic}"
        )

    for column in ["Quantity", "ItemsInCart"]:
        noninteger = ~np.isclose(cleaned[column] % 1, 0)
        if noninteger.any():
            raise ValueError(f"{column} contains noninteger values.")
        cleaned[column] = cleaned[column].astype("int64")

    for column in numeric_columns:
        if (cleaned[column] <= 0).any():
            raise ValueError(f"{column} contains zero or negative values.")

    cleaned["UnitPrice"] = cleaned["UnitPrice"].round(2)
    cleaned["TotalPrice"] = cleaned["TotalPrice"].round(2)
    return cleaned


def remove_duplicates(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Remove exact duplicates, then retain the best row per OrderID.

    If conflicting duplicate IDs exist, the row with the most non-null fields
    is retained. Ties are resolved by original source order. This deterministic
    rule prevents silent random selection while still meeting the unique-ID
    requirement; conflicting records should also be reviewed with the owner.
    """

    cleaned = dataframe.copy()
    rows_before = len(cleaned)
    cleaned = cleaned.drop_duplicates().copy()
    exact_removed = rows_before - len(cleaned)

    cleaned["_source_order"] = np.arange(len(cleaned))
    cleaned["_completeness"] = cleaned.notna().sum(axis=1)
    before_id_deduplication = len(cleaned)
    cleaned = (
        cleaned.sort_values(
            ["OrderID", "_completeness", "_source_order"],
            ascending=[True, False, True],
            kind="stable",
        )
        .drop_duplicates(subset="OrderID", keep="first")
        .sort_values("_source_order", kind="stable")
        .drop(columns=["_source_order", "_completeness"])
        .reset_index(drop=True)
    )
    duplicate_ids_removed = before_id_deduplication - len(cleaned)

    return cleaned, {
        "exact_duplicate_rows_removed": int(exact_removed),
        "duplicate_order_id_rows_removed": int(duplicate_ids_removed),
    }


def correct_total_price(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Recalculate TotalPrice only when it disagrees with Quantity x UnitPrice."""

    cleaned = dataframe.copy()
    expected_total = (cleaned["Quantity"] * cleaned["UnitPrice"]).round(2)
    mismatch = ~np.isclose(cleaned["TotalPrice"], expected_total, atol=0.01)
    corrected_count = int(mismatch.sum())
    cleaned.loc[mismatch, "TotalPrice"] = expected_total.loc[mismatch]
    return cleaned, corrected_count


def validate_dataset(dataframe: pd.DataFrame) -> dict[str, Any]:
    """Apply the final verification gate and return its metrics."""

    invalid_categories = {
        column: sorted(set(dataframe[column].dropna()) - allowed_values)
        for column, allowed_values in CATEGORY_RULES.items()
    }
    invalid_categories = {
        column: values for column, values in invalid_categories.items() if values
    }

    id_format_issues = {
        column: int(
            (~dataframe[column].astype("string").str.fullmatch(pattern, na=False)).sum()
        )
        for column, pattern in ID_PATTERNS.items()
    }
    id_format_issues = {
        column: count for column, count in id_format_issues.items() if count
    }

    date_text = dataframe["Date"].dt.strftime("%Y-%m-%d")
    invalid_dates = int(
        (
            dataframe["Date"].isna()
            | ~date_text.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False)
        ).sum()
    )

    report: dict[str, Any] = {
        "rows": int(len(dataframe)),
        "missing_values_remaining": int(dataframe.isna().sum().sum()),
        "duplicate_rows_remaining": int(dataframe.duplicated().sum()),
        "duplicate_order_ids_remaining": int(
            dataframe["OrderID"].duplicated(keep=False).sum()
        ),
        "duplicate_tracking_numbers_remaining": int(
            dataframe["TrackingNumber"].duplicated(keep=False).sum()
        ),
        "invalid_dates_remaining": invalid_dates,
        "id_format_issues_remaining": id_format_issues,
        "invalid_categories_remaining": invalid_categories,
        "total_price_mismatches_remaining": int(
            (
                dataframe["TotalPrice"]
                - dataframe["Quantity"] * dataframe["UnitPrice"]
            )
            .abs()
            .gt(0.01)
            .sum()
        ),
    }

    failed_checks = {
        key: value
        for key, value in report.items()
        if key != "rows" and value not in (0, {}, [])
    }
    if failed_checks:
        raise ValueError(f"Final validation failed: {failed_checks}")

    return report


def clean_dataset(dataframe: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run the complete cleaning pipeline and return data plus audit metrics."""

    before_report = analyze_dataset(dataframe)
    cleaned = standardize_text(dataframe)
    cleaned = handle_missing_values(cleaned)
    cleaned = convert_data_types(cleaned)
    cleaned, duplicate_report = remove_duplicates(cleaned)
    cleaned, total_prices_corrected = correct_total_price(cleaned)
    validation_report = validate_dataset(cleaned)

    audit_report = {
        "before_cleaning": before_report,
        "cleaning_operations": {
            "coupon_codes_filled_as_no_coupon": int(
                dataframe["CouponCode"].isna().sum()
            ),
            **duplicate_report,
            "total_prices_recalculated": total_prices_corrected,
            "date_output_format": "YYYY-MM-DD",
            "currency_precision": "2 decimal places",
        },
        "after_cleaning": validation_report,
    }
    return cleaned, audit_report


def save_outputs(
    dataframe: pd.DataFrame,
    audit_report: dict[str, Any],
    output_path: Path,
    report_path: Path,
) -> None:
    """Save the clean CSV and a machine-readable audit report."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    export_frame = dataframe.copy()
    export_frame["Date"] = export_frame["Date"].dt.strftime("%Y-%m-%d")
    export_frame.to_csv(output_path, index=False, float_format="%.2f")
    report_path.write_text(
        json.dumps(audit_report, indent=2),
        encoding="utf-8",
    )


def parse_arguments() -> argparse.Namespace:
    """Parse command-line file paths."""

    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Clean and validate the DecodeLabs order dataset."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=project_root / "data" / "raw_dataset.xlsx",
        help="Path to the raw Excel dataset.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=project_root / "data" / "cleaned_dataset.csv",
        help="Path for the cleaned CSV.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=project_root / "reports" / "quality_report.json",
        help="Path for the JSON audit report.",
    )
    return parser.parse_args()


def main() -> None:
    """Execute the pipeline from source file to validated outputs."""

    configure_logging()
    arguments = parse_arguments()
    raw_dataframe = load_dataset(arguments.input)
    cleaned_dataframe, audit_report = clean_dataset(raw_dataframe)
    save_outputs(
        cleaned_dataframe,
        audit_report,
        arguments.output,
        arguments.report,
    )

    LOGGER.info("Rows before cleaning: %s", len(raw_dataframe))
    LOGGER.info("Rows after cleaning: %s", len(cleaned_dataframe))
    LOGGER.info(
        "Missing values remaining: %s",
        audit_report["after_cleaning"]["missing_values_remaining"],
    )
    LOGGER.info(
        "Duplicate IDs remaining: %s",
        audit_report["after_cleaning"]["duplicate_order_ids_remaining"],
    )
    LOGGER.info(
        "Invalid dates remaining: %s",
        audit_report["after_cleaning"]["invalid_dates_remaining"],
    )
    LOGGER.info("Saved cleaned data to %s", arguments.output)


if __name__ == "__main__":
    main()
