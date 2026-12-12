"""Stage 5: Create PostgreSQL database, apply Star Schema DDL, load all 10 tables, and create BI views."""

import os
from pathlib import Path
from dotenv import load_dotenv
import pandas as pd
import psycopg2
from psycopg2 import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"

# Load order strictly respects foreign key dependencies
TABLE_LOAD_ORDER = [
    ("dim_customers", "dim_customers.csv"),
    ("dim_sellers", "dim_sellers.csv"),
    ("dim_products", "dim_products.csv"),
    ("dim_date", "dim_date.csv"),
    ("fact_orders", "fact_orders.csv"),
    ("fact_order_items", "fact_order_items.csv"),
    ("dim_review_enriched", "dim_review_enriched.csv"),
    ("fact_delivery_risk", "fact_delivery_risk.csv"),
    ("fact_anomalies", "fact_anomalies.csv"),
    ("model_driver_summary", "model_driver_summary.csv"),
]


def get_pg_config() -> dict[str, str]:
    load_dotenv(PROJECT_ROOT / ".env")
    return {
        "host": os.getenv("PG_HOST", "localhost"),
        "port": os.getenv("PG_PORT", "5432"),
        "dbname": os.getenv("PG_DB", "olist_analytics"),
        "user": os.getenv("PG_USER", "postgres"),
        "password": os.getenv("PG_PASSWORD", ""),
    }


def ensure_database_exists(cfg: dict[str, str]) -> None:
    conn = psycopg2.connect(
        host=cfg["host"],
        port=cfg["port"],
        dbname="postgres",
        user=cfg["user"],
        password=cfg["password"],
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (cfg["dbname"],))
            if cur.fetchone() is None:
                print(f"Creating PostgreSQL database '{cfg['dbname']}'...")
                cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cfg["dbname"])))
            else:
                print(f"PostgreSQL database '{cfg['dbname']}' already exists.")
    finally:
        conn.close()


def execute_sql_file(conn, path: Path) -> None:
    print(f"Executing {path.name}...")
    sql_text = path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql_text)
    conn.commit()


def load_tables_with_copy(conn) -> None:
    print("\nLoading tables via PostgreSQL COPY...")
    for table_name, csv_name in TABLE_LOAD_ORDER:
        csv_path = PROCESSED_DIR / csv_name
        with conn.cursor() as cur, open(csv_path, "r", encoding="utf-8") as f:
            cur.copy_expert(
                f"COPY {table_name} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '')",
                f,
            )
            cur.execute(f"SELECT COUNT(*) FROM {table_name};")
            row_count = cur.fetchone()[0]
        conn.commit()
        print(f"  Loaded {table_name:22s} -> {row_count:,} rows")


def run_verification_queries(conn) -> None:
    print("\n=== Stage 5 PostgreSQL Verification Summary ===")

    queries = {
        "Late Delivery vs. Review Score Impact": """
            SELECT
                CASE WHEN is_late = 1 THEN 'Late' WHEN is_late = 0 THEN 'On-Time' ELSE 'Not Delivered' END AS status,
                COUNT(*) AS orders,
                ROUND(AVG(review_score)::NUMERIC, 2) AS avg_score,
                ROUND(SUM(CASE WHEN review_score = 1 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(review_score), 0), 2) AS one_star_pct
            FROM vw_executive_orders
            GROUP BY 1
            ORDER BY orders DESC;
        """,
        "Customer RFM Segments (from vw_customer_rfm)": """
            SELECT
                rfm_segment,
                COUNT(*) AS customers,
                ROUND(AVG(monetary)::NUMERIC, 2) AS avg_ltv,
                ROUND(SUM(monetary)::NUMERIC, 2) AS total_gmv
            FROM vw_customer_rfm
            GROUP BY rfm_segment
            ORDER BY total_gmv DESC;
        """,
        "Reporting Views Row Counts": """
            SELECT 'vw_executive_orders' AS view_name, COUNT(*) AS rows FROM vw_executive_orders
            UNION ALL SELECT 'vw_seller_scorecard', COUNT(*) FROM vw_seller_scorecard
            UNION ALL SELECT 'vw_customer_rfm', COUNT(*) FROM vw_customer_rfm
            UNION ALL SELECT 'vw_anomaly_alerts', COUNT(*) FROM vw_anomaly_alerts
            UNION ALL SELECT 'vw_monthly_kpis', COUNT(*) FROM vw_monthly_kpis;
        """,
    }

    for title, q in queries.items():
        print(f"\n-- {title} --")
        with conn.cursor() as cur:
            cur.execute(q)
            cols = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
        print(pd.DataFrame(rows, columns=cols).to_string(index=False))


def main() -> None:
    cfg = get_pg_config()
    ensure_database_exists(cfg)

    conn = psycopg2.connect(**cfg)
    try:
        execute_sql_file(conn, SQL_DIR / "01_schema_ddl.sql")
        load_tables_with_copy(conn)
        execute_sql_file(conn, SQL_DIR / "05_reporting_views.sql")
        run_verification_queries(conn)
    finally:
        conn.close()

    print("\nPostgreSQL Star Schema & BI Views loaded and verified successfully!")


if __name__ == "__main__":
    main()
