"""Stage 3 (AI #2): Pre-shipment Late-Delivery Risk Predictor (LightGBM & Logistic Regression).

Trains strictly on Olist's historical `is_late` ground truth using only features known at
purchase/approval time (no post-shipment leakage). Outputs:
  - data/processed/fact_delivery_risk.csv
  - data/processed/model_driver_summary.csv
  - data/exports/high_risk_sellers_action_list.csv
"""

from pathlib import Path
import warnings
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

warnings.filterwarnings("ignore", category=UserWarning)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXPORTS_DIR = PROJECT_ROOT / "data" / "exports"

SPLIT_DATE = "2018-05-01"
RANDOM_STATE = 42


def engineer_pre_shipment_features(
    orders: pd.DataFrame, products: pd.DataFrame
) -> pd.DataFrame:
    """Create strictly pre-shipment features with chronological seller history."""
    df = orders.merge(
        products[
            [
                "product_id",
                "product_category_english",
                "product_weight_g",
                "product_volume_cm3",
            ]
        ],
        left_on="primary_product_id",
        right_on="product_id",
        how="left",
    ).drop(columns=["product_id"])

    df["order_purchase_timestamp"] = pd.to_datetime(df["order_purchase_timestamp"])
    df = df.sort_values("order_purchase_timestamp").reset_index(drop=True)

    df["purchase_month"] = df["order_purchase_timestamp"].dt.month
    df["purchase_dayofweek"] = df["order_purchase_timestamp"].dt.day_of_week + 1

    # Chronological expanding seller historical late rate (strictly past orders, Bayesian smoothed)
    global_late_prior = df.loc[df["is_delivered"] == 1, "is_late"].mean()
    prior_weight = 10.0

    is_deliv_late = df["is_late"].fillna(0.0)
    is_deliv_flag = (df["is_delivered"] == 1).astype(float)

    cum_late = is_deliv_late.groupby(df["primary_seller_id"]).cumsum() - is_deliv_late
    cum_cnt = is_deliv_flag.groupby(df["primary_seller_id"]).cumsum() - is_deliv_flag

    df["seller_hist_orders"] = cum_cnt.fillna(0.0)
    df["seller_hist_late_rate"] = (
        cum_late.fillna(0.0) + prior_weight * global_late_prior
    ) / (df["seller_hist_orders"] + prior_weight)

    return df


def assign_primary_driver(df: pd.DataFrame) -> pd.Series:
    """Assign a human-readable primary operational risk driver per order."""
    conditions = [
        df["seller_hist_late_rate"] >= 0.18,
        df["seller_to_buyer_km"] >= 1200,
        df["estimated_delivery_days"] <= 12,
        df["product_weight_g"] >= 5000,
        df["customer_state"].isin(["AL", "MA", "PI", "CE", "SE", "RJ", "BA", "PA"]),
        df["freight_ratio"] >= 0.45,
    ]
    labels = [
        "High Seller Historical Late Rate",
        "Long Distance Route (>=1,200 km)",
        "Tight Estimated SLA (<=12 days)",
        "Heavy / Bulky Product (>=5 kg)",
        "High-Delay Destination State",
        "High Freight-to-Price Ratio",
    ]
    return pd.Series(np.select(conditions, labels, default="Standard / Multi-Factor"), index=df.index)


def run_delivery_risk_model() -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading processed orders and products...")
    orders = pd.read_csv(PROCESSED_DIR / "fact_orders.csv")
    products = pd.read_csv(PROCESSED_DIR / "dim_products.csv")

    df = engineer_pre_shipment_features(orders, products)

    num_cols = [
        "seller_to_buyer_km",
        "same_state_flag",
        "product_weight_g",
        "product_volume_cm3",
        "total_items_price",
        "total_freight_value",
        "freight_ratio",
        "item_count",
        "estimated_delivery_days",
        "purchase_month",
        "purchase_dayofweek",
        "seller_hist_orders",
        "seller_hist_late_rate",
    ]
    cat_cols = [
        "customer_state",
        "seller_state",
        "product_category_english",
        "primary_payment_type",
    ]
    for col in cat_cols:
        df[col] = df[col].fillna("unknown").astype(str)

    delivered_mask = (df["is_delivered"] == 1) & df["is_late"].notna()
    train_mask = delivered_mask & (df["order_purchase_timestamp"] < SPLIT_DATE)
    test_mask = delivered_mask & (df["order_purchase_timestamp"] >= SPLIT_DATE)

    X_train = df.loc[train_mask, num_cols + cat_cols]
    y_train = df.loc[train_mask, "is_late"].astype(int)
    X_test = df.loc[test_mask, num_cols + cat_cols]
    y_test = df.loc[test_mask, "is_late"].astype(int)

    print(
        f"Time-based split ({SPLIT_DATE}): "
        f"Train={len(X_train):,} (late={y_train.mean():.2%}) | "
        f"Test={len(X_test):,} (late={y_test.mean():.2%})"
    )

    # 1. Baseline: Interpretable Logistic Regression
    lr_pre = ColumnTransformer(
        [
            (
                "num",
                Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]),
                num_cols,
            ),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", min_frequency=30),
                cat_cols,
            ),
        ]
    )
    lr_pipe = Pipeline(
        [("pre", lr_pre), ("clf", LogisticRegression(max_iter=500, alpha=2.0, random_state=RANDOM_STATE))]
    )
    lr_pipe.fit(X_train, y_train)
    lr_probs = lr_pipe.predict_proba(X_test)[:, 1]
    lr_auc = roc_auc_score(y_test, lr_probs)
    lr_pr = average_precision_score(y_test, lr_probs)

    # 2. Primary Model: LightGBM (native categorical handling)
    lgb_df = df[num_cols + cat_cols].copy()
    for col in cat_cols:
        lgb_df[col] = lgb_df[col].astype("category")

    X_train_lgb = lgb_df.loc[train_mask]
    X_test_lgb = lgb_df.loc[test_mask]

    lgb_params = {
        "n_estimators": 250,
        "learning_rate": 0.05,
        "num_leaves": 31,
        "max_depth": 6,
        "min_child_samples": 50,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "random_state": RANDOM_STATE,
        "verbose": -1,
    }
    lgb_model = LGBMClassifier(**lgb_params)
    lgb_model.fit(X_train_lgb, y_train)
    lgb_probs = lgb_model.predict_proba(X_test_lgb)[:, 1]
    lgb_auc = roc_auc_score(y_test, lgb_probs)
    lgb_pr = average_precision_score(y_test, lgb_probs)

    # Top-decile lift on holdout set
    top10_cut = np.quantile(lgb_probs, 0.90)
    top10_late_rate = y_test[lgb_probs >= top10_cut].mean()
    lift_top10 = top10_late_rate / max(y_test.mean(), 1e-6)

    print("\n=== Holdout Evaluation Metrics ===")
    print(f"Logistic Regression -> ROC-AUC: {lr_auc:.4f} | PR-AUC: {lr_pr:.4f}")
    print(f"LightGBM            -> ROC-AUC: {lgb_auc:.4f} | PR-AUC: {lgb_pr:.4f}")
    print(
        f"LightGBM Top-10% Risk Capture -> Late Rate: {top10_late_rate:.2%} "
        f"({lift_top10:.2f}x lift over {y_test.mean():.2%} baseline)"
    )

    # Generate leak-free probabilities for all 99,441 orders:
    # - 5-fold out-of-fold predictions for train rows
    # - Holdout model predictions for test & non-delivered rows
    all_probs = np.zeros(len(df), dtype=float)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    train_positions = np.where(train_mask)[0]
    for fold_tr, fold_val in skf.split(X_train_lgb, y_train):
        m = LGBMClassifier(**lgb_params)
        m.fit(X_train_lgb.iloc[fold_tr], y_train.iloc[fold_tr])
        all_probs[train_positions[fold_val]] = m.predict_proba(X_train_lgb.iloc[fold_val])[:, 1]

    non_train_mask = ~train_mask
    all_probs[non_train_mask] = lgb_model.predict_proba(lgb_df.loc[non_train_mask])[:, 1]

    df["late_probability"] = np.round(all_probs, 4)
    df["risk_tier"] = pd.cut(
        df["late_probability"],
        bins=[-0.01, 0.08, 0.20, 1.01],
        labels=["Low", "Medium", "High"],
    ).astype(str)
    df["dataset_split"] = np.where(
        train_mask, "train_oof", np.where(test_mask, "holdout_test", "not_delivered")
    )
    df["primary_risk_driver"] = assign_primary_driver(df)
    df["revenue_at_risk"] = np.round(
        df["total_order_value"].fillna(0.0) * df["late_probability"], 2
    )

    # Export fact_delivery_risk.csv
    risk_cols = [
        "order_id",
        "primary_seller_id",
        "purchase_date",
        "dataset_split",
        "late_probability",
        "risk_tier",
        "primary_risk_driver",
        "total_order_value",
        "revenue_at_risk",
        "is_late",
    ]
    risk_out = PROCESSED_DIR / "fact_delivery_risk.csv"
    df[risk_cols].to_csv(risk_out, index=False)

    # Export model_driver_summary.csv
    importances = pd.DataFrame(
        {
            "feature": num_cols + cat_cols,
            "gain_importance": lgb_model.booster_.feature_importance(importance_type="gain"),
            "split_importance": lgb_model.booster_.feature_importance(importance_type="split"),
        }
    ).sort_values("gain_importance", ascending=False)
    importances["gain_share_pct"] = (
        importances["gain_importance"] / importances["gain_importance"].sum() * 100
    ).round(2)
    driver_out = PROCESSED_DIR / "model_driver_summary.csv"
    importances.to_csv(driver_out, index=False)

    # Export high_risk_sellers_action_list.csv for Stage 7 Excel
    seller_actions = (
        df.dropna(subset=["primary_seller_id"])
        .groupby(["primary_seller_id", "seller_state"], as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            high_risk_orders=("risk_tier", lambda s: int((s == "High").sum())),
            avg_late_prob=("late_probability", "mean"),
            actual_late_rate=("is_late", "mean"),
            total_gmv=("total_order_value", "sum"),
            total_revenue_at_risk=("revenue_at_risk", "sum"),
            top_driver=("primary_risk_driver", lambda s: s.mode().iloc[0]),
        )
    )
    seller_actions = (
        seller_actions[seller_actions["total_orders"] >= 20]
        .sort_values(["total_revenue_at_risk", "high_risk_orders"], ascending=False)
        .head(150)
    )
    seller_actions["avg_late_prob"] = seller_actions["avg_late_prob"].round(4)
    seller_actions["actual_late_rate"] = seller_actions["actual_late_rate"].round(4)
    seller_actions["total_gmv"] = seller_actions["total_gmv"].round(2)
    seller_actions["total_revenue_at_risk"] = seller_actions["total_revenue_at_risk"].round(2)

    action_out = EXPORTS_DIR / "high_risk_sellers_action_list.csv"
    seller_actions.to_csv(action_out, index=False)

    print(f"\nSaved {risk_out.name} -> {len(df):,} rows")
    print(f"Saved {driver_out.name} -> {len(importances)} features")
    print(f"Saved {action_out.name} -> {len(seller_actions)} prioritized sellers")

    print("\nRisk Tier Distribution (All Orders):")
    tier_summary = df.groupby("risk_tier", as_index=False).agg(
        orders=("order_id", "count"),
        actual_late_rate=("is_late", "mean"),
        total_revenue=("total_order_value", "sum"),
    )
    print(tier_summary.to_string(index=False))

    print("\nTop 8 Pre-Shipment Risk Drivers (LightGBM Gain Share %):")
    print(importances[["feature", "gain_share_pct"]].head(8).to_string(index=False))


if __name__ == "__main__":
    run_delivery_risk_model()
