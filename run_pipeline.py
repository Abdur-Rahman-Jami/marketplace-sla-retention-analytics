"""Master runner for the E-Commerce Delivery SLA & Customer Retention Analytics Pipeline.

Usage:
    python run_pipeline.py              # Runs all stages (0 -> 5 + Excel Stage 7)
    python run_pipeline.py --skip-nlp   # Skips Stage 2 NLP if dim_review_enriched.csv already exists
"""

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent


def run_step(label: str, script_rel_path: str) -> None:
    print(f"\n{'=' * 70}\n>>> {label} ({script_rel_path})\n{'=' * 70}", flush=True)
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / script_rel_path)],
        cwd=PROJECT_ROOT,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"Step failed ({script_rel_path}) with exit code {result.returncode}.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the end-to-end E-Commerce SLA & Retention Analytics pipeline."
    )
    parser.add_argument(
        "--skip-nlp",
        action="store_true",
        help="Skip Stage 2 pretrained NLP if data/processed/dim_review_enriched.csv already exists.",
    )
    args = parser.parse_args()

    steps = [
        ("Stage 0: Audit Raw Olist CSVs", "src/00_audit_raw_data.py"),
        ("Stage 1: Python ETL & Haversine SLA Features", "src/01_etl_clean.py"),
        ("Stage 2: AI #1 Pretrained Multilingual Review NLP", "src/02_ai_review_nlp.py"),
        ("Stage 3: AI #2 Pre-Shipment Late-Delivery Risk Model", "src/03_ai_delivery_risk.py"),
        ("Stage 4: AI #3 Zero-LLM Anomaly & Data-Quality Detection", "src/04_ai_anomalies.py"),
        ("Stage 5: Load PostgreSQL Star Schema & BI Views", "src/05_load_postgres.py"),
        ("Stage 7: Generate Executive Excel Workbook", "src/06_build_excel_workbook.py"),
    ]

    for label, script in steps:
        if args.skip_nlp and script == "src/02_ai_review_nlp.py":
            enriched_path = PROJECT_ROOT / "data" / "processed" / "dim_review_enriched.csv"
            if enriched_path.exists():
                print(f"\n>>> Skipping Stage 2 NLP (--skip-nlp; found {enriched_path.name})")
                continue
        run_step(label, script)

    print("\nAll automated pipeline stages completed successfully!")
    print("Open powerbi/ecommerce_sla_dashboard.pbix and click Refresh to update Power BI visuals.")


if __name__ == "__main__":
    main()
