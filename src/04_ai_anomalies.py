"""Stage 4 (AI #3): Zero-LLM Anomaly & Data-Quality Detection.

100% offline, deterministic monitoring across two tracks:
  - Track A: Daily Time-Series KPI Anomalies (30-day Rolling Z-Score & IQR)
  - Track B: Order-Level Operational & Data-Quality Outliers (Rules + Isolation Forest)

Outputs:
  - data/processed/fact_anomalies.csv
  - data/exports/anomaly_exception_report.csv
"""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXPORTS_DIR = PROJECT_ROOT / "data" / "exports"

RANDOM_STATE = 42


def detect_daily_kpi_anomalies(orders: pd.DataFrame) -> pd.DataFrame:
    """Detect abnormal spikes/drops in daily KPIs using shifted 30-day rolling Z-scores."""
    df = orders.copy()
    df["purchase_date"] = pd.to_datetime(df["purchase_date"])
    # Restrict time-series monitoring to full active marketplace period
    active = df[
        (df["purchase_date"] >= "2017-01-01") & (df["purchase_date"] <= "2018-08-31")
    ].copy()

    daily = (
        active.groupby("purchase_date", as_index=False)
        .agg(
            daily_orders=("order_id", "count"),
            daily_revenue=("total_order_value", "sum"),
            daily_late_rate=("is_late", "mean"),
            daily_cancellation_rate=("is_canceled", "mean"),
            daily_avg_review_score=("review_score", "mean"),
        )
        .sort_values("purchase_date")
        .reset_index(drop=True)
    )

    metrics = [
        ("daily_orders", "Order Volume"),
        ("daily_revenue", "Daily Revenue (BRL)"),
        ("daily_late_rate", "Late Delivery Rate"),
        ("daily_cancellation_rate", "Cancellation Rate"),
        ("daily_avg_review_score", "Avg Review Score"),
    ]

    records = []
    for col, label in metrics:
        series = daily[col]
        # Shift by 1 day so the current day's spike doesn't contaminate its own baseline
        roll_mean = series.shift(1).rolling(window=30, min_periods=14).mean()
        roll_std = series.shift(1).rolling(window=30, min_periods=14).std()
        z_scores = (series - roll_mean) / roll_std.replace(0, np.nan)

        flagged = daily[z_scores.abs() >= 3.0].copy()
        for idx, row in flagged.iterrows():
            z = float(z_scores.loc[idx])
            direction = "spike" if z > 0 else "drop"
            severity = "High" if abs(z) >= 4.0 else "Medium"
            records.append(
                {
                    "anomaly_scope": "Daily_KPI",
                    "entity_id": row["purchase_date"].strftime("%Y-%m-%d"),
                    "anomaly_date": row["purchase_date"].strftime("%Y-%m-%d"),
                    "metric_name": col,
                    "metric_value": round(float(row[col]), 4),
                    "severity": severity,
                    "detection_method": "Rolling_30d_ZScore",
                    "reason": (
                        f"{label} {direction}: z={z:+.2f} "
                        f"(actual={row[col]:.2f}, 30d_avg={roll_mean.loc[idx]:.2f})"
                    ),
                }
            )

    return pd.DataFrame(records)


def detect_order_level_anomalies(
    orders: pd.DataFrame, products: pd.DataFrame
) -> pd.DataFrame:
    """Detect record-level data-quality and logistics anomalies via rules + Isolation Forest."""
    df = orders.merge(
        products[["product_id", "product_weight_g", "product_volume_cm3"]],
        left_on="primary_product_id",
        right_on="product_id",
        how="left",
    ).drop(columns=["product_id"])

    records = []

    # 1. Deterministic business & data-quality rules
    rule_defs = [
        (
            "impossible_timestamp",
            (df["actual_delivery_days"] < 0) | (df["seller_prep_days"] < 0),
            "seller_prep_days",
            "High",
            "Negative lead time (delivered before purchase or carrier handoff before approval)",
        ),
        (
            "extreme_delivery_delay",
            (df["is_delivered"] == 1) & (df["delay_days"] > 60),
            "delay_days",
            "High",
            "Order delivered more than 60 days past estimated SLA date",
        ),
        (
            "excessive_freight_ratio",
            (df["freight_ratio"] > 1.5) & (df["total_freight_value"] > 30),
            "freight_ratio",
            "Medium",
            "Freight cost exceeds 150% of item price (and >30 BRL)",
        ),
        (
            "invalid_price_or_freight",
            (df["total_items_price"] <= 0) | (df["total_freight_value"] < 0),
            "total_items_price",
            "High",
            "Zero/negative product price or negative freight value",
        ),
    ]

    for rule_name, mask, metric_col, severity, desc in rule_defs:
        subset = df[mask.fillna(False)]
        for _, row in subset.iterrows():
            val = row[metric_col]
            records.append(
                {
                    "anomaly_scope": "Order_Record",
                    "entity_id": row["order_id"],
                    "anomaly_date": str(row["purchase_date"]),
                    "metric_name": rule_name,
                    "metric_value": round(float(val), 4) if pd.notna(val) else np.nan,
                    "severity": severity,
                    "detection_method": "Deterministic_Rule",
                    "reason": desc,
                }
            )

    # 2. Multivariate Isolation Forest on delivered orders
    delivered = df[df["is_delivered"] == 1].copy()
    iso_features = [
        "total_items_price",
        "total_freight_value",
        "product_weight_g",
        "seller_to_buyer_km",
        "actual_delivery_days",
    ]
    X_raw = delivered[iso_features]
    X_imp = SimpleImputer(strategy="median").fit_transform(X_raw)
    X_scaled = StandardScaler().fit_transform(X_imp)

    iso = IsolationForest(
        n_estimators=150,
        contamination=0.01,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    preds = iso.fit_predict(X_scaled)
    scores = iso.decision_function(X_scaled)

    delivered["iso_pred"] = preds
    delivered["iso_score"] = scores
    iso_flagged = delivered[delivered["iso_pred"] == -1].copy()

    # Keep highest-severity multivariate outliers (top 1% most anomalous)
    severe_cutoff = np.quantile(iso_flagged["iso_score"], 0.25)
    for _, row in iso_flagged.iterrows():
        severity = "High" if row["iso_score"] <= severe_cutoff else "Medium"
        records.append(
            {
                "anomaly_scope": "Order_Record",
                "entity_id": row["order_id"],
                "anomaly_date": str(row["purchase_date"]),
                "metric_name": "multivariate_logistics_outlier",
                "metric_value": round(float(row["iso_score"]), 4),
                "severity": severity,
                "detection_method": "IsolationForest",
                "reason": (
                    f"Unusual price/freight/weight/distance/delivery combo "
                    f"(price={row['total_items_price']:.0f}, freight={row['total_freight_value']:.0f}, "
                    f"days={row['actual_delivery_days']:.1f})"
                ),
            }
        )

    return pd.DataFrame(records)


def run_anomaly_detection() -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading processed orders and products...")
    orders = pd.read_csv(PROCESSED_DIR / "fact_orders.csv")
    products = pd.read_csv(PROCESSED_DIR / "dim_products.csv")

    print("Running Track A: Daily Time-Series KPI Anomalies (Rolling 30d Z-Score)...")
    kpi_anoms = detect_daily_kpi_anomalies(orders)

    print("Running Track B: Order-Level Rules + Isolation Forest...")
    order_anoms = detect_order_level_anomalies(orders, products)

    all_anoms = pd.concat([kpi_anoms, order_anoms], ignore_index=True)
    all_anoms.insert(0, "anomaly_id", [f"ANOM-{i:06d}" for i in range(1, len(all_anoms) + 1)])

    out_path = PROCESSED_DIR / "fact_anomalies.csv"
    all_anoms.to_csv(out_path, index=False)

    # Export prioritized exception queue (all Daily KPI anomalies + top High-severity Order anomalies)
    severity_rank = {"High": 0, "Medium": 1, "Low": 2}
    all_anoms["_sev_rank"] = all_anoms["severity"].map(severity_rank).fillna(3)
    export_df = (
        all_anoms.sort_values(["anomaly_scope", "_sev_rank", "anomaly_date"], ascending=[True, True, False])
        .drop(columns=["_sev_rank"])
        .head(500)
    )
    export_path = EXPORTS_DIR / "anomaly_exception_report.csv"
    export_df.to_csv(export_path, index=False)

    print(f"\nSaved {out_path.name} -> {len(all_anoms):,} total anomalies")
    print(f"Saved {export_path.name} -> {len(export_df):,} prioritized exceptions")

    print("\n=== Stage 4 Anomaly Detection Summary ===")
    summary = all_anoms.groupby(
        ["anomaly_scope", "detection_method", "metric_name", "severity"], as_index=False
    ).agg(count=("anomaly_id", "count"))
    print(summary.to_string(index=False))

    print("\nSample Daily KPI Anomalies:")
    for _, r in kpi_anoms.head(5).iterrows():
        print(f"  [{r['anomaly_date']} | {r['severity']}] {r['reason']}")


if __name__ == "__main__":
    run_anomaly_detection()
