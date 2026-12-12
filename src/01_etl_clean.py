"""Stage 1: Clean raw Olist CSVs, engineer SLA & Haversine features, and export star-schema tables."""

from pathlib import Path
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

EXTRA_CATEGORY_TRANSLATIONS = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "kitchen_appliances",
}


def haversine_km(
    lat1: pd.Series, lon1: pd.Series, lat2: pd.Series, lon2: pd.Series
) -> pd.Series:
    """Compute vectorized great-circle distance in kilometers."""
    r = 6371.0
    lat1_rad = np.radians(lat1)
    lon1_rad = np.radians(lon1)
    lat2_rad = np.radians(lat2)
    lon2_rad = np.radians(lon2)

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = (
        np.sin(dlat / 2.0) ** 2
        + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return r * c


def build_zip_coordinates(geo: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate geolocation by zip prefix using median lat/lng."""
    geo_clean = geo.dropna(
        subset=["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"]
    ).copy()
    return (
        geo_clean.groupby("geolocation_zip_code_prefix", as_index=False)
        .agg(
            lat=("geolocation_lat", "median"),
            lng=("geolocation_lng", "median"),
        )
    )


def build_dim_customers(customers: pd.DataFrame, zip_coords: pd.DataFrame) -> pd.DataFrame:
    dim = customers.merge(
        zip_coords,
        left_on="customer_zip_code_prefix",
        right_on="geolocation_zip_code_prefix",
        how="left",
    ).drop(columns=["geolocation_zip_code_prefix"])
    return dim.rename(columns={"lat": "customer_lat", "lng": "customer_lng"})


def build_dim_sellers(sellers: pd.DataFrame, zip_coords: pd.DataFrame) -> pd.DataFrame:
    dim = sellers.merge(
        zip_coords,
        left_on="seller_zip_code_prefix",
        right_on="geolocation_zip_code_prefix",
        how="left",
    ).drop(columns=["geolocation_zip_code_prefix"])
    return dim.rename(columns={"lat": "seller_lat", "lng": "seller_lng"})


def build_dim_products(
    products: pd.DataFrame, translations: pd.DataFrame
) -> pd.DataFrame:
    dim = products.merge(translations, on="product_category_name", how="left")
    dim["product_category_english"] = dim["product_category_name_english"].fillna(
        dim["product_category_name"].map(EXTRA_CATEGORY_TRANSLATIONS)
    )
    dim["product_category_name"] = dim["product_category_name"].fillna("unknown")
    dim["product_category_english"] = dim["product_category_english"].fillna("unknown")
    dim["product_volume_cm3"] = (
        dim["product_length_cm"] * dim["product_height_cm"] * dim["product_width_cm"]
    )
    return dim[
        [
            "product_id",
            "product_category_name",
            "product_category_english",
            "product_name_lenght",
            "product_description_lenght",
            "product_photos_qty",
            "product_weight_g",
            "product_length_cm",
            "product_height_cm",
            "product_width_cm",
            "product_volume_cm3",
        ]
    ]


def build_dim_date(orders: pd.DataFrame) -> pd.DataFrame:
    min_date = orders["order_purchase_timestamp"].min().normalize()
    max_date = max(
        orders["order_purchase_timestamp"].max(),
        orders["order_estimated_delivery_date"].max(),
    ).normalize()
    dates = pd.date_range(start=min_date, end=max_date, freq="D")
    dim = pd.DataFrame({"date_key": dates.date})
    dt = pd.Series(dates)
    dim["year"] = dt.dt.year
    dim["quarter"] = dt.dt.quarter
    dim["month"] = dt.dt.month
    dim["month_name"] = dt.dt.strftime("%b")
    dim["year_month"] = dt.dt.strftime("%Y-%m")
    dim["week_of_year"] = dt.dt.isocalendar().week.astype(int)
    dim["day_of_week"] = dt.dt.day_of_week + 1  # 1=Mon .. 7=Sun
    dim["day_name"] = dt.dt.strftime("%a")
    dim["is_weekend"] = (dt.dt.day_of_week >= 5).astype(int)
    return dim


def clean_reviews(reviews: pd.DataFrame) -> pd.DataFrame:
    df = reviews.copy()
    df["review_creation_date"] = pd.to_datetime(df["review_creation_date"])
    df["review_answer_timestamp"] = pd.to_datetime(df["review_answer_timestamp"])
    df = df.sort_values(
        ["review_id", "review_answer_timestamp"], ascending=[True, False]
    ).drop_duplicates(subset=["review_id"], keep="first")
    title_clean = df["review_comment_title"].fillna("").str.strip()
    msg_clean = df["review_comment_message"].fillna("").str.strip()
    df["has_comment"] = ((title_clean != "") | (msg_clean != "")).astype(int)
    df["full_review_text"] = (
        (title_clean + ". " + msg_clean).str.strip(". ").str.strip()
    )
    return df


def build_fact_orders(
    orders: pd.DataFrame,
    items: pd.DataFrame,
    payments: pd.DataFrame,
    reviews_clean: pd.DataFrame,
    dim_customers: pd.DataFrame,
    dim_sellers: pd.DataFrame,
) -> pd.DataFrame:
    # Order-level payments aggregation
    pay_sorted = payments.sort_values("payment_value", ascending=False)
    primary_pay = pay_sorted.drop_duplicates("order_id", keep="first")[
        ["order_id", "payment_type"]
    ].rename(columns={"payment_type": "primary_payment_type"})
    pay_agg = payments.groupby("order_id", as_index=False).agg(
        total_payment_value=("payment_value", "sum"),
        payment_installments_max=("payment_installments", "max"),
        payment_records_count=("payment_sequential", "count"),
    )
    pay_summary = pay_agg.merge(primary_pay, on="order_id", how="left")

    # Order-level items aggregation + primary seller (highest price item)
    items_sorted = items.sort_values(
        ["order_id", "price", "order_item_id"], ascending=[True, False, True]
    )
    primary_seller = items_sorted.drop_duplicates("order_id", keep="first")[
        ["order_id", "seller_id", "product_id"]
    ].rename(
        columns={
            "seller_id": "primary_seller_id",
            "product_id": "primary_product_id",
        }
    )
    items_agg = items.groupby("order_id", as_index=False).agg(
        item_count=("order_item_id", "count"),
        total_items_price=("price", "sum"),
        total_freight_value=("freight_value", "sum"),
    )
    items_agg["total_order_value"] = (
        items_agg["total_items_price"] + items_agg["total_freight_value"]
    )
    items_agg["freight_ratio"] = np.where(
        items_agg["total_items_price"] > 0,
        items_agg["total_freight_value"] / items_agg["total_items_price"],
        np.nan,
    )
    items_summary = items_agg.merge(primary_seller, on="order_id", how="left")

    # Latest review per order for order-level KPI joins
    order_review = (
        reviews_clean.sort_values("review_creation_date", ascending=False)
        .drop_duplicates("order_id", keep="first")[
            ["order_id", "review_id", "review_score", "has_comment"]
        ]
    )

    fact = (
        orders.merge(items_summary, on="order_id", how="left")
        .merge(pay_summary, on="order_id", how="left")
        .merge(order_review, on="order_id", how="left")
        .merge(
            dim_customers[["customer_id", "customer_state", "customer_lat", "customer_lng"]],
            on="customer_id",
            how="left",
        )
        .merge(
            dim_sellers[["seller_id", "seller_state", "seller_lat", "seller_lng"]],
            left_on="primary_seller_id",
            right_on="seller_id",
            how="left",
        )
        .drop(columns=["seller_id"])
    )

    fact["purchase_date"] = fact["order_purchase_timestamp"].dt.date
    fact["is_delivered"] = (
        (fact["order_status"] == "delivered")
        & fact["order_delivered_customer_date"].notna()
    ).astype(int)
    fact["is_canceled"] = fact["order_status"].isin(["canceled", "unavailable"]).astype(int)

    sec_per_day = 86400.0
    fact["actual_delivery_days"] = (
        fact["order_delivered_customer_date"] - fact["order_purchase_timestamp"]
    ).dt.total_seconds() / sec_per_day
    fact["estimated_delivery_days"] = (
        fact["order_estimated_delivery_date"] - fact["order_purchase_timestamp"]
    ).dt.total_seconds() / sec_per_day
    fact["delay_days"] = (
        fact["order_delivered_customer_date"] - fact["order_estimated_delivery_date"]
    ).dt.total_seconds() / sec_per_day
    fact["seller_prep_days"] = (
        fact["order_delivered_carrier_date"] - fact["order_approved_at"]
    ).dt.total_seconds() / sec_per_day

    fact["is_late"] = np.where(
        fact["is_delivered"] == 1,
        (fact["delay_days"] > 0).astype(float),
        np.nan,
    )
    fact["same_state_flag"] = np.where(
        fact["customer_state"].notna() & fact["seller_state"].notna(),
        (fact["customer_state"] == fact["seller_state"]).astype(float),
        np.nan,
    )
    fact["seller_to_buyer_km"] = haversine_km(
        fact["seller_lat"],
        fact["seller_lng"],
        fact["customer_lat"],
        fact["customer_lng"],
    )

    return fact.drop(columns=["customer_lat", "customer_lng", "seller_lat", "seller_lng"])


def build_fact_order_items(items: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    df = items.copy()
    df["shipping_limit_date"] = pd.to_datetime(df["shipping_limit_date"])
    df["item_total_value"] = df["price"] + df["freight_value"]
    df["freight_ratio"] = np.where(
        df["price"] > 0, df["freight_value"] / df["price"], np.nan
    )
    order_meta = orders[["order_id", "order_status", "order_purchase_timestamp"]].copy()
    order_meta["purchase_date"] = order_meta["order_purchase_timestamp"].dt.date
    return df.merge(
        order_meta[["order_id", "order_status", "purchase_date"]],
        on="order_id",
        how="left",
    )


def run_etl() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading raw Olist CSV files...")

    ts_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    orders = pd.read_csv(RAW_DIR / "olist_orders_dataset.csv", parse_dates=ts_cols)
    items = pd.read_csv(RAW_DIR / "olist_order_items_dataset.csv")
    payments = pd.read_csv(RAW_DIR / "olist_order_payments_dataset.csv")
    reviews = pd.read_csv(RAW_DIR / "olist_order_reviews_dataset.csv")
    customers = pd.read_csv(RAW_DIR / "olist_customers_dataset.csv")
    sellers = pd.read_csv(RAW_DIR / "olist_sellers_dataset.csv")
    products = pd.read_csv(RAW_DIR / "olist_products_dataset.csv")
    geo = pd.read_csv(RAW_DIR / "olist_geolocation_dataset.csv")
    translations = pd.read_csv(RAW_DIR / "product_category_name_translation.csv")

    print("Building dimension and fact tables...")
    zip_coords = build_zip_coordinates(geo)
    dim_customers = build_dim_customers(customers, zip_coords)
    dim_sellers = build_dim_sellers(sellers, zip_coords)
    dim_products = build_dim_products(products, translations)
    dim_date = build_dim_date(orders)
    reviews_clean = clean_reviews(reviews)
    fact_orders = build_fact_orders(
        orders, items, payments, reviews_clean, dim_customers, dim_sellers
    )
    fact_order_items = build_fact_order_items(items, orders)

    outputs = {
        "dim_customers.csv": dim_customers,
        "dim_sellers.csv": dim_sellers,
        "dim_products.csv": dim_products,
        "dim_date.csv": dim_date,
        "fact_orders.csv": fact_orders,
        "fact_order_items.csv": fact_order_items,
        "reviews_clean.csv": reviews_clean,
    }

    for filename, df in outputs.items():
        out_path = PROCESSED_DIR / filename
        df.to_csv(out_path, index=False)
        print(f"  Saved {filename:22s} -> {len(df):,} rows, {df.shape[1]} cols")

    delivered = fact_orders[fact_orders["is_delivered"] == 1]
    late_rate = delivered["is_late"].mean()
    avg_delay = delivered.loc[delivered["is_late"] == 1, "delay_days"].mean()
    print("\n=== Stage 1 ETL Validation Summary ===")
    print(f"Total orders:               {len(fact_orders):,}")
    print(f"Delivered orders:           {len(delivered):,}")
    print(f"Late delivery rate:         {late_rate:.2%}")
    print(f"Avg delay (late orders):    {avg_delay:.2f} days")
    print(f"Median seller-buyer dist:   {fact_orders['seller_to_buyer_km'].median():.1f} km")
    print(f"Clean reviews w/ comments:  {reviews_clean['has_comment'].sum():,}")


if __name__ == "__main__":
    run_etl()
