# End-to-End Data Analyst Portfolio Pipeline
**Project Title:** E-Commerce Delivery SLA, Seller Performance & Customer Retention Analytics  
**Repository Name Idea:** `ecommerce-sla-retention-analytics`  
**Dataset:** Olist Brazilian E-Commerce Public Dataset (Kaggle — 9 real relational CSV tables, ~100k orders)  
**Core Analytics Stack:** Python • PostgreSQL (optional zero-server alternative: DuckDB) • Power BI Desktop • Advanced Excel  
**Offline AI Stack (Zero-LLM / No API Keys):** Pretrained Multilingual NLP • LightGBM / Logistic Regression Risk Scoring • Statistical + Isolation Forest Anomaly Detection  

---

## 1. Architecture Overview

```text
Kaggle Raw CSVs (9 Tables)
   │
   ▼
[Stage 0–1] Python ETL & Cleaning
   ├─► Validates timestamps, types, duplicates, nulls
   ├─► Computes Haversine distance (seller_zip → customer_zip) & delivery SLA metrics
   └─► Outputs clean star-schema CSV/Parquet files
         │
         ├──► [Stage 2 | AI #1] Pretrained NLP (Review Sentiment & Complaint Themes)
         ├──► [Stage 3 | AI #2] Late-Delivery Risk Scoring (LightGBM / Logistic Regression)
         └──► [Stage 4 | AI #3] Zero-LLM Anomaly Detection (Rolling Z-Score + Isolation Forest)
               │
               ▼
[Stage 5] PostgreSQL Star Schema Warehouse + SQL Analytics
   ├─► Tables: fact_orders, fact_order_items, fact_delivery_risk, fact_anomalies,
   │           dim_customers, dim_products, dim_sellers, dim_date, dim_review_enriched
   └─► SQL Scripts: CTEs, joins, window functions, RFM, cohort retention, seller scorecards, views
         │
         ├──► [Stage 6] Power BI Desktop (3-Page Interactive Executive Dashboard + DAX)
         └──► [Stage 7] Advanced Excel (Power Query, PivotTables, XLOOKUP, What-If Simulator, Action Lists)
               │
               ▼
[Stage 8] GitHub & CV Packaging (README, architecture diagram, screenshots, business recommendations)
```

---

## 2. Windows Local Software Installation Checklist

Install these applications on Windows before starting **Stage 0**. *(Nothing has been installed yet.)*

| Tool | Purpose | Where to Get It | Verify Installation (PowerShell) |
| :--- | :--- | :--- | :--- |
| **Python 3.11+** | Data cleaning, EDA, AI modules, DB loading | `python.org/downloads` *(check "Add Python to PATH")* | `python --version` |
| **Git** | Version control & GitHub publishing | `git-scm.com/download/win` | `git --version` |
| **VS Code / Antigravity IDE** | Writing Python, SQL, and Markdown | Already installed (or `code.visualstudio.com`) | `code --version` |
| **PostgreSQL 16+ & pgAdmin 4** | Local relational SQL warehouse & analytics *(Alt: DuckDB requires zero server install)* | `postgresql.org/download/windows` | `psql --version` |
| **DBeaver Community** *(optional)* | Clean visual SQL client if preferred over pgAdmin | `dbeaver.io/download` | Open app & test connection |
| **Power BI Desktop** | Interactive BI dashboards & DAX modeling | Microsoft Store or `powerbi.microsoft.com` | Open Power BI Desktop |
| **Microsoft Excel (Desktop)** | Power Query, PivotTables, `XLOOKUP`, What-If Analysis | Microsoft 365 / Office Desktop | Open Excel Desktop |
| **Kaggle Account** | Free download of Olist 9-table dataset | `kaggle.com` | Download zip manually or via `kaggle` CLI |

### Planned Python Packages (Installed into `.venv` in Stage 0)
* **Core ETL & DB:** `pandas`, `numpy`, `sqlalchemy`, `psycopg2-binary`, `duckdb` *(optional)*, `python-dotenv`
* **AI #1 (Pretrained NLP):** `transformers`, `torch` *(CPU build is fine)*
* **AI #2 & #3 (Risk Scoring & Anomaly Detection):** `scikit-learn`, `lightgbm`, `scipy`
* **Excel & Reporting:** `openpyxl`, `matplotlib`, `seaborn`

---

## 3. Planned Repository Folder Structure

*(Reference structure only—we will create these folders when we start Stage 0.)*

```text
ecommerce-sla-retention-analytics/
├── .gitignore
├── README.md
├── requirements.txt
├── data/
│   ├── raw/                  # 9 original Olist CSVs (gitignored)
│   ├── processed/            # Cleaned tables & AI-enriched outputs (gitignored)
│   └── exports/              # Small CSV extracts for Excel if needed
├── notebooks/
│   └── 01_data_audit_eda.ipynb
├── src/
│   ├── __init__.py
│   ├── 01_etl_clean.py       # Cleaning, joins, Haversine distance, star-schema prep
│   ├── 02_ai_review_nlp.py   # AI #1: Sentiment & complaint theme classification
│   ├── 03_ai_delivery_risk.py# AI #2: Late-delivery risk predictor & driver ranking
│   ├── 04_ai_anomalies.py    # AI #3: Rolling Z-Score/IQR + Isolation Forest checks
│   └── 05_load_postgres.py   # Loads star schema & AI tables into PostgreSQL
├── sql/
│   ├── 01_schema_ddl.sql     # Primary keys, foreign keys, indexes
│   ├── 02_kpi_overview.sql   # Revenue, AOV, MoM growth, payment mix
│   ├── 03_seller_sla.sql     # Seller rankings, prep time, late-delivery window funcs
│   ├── 04_rfm_cohorts.sql    # RFM segmentation & monthly retention cohorts
│   └── 05_reporting_views.sql# Views consumed by Power BI & Excel Power Query
├── powerbi/
│   └── ecommerce_sla_dashboard.pbix
├── excel/
│   └── Executive_SLA_and_Margin_Workbook.xlsx
└── docs/
    ├── architecture.png
    └── dashboard_screenshots/
```

---

## 4. Detailed 8-Stage Execution Pipeline

### Stage 0 — Environment Setup & Dataset Acquisition
**Goal:** Prepare a clean local workspace and inspect raw data schemas.
1. Create the project directory structure and initialize Git (`git init`).
2. Create and activate a Python virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install dependencies into `.venv` and freeze `requirements.txt`.
4. Download the **Olist Brazilian E-Commerce** dataset from Kaggle (`olistbr/brazilian-ecommerce`) and extract all 9 CSVs into `data/raw/`:
   * `olist_orders_dataset.csv`
   * `olist_order_items_dataset.csv`
   * `olist_order_payments_dataset.csv`
   * `olist_order_reviews_dataset.csv`
   * `olist_customers_dataset.csv`
   * `olist_sellers_dataset.csv`
   * `olist_products_dataset.csv`
   * `olist_geolocation_dataset.csv`
   * `product_category_name_translation.csv`
5. Run a quick data-audit notebook (`01_data_audit_eda.ipynb`) to verify row counts, missing values, primary keys, and date ranges (2016–2018).

**Deliverable:** Verified raw dataset + working `.venv` + initial schema/null audit notes.

---

### Stage 1 — Python ETL, Cleaning & Feature Engineering (`src/01_etl_clean.py`)
**Goal:** Turn 9 messy CSVs into clean, analysis-ready star-schema tables.
1. **Standardize timestamps & filter statuses:** Parse all order timestamps (`purchase`, `approved`, `delivered_carrier`, `delivered_customer`, `estimated_delivery`). Separate delivered orders for SLA analysis while keeping canceled/unavailable orders flagged for cancellation metrics.
2. **Fix text & categories:** Join `product_category_name_translation.csv` to map Portuguese category names to English (fill missing translations cleanly as `unknown` / `other`).
3. **Deduplicate geolocation:** Aggregate `olist_geolocation_dataset.csv` by `geolocation_zip_code_prefix` (median lat/lng) to avoid many-to-many join explosions.
4. **Engineer core business columns:**
   * `actual_delivery_days` = `(delivered_customer - purchase)` in days
   * `estimated_delivery_days` = `(estimated_delivery - purchase)` in days
   * `delay_days` = `(delivered_customer - estimated_delivery)` in days
   * `is_late` = `1` if `delay_days > 0` else `0`
   * `seller_prep_days` = `(delivered_carrier - approved)`
   * `seller_to_buyer_km` using Haversine distance between seller and customer zip coordinates
   * `freight_ratio` = `freight_value / price`
5. **Export clean base tables** (`dim_customers`, `dim_sellers`, `dim_products`, `dim_date`, `fact_orders`, `fact_order_items`) to `data/processed/`.

**Deliverable:** Reproducible cleaning pipeline generating clean dimensional and fact tables.

---

### Stage 2 — AI Feature #1: Unstructured Text → Structured SQL Columns (`src/02_ai_review_nlp.py`)
**Goal:** Convert ~40,000 raw Portuguese customer review comments into structured columns usable in SQL, Power BI, and Excel—**no extra training dataset required**.
1. Filter `olist_order_reviews_dataset.csv` for non-empty review titles/messages (`review_comment_title`, `review_comment_message`).
2. **Pretrained Multilingual Sentiment:** Run a lightweight pretrained multilingual transformer (e.g., `nlptown/bert-base-multilingual-uncased-sentiment` or `cardiffnlp/twitter-xlm-roberta-base-sentiment`) in batched CPU inference to classify each review as `Positive`, `Neutral`, or `Negative` with a confidence score.
3. **Complaint-Theme Tagging (Negative/Low-Score Reviews):** Use zero-shot multilingual classification (`MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`) or hybrid keyword + pretrained embeddings to assign a structured `complaint_theme`:
   * `Late / Missing Delivery`
   * `Damaged / Wrong Item`
   * `Poor Product Quality`
   * `Seller / Communication Issue`
   * `Other / General`
4. **Output:** Save `dim_review_enriched` (`review_id`, `order_id`, `review_score`, `has_comment`, `ai_sentiment`, `sentiment_confidence`, `complaint_theme`).

**Deliverable:** Enriched review table turning free-text customer complaints into filterable KPIs.

---

### Stage 3 — AI Feature #2: Operational Risk Scoring (`src/03_ai_delivery_risk.py`)
**Goal:** Predict late-delivery probability using only pre-shipment data, identify root drivers, and produce an actionable operations list—**trained directly on Olist's historical `is_late` column**.
1. **Strict Leakage Prevention:** Use *only* features known at purchase/approval time:
   * `seller_to_buyer_km`, `customer_state`, `seller_state`, `same_state_flag`
   * `product_weight_g`, `product_volume_cm3`, `product_category_english`
   * `price`, `freight_value`, `freight_ratio`, `item_count`
   * `purchase_month`, `purchase_dayofweek`, `estimated_delivery_days`
   * Out-of-fold / past-window `seller_historical_late_rate`
2. **Time-Based Split:** Train on earlier orders (e.g., 2017–mid-2018) and evaluate on the latest holdout months using **ROC-AUC, PR-AUC, Precision@Top-K**, comparing `LogisticRegression` (interpretable baseline) vs. `LightGBM`.
3. **Score & Tier:** Assign `late_probability` (`0.0–1.0`) and `risk_tier` (`Low < 0.20`, `Medium 0.20–0.50`, `High > 0.50`), plus top feature-importance / reason codes per tier.
4. **Output:** Save `fact_delivery_risk` (`order_id`, `late_probability`, `risk_tier`, `primary_risk_driver`, `revenue_at_risk`) and a `model_driver_summary` CSV.

**Deliverable:** Interpretable delivery-risk scorecard + prioritized high-risk order/route list.

---

### Stage 4 — AI Feature #3: Zero-LLM Anomaly & Data-Quality Detection (`src/04_ai_anomalies.py`)
**Goal:** Automatically catch business-KPI spikes/drops and suspicious order records before data hits Power BI/Excel—**100% offline, deterministic, zero LLM**.
1. **Track A — Daily Time-Series KPI Anomalies (Rolling Z-Score & IQR):**
   * Aggregate daily metrics: `daily_orders`, `daily_revenue`, `daily_late_rate`, `daily_cancellation_rate`, `daily_avg_review_score`.
   * Compute 30-day rolling mean/std and flag days where `|z_score| > 3.0` (e.g., Black Friday surge vs. sudden regional carrier failure).
2. **Track B — Record-Level Operational Outliers (`Isolation Forest` + Deterministic Rules):**
   * **Rule Checks:** `delivered_customer < purchase`, `freight_value > price`, `delay_days > 90`, `price <= 0`.
   * **Multivariate ML Check (`IsolationForest`):** Run over `[price, freight_value, product_weight_g, seller_to_buyer_km, actual_delivery_days]` to flag abnormal cost/logistics combinations (`anomaly_score`, `is_anomaly`).
3. **Output:** Combine both tracks into a unified `fact_anomalies` table (`anomaly_id`, `anomaly_scope`, `entity_id`, `anomaly_date`, `metric_name`, `metric_value`, `severity`, `reason`).

**Deliverable:** Automated data-health & operational alert log ready for SQL, Power BI, and Excel.

---

### Stage 5 — PostgreSQL Star Schema Warehouse & SQL Analytics (`sql/` + `src/05_load_postgres.py`)
**Goal:** Build a true relational analytics warehouse and showcase strong SQL depth.
1. Create local PostgreSQL database `olist_analytics`.
2. Run `sql/01_schema_ddl.sql` to define primary keys, foreign keys, and indexes across all fact and dimension tables (`fact_orders`, `fact_order_items`, `fact_delivery_risk`, `fact_anomalies`, `dim_customers`, `dim_products`, `dim_sellers`, `dim_date`, `dim_review_enriched`).
3. Load processed CSVs into PostgreSQL via `src/05_load_postgres.py` (SQLAlchemy + `psycopg2-binary`) and verify row counts. *(Note: If you prefer zero database server setup, we can swap PostgreSQL for a single-file DuckDB database with minimal code change.)*
4. Write business-focused SQL analytics scripts:
   * `02_kpi_overview.sql`: Monthly GMV, order volume, AOV, MoM growth (`LAG()`), payment-type breakdown, top categories.
   * `03_seller_sla.sql`: Seller leaderboard (`RANK()` / `DENSE_RANK()`), prep-time bottlenecks, late-rate vs. 1-star review impact.
   * `04_rfm_cohorts.sql`: Customer `customer_unique_id` **RFM scoring (`NTILE(5)`)** + monthly repeat-purchase cohort retention matrix.
   * `05_reporting_views.sql`: Clean SQL views (`vw_executive_orders`, `vw_seller_scorecard`, `vw_customer_rfm`, `vw_anomaly_alerts`) consumed directly by Power BI and Excel.

**Deliverable:** Live local PostgreSQL warehouse + documented SQL scripts demonstrating joins, CTEs, and window functions.

---

### Stage 6 — Power BI Desktop Interactive Dashboard (`powerbi/ecommerce_sla_dashboard.pbix`)
**Goal:** Build an executive-ready, 3-page interactive BI report connected to PostgreSQL views.
1. Connect Power BI Desktop to local PostgreSQL (`vw_*` views) and verify 1-to-many star-schema relationships with `dim_date` marked as the Date Table.
2. Create a clean `_Measures` table with **DAX**:
   * `Total Revenue`, `Total Orders`, `Average Order Value (AOV)`
   * `Revenue MoM %` (`DATEADD` / `PREVIOUSMONTH`)
   * `Late Delivery %`, `Avg Delay Days`
   * `1-Star Review Rate %`, `Negative Sentiment %`
   * `High-Risk Orders`, `Revenue at High SLA Risk`
   * `Open Anomalies Count`
3. Design **3 focused pages**:
   * **Page 1 — Executive Commercial Overview:** KPI cards, monthly revenue trend, category Pareto, state map, payment mix.
   * **Page 2 — Delivery SLA, Risk & Anomaly Control Tower:** Late-delivery % by state/distance, Top High-Risk Sellers (`fact_delivery_risk`), and KPI/Order Anomaly Alert Log (`fact_anomalies`).
   * **Page 3 — Customer RFM & Voice of Customer (NLP):** RFM segment distribution, repeat-purchase behavior, and 1-star complaint themes (`Late Delivery` vs. `Damaged` vs. `Quality` from `dim_review_enriched`).

**Deliverable:** `.pbix` dashboard file + high-resolution PNG screenshots saved in `docs/dashboard_screenshots/`.

---

### Stage 7 — Advanced Excel Business Deliverable (`excel/Executive_SLA_and_Margin_Workbook.xlsx`)
**Goal:** Prove spreadsheet modeling and stakeholder handoff proficiency.
1. **Data Refresh via Power Query:** Connect Excel (via PostgreSQL ODBC/connector or clean processed CSVs) using Power Query transformations.
2. **Tab 1 — `Executive_KPI_Summary`:** Formatted KPI summary + PivotTables + PivotCharts + Slicers (Year, State, Category).
3. **Tab 2 — `Seller_SLA_Lookup`:** Interactive seller lookup panel using `XLOOKUP`, `SUMIFS`, `COUNTIFS`, and conditional formatting traffic lights (`Green / Amber / Red`).
4. **Tab 3 — `SLA_WhatIf_Simulator`:** Sensitivity / **What-If Data Table** modeling how reducing late-delivery rate (by 1% to 10%) impacts expected 1-star review reduction, saved repeat-customer revenue, and shipping-subsidy ROI.
5. **Tab 4 — `High_Risk_Action_List`:** Prioritized operations table of top high-risk sellers/orders from AI #2 with risk tier and primary driver.
6. **Tab 5 — `Anomaly_Exception_Report`:** Filtered exception queue from AI #3 for daily QA sign-off.

**Deliverable:** Multi-tab operational & financial Excel workbook ready for business stakeholders.

---

### Stage 8 — GitHub & CV Packaging
**Goal:** Make the repository immediately understandable to non-technical recruiters and technical hiring managers within 60 seconds.
1. Configure `.gitignore` (exclude `.venv/`, `data/raw/`, `data/processed/`, large model caches) so the repo stays lightweight and clean.
2. Write a crisp `README.md` covering:
   * Business problem & measurable findings (e.g., exact % impact of late delivery on 1-star reviews, top bottleneck routes, % of revenue in high-risk SLA tier)
   * Architecture diagram + Power BI & Excel screenshots
   * How to reproduce locally in 5 commands
3. Draft tailored CV bullet points emphasizing **SQL, Power BI, Advanced Excel, Python**, and practical **AI-assisted data enrichment/risk/QA** without framing it as a pure ML project.

---

## 5. Quota-Saving Model Switching Plan (During Execution)

* **Gemini 4 Hydrogen:** Folder setup, `.gitignore`, `requirements.txt`, standard pandas cleaning, boilerplate SQL DDL, README formatting.
* **Gemini 4 Neon (Medium):** Complex SQL window functions/RFM cohorts, LightGBM/NLP/Isolation Forest scripts, DAX measure debugging, Excel What-If formula design.
* **Gemini 4 Carbon:** Only if we hit a stubborn bug or architectural blocker.

---

## 6. What To Do Next (When You Are Ready to Start)

1. Confirm whether you want **PostgreSQL** *(recommended for CV)* or **DuckDB** *(zero-server alternative)* for Stage 5.
2. Install the tools in **Section 2** (at minimum: **Python 3.11+**, **Git**, **PostgreSQL**, **Power BI Desktop**, and **Excel**), and download the **Olist dataset** from Kaggle.
3. Reply **"Ready for Stage 0"** (and tell me which tools you already have installed) so we can begin building step-by-step!
