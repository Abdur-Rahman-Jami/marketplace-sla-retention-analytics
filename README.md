# E-Commerce Delivery SLA, Seller Performance & Customer Retention Analytics

An end-to-end, locally reproducible **Data Analyst portfolio project** built on **99,441 real marketplace orders** (9 relational tables from the Olist Brazilian E-Commerce dataset), combining **Python, PostgreSQL 17, Power BI Desktop, and Advanced Excel** with **3 zero-LLM, 100% offline AI modules**.

---

## Executive Business Findings

| Metric / Finding | Verified Result | Business Implication |
| :--- | :--- | :--- |
| **Late Delivery Penalty on Ratings** | **46.21%** 1-star rate on late orders vs. **6.54%** on-time (**7.0× higher**; avg score drops `4.30 → 2.57`) | Delivery SLA breaches are the #1 preventable driver of customer churn & brand damage. |
| **Voice of Customer (AI #1 — NLP)** | **49.5%** (`7,163 / 14,475`) of low-score reviews (`1–3★`) cite **Late / Missing Delivery**, vs. **26.4%** product quality | Confirms logistics—not merchandising—is the dominant root cause of customer dissatisfaction. |
| **Pre-Shipment SLA Risk (AI #2 — LightGBM)** | **High-Risk Tier** (`9,027` orders, **R$ 1.74M GMV**) experiences a **31.42%** actual late rate vs. **3.89%** in Low Risk (**8× separation**; `0.715` holdout ROC-AUC, `2.32×` top-decile lift) | Operations can intervene *before* shipment on high-risk sellers & long-distance routes. |
| **Automated Data Health (AI #3 — Zero-LLM)** | Flagged **2,830 anomalies**: `56` daily KPI spikes/drops (e.g., Black Friday `z = +24.31`), `1,359` impossible timestamps, `366` freight >150% of item price, `965` Isolation Forest outliers | Protects executive BI dashboards from silent ETL bugs and logistics anomalies. |
| **Customer Retention (SQL RFM)** | **14,511 At-Risk High-Value customers** represent **R$ 4.49M** in historical GMV (`R$ 309.66` avg LTV) | Targeted win-back campaigns paired with SLA guarantees unlock immediate retention upside. |

---

## End-to-End Architecture

```mermaid
flowchart LR
    A["Raw Kaggle CSVs<br/>(9 Tables, 99.4k Orders)"] --> B["Stage 1: Python ETL<br/>Cleaning + Haversine SLA"]
    B --> C1["AI #1: Pretrained NLP<br/>Sentiment & Complaint Themes"]
    B --> C2["AI #2: LightGBM Risk<br/>Pre-Shipment SLA Risk Tiers"]
    B --> C3["AI #3: Zero-LLM QA<br/>Rolling Z-Score + Isolation Forest"]
    C1 & C2 & C3 --> D[("PostgreSQL 17<br/>Star Schema Warehouse<br/>10 Tables + 5 BI Views")]
    D --> E["Power BI Desktop<br/>3-Page Executive Dashboard<br/>(DAX + Custom JSON Theme)"]
    D --> F["Advanced Excel<br/>KPI Summary, INDEX/MATCH,<br/>What-If ROI & Action Lists"]
```

---

## Tech Stack & Offline AI Modules

* **Python (`pandas`, `numpy`, `scipy`, `openpyxl`):** Automated multi-table ETL, zip-level geolocation deduplication, Haversine seller-to-buyer distance calculation, and automated Excel generation.
* **PostgreSQL 17 (`SQL`, `psycopg2`):** Normalized star schema (`sql/01_schema_ddl.sql`), primary/foreign keys, indexes, and analytical SQL scripts using **CTEs, multi-table joins, window functions (`LAG`, `RANK`, `DENSE_RANK`, `NTILE`, 3-month rolling averages)**, RFM segmentation, monthly cohort retention, and 5 reporting views.
* **Power BI Desktop (`DAX`, `theme.json`):** Custom **Executive Slate & Ocean Teal** JSON theme (`powerbi/executive_slate_teal_theme.json`), 24 DAX measures (`powerbi/dax_measures.dax`), and 3 executive pages connected directly to PostgreSQL views.
* **Advanced Excel (`excel/Executive_SLA_and_Margin_Workbook.xlsx`):** 5-tab business deliverable with live KPI formulas, native Excel charts, an interactive `INDEX/MATCH` Seller SLA Lookup panel, a dynamic **What-If SLA Sensitivity Simulator**, and operations/QA sign-off queues.
* **3 Offline AI Modules (Zero LLMs, Zero API Keys, Zero Extra Training Data):**
  1. **Review Sentiment & Complaint Classifier (`src/02_ai_review_nlp.py`):** Pretrained multilingual DistilBERT sentiment + MiniLM semantic embeddings over 42,293 Portuguese reviews.
  2. **Pre-Shipment Late-Delivery Risk Predictor (`src/03_ai_delivery_risk.py`):** Leak-free chronological `LightGBM` vs. `LogisticRegression` classifier trained directly on Olist's `is_late` ground truth.
  3. **Zero-LLM Anomaly & Data-Quality Monitor (`src/04_ai_anomalies.py`):** Shifted 30-day Rolling Z-Score on daily KPIs + deterministic data-quality rules + multivariate `IsolationForest`.

---

## Dashboard & Excel Preview

*(Add exported screenshots from Power BI Desktop into `docs/dashboard_screenshots/` using `powerbi/POWERBI_BUILD_GUIDE.md`.)*

* **Page 1 — Executive Commercial Overview:** `docs/dashboard_screenshots/page1_executive_overview.png`
* **Page 2 — Logistics SLA, Risk & Anomaly Control Tower:** `docs/dashboard_screenshots/page2_sla_risk_anomalies.png`
* **Page 3 — Customer RFM & Voice of Customer (NLP):** `docs/dashboard_screenshots/page3_rfm_voice_of_customer.png`
* **Excel Deliverable:** [Executive_SLA_and_Margin_Workbook.xlsx](excel/Executive_SLA_and_Margin_Workbook.xlsx)

---

## How to Reproduce Locally (5 Steps)

1. **Download Dataset:** Get the [Olist Brazilian E-Commerce Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) from Kaggle and extract all 9 CSVs into `data/raw/`.
2. **Setup Python Environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. **Configure Local PostgreSQL:** Copy `.env.example` to `.env` and set your local `PG_PASSWORD`.
4. **Run the Full Pipeline:**
   ```powershell
   python run_pipeline.py
   ```
   *(Use `python run_pipeline.py --skip-nlp` on re-runs after `dim_review_enriched.csv` is generated to finish in under 1 minute.)*
5. **Open BI Deliverables:**
   * **Excel:** Open `excel/Executive_SLA_and_Margin_Workbook.xlsx` (edit blue cells on `SLA_WhatIf_Simulator` or Seller ID `B5` on `Seller_SLA_Lookup`).
   * **Power BI:** Follow `powerbi/POWERBI_BUILD_GUIDE.md` to connect to `localhost` / `olist_analytics` and apply `powerbi/executive_slate_teal_theme.json`.

---

## Repository Structure

```text
├── PIPELINE.md                    # Master 8-stage project blueprint
├── run_pipeline.py                # One-command pipeline orchestrator
├── requirements.txt               # Python dependencies
├── .env.example                   # PostgreSQL connection template
├── notebooks/
│   └── 01_data_audit_eda.ipynb    # Raw schema & null audit
├── src/
│   ├── 00_audit_raw_data.py       # Raw CSV verification
│   ├── 01_etl_clean.py            # Cleaning, Haversine distance & star-schema prep
│   ├── 02_ai_review_nlp.py        # AI #1: Pretrained multilingual NLP
│   ├── 03_ai_delivery_risk.py     # AI #2: LightGBM late-delivery risk scoring
│   ├── 04_ai_anomalies.py         # AI #3: Zero-LLM anomaly & QA detection
│   ├── 05_load_postgres.py        # PostgreSQL COPY loader & view verifier
│   └── 06_build_excel_workbook.py # Automated Executive Excel generator
├── sql/
│   ├── 01_schema_ddl.sql          # Star schema PKs, FKs & indexes
│   ├── 02_kpi_overview.sql        # GMV, MoM growth & rolling averages
│   ├── 03_seller_sla.sql          # Seller rankings & late-delivery impact
│   ├── 04_rfm_cohorts.sql         # NTILE(5) RFM & monthly retention cohorts
│   └── 05_reporting_views.sql     # 5 BI views for Power BI & Excel
├── powerbi/
│   ├── executive_slate_teal_theme.json
│   ├── dax_measures.dax
│   └── POWERBI_BUILD_GUIDE.md
└── excel/
    └── Executive_SLA_and_Margin_Workbook.xlsx
```

---

## Resume / CV Bullet Ideas

* Engineered an end-to-end **Python + PostgreSQL 17 + Power BI + Excel** analytics warehouse over **99.4k e-commerce orders** (9 relational tables), building star-schema views, CTEs, and window functions (`LAG`, `DENSE_RANK`, `NTILE`) to quantify a **7× jump in 1-star reviews** (`6.5% → 46.2%`) caused by delivery SLA breaches.
* Deployed 3 offline AI modules—**pretrained multilingual NLP** across 42k customer reviews (identifying delivery delays in **49.5%** of negative feedback), a leak-free **LightGBM pre-shipment risk scorer** isolating **R$ 1.74M GMV** at **31.4%** late risk, and **Rolling Z-Score + Isolation Forest** anomaly detection flagging **2,830** operational & data-quality exceptions.
* Delivered an executive **Power BI** reporting suite (24 DAX measures + custom JSON theme) and an automated **Excel What-If SLA ROI Simulator** with dynamic `INDEX/MATCH` seller scorecards and prioritized operations action lists.
