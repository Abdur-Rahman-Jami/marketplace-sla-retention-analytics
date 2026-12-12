"""Stage 0: Verify the 9 Olist CSV files in data/raw/ and print a quick schema audit."""

from pathlib import Path
import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

EXPECTED_FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
]


def audit_raw_data() -> int:
    print(f"Checking raw data directory: {RAW_DIR}\n")
    missing = [name for name in EXPECTED_FILES if not (RAW_DIR / name).exists()]

    if missing:
        print("MISSING FILES:")
        for name in missing:
            print(f"  - {name}")
        print(
            "\nDownload the Olist Brazilian E-Commerce dataset from Kaggle "
            "(olistbr/brazilian-ecommerce) and extract all 9 CSVs into data/raw/."
        )
        return 1

    print("All 9 Olist CSV files found!\n")
    summary_rows = []
    for name in EXPECTED_FILES:
        path = RAW_DIR / name
        df = pd.read_csv(path)
        null_cols = int((df.isna().sum() > 0).sum())
        dup_rows = int(df.duplicated().sum())
        summary_rows.append(
            {
                "file": name,
                "rows": len(df),
                "columns": df.shape[1],
                "cols_with_nulls": null_cols,
                "exact_duplicate_rows": dup_rows,
            }
        )

    summary_df = pd.DataFrame(summary_rows)
    print(summary_df.to_string(index=False))

    orders = pd.read_csv(
        RAW_DIR / "olist_orders_dataset.csv",
        parse_dates=["order_purchase_timestamp"],
    )
    print(
        f"\nOrder date range: {orders['order_purchase_timestamp'].min()} "
        f"to {orders['order_purchase_timestamp'].max()}"
    )
    print("\nOrder status counts:")
    print(orders["order_status"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(audit_raw_data())
