# Marketplace Delivery SLA, Seller Performance & Customer Retention Analytics

An end-to-end, locally reproducible **Data Analytics & Business Intelligence** project built around **99,441 real e-commerce orders** from Brazil. It brings together **Python, PostgreSQL 17, Power BI Desktop, and Advanced Excel** alongside **3 completely offline AI modules** to uncover why customers leave 1-star reviews, predict high-risk shipments before they leave the warehouse, and protect reporting quality with automated anomaly alerts.

---

## About the Dataset & Project Purpose

### The Dataset
This project uses the **Olist Brazilian E-Commerce Public Dataset** (Kaggle), which captures real, anonymized marketplace transactions between 2016 and 2018 across **9 interconnected tables**:
* **Orders & Items** (`99,441` orders, `112,650` line items, timestamps from purchase to customer delivery)
* **Customers & Sellers** (`99,441` customer records, `3,095` sellers, plus `1,000,163` geolocation coordinates)
* **Products & Translations** (`32,951` SKUs across `71` product categories with weights and dimensions)
* **Payments & Customer Reviews** (`103,886` payment records and `99,224` customer reviews—including `42,293` written Portuguese comments)

### Why This Project Matters
In a multi-seller marketplace, growth is easy to measure—but **customer trust is lost in the last mile**. Rather than stopping at basic revenue charts, I built this project to answer four practical business questions a commercial or operations team faces every week:
1. **How severely do late deliveries hurt customer satisfaction?** Quantifying the exact rating and 1-star penalty when an order misses its promised SLA.
2. **What are unhappy customers actually complaining about?** Turning tens of thousands of unstructured Portuguese review comments into structured, queryable complaint themes.
3. **Can we spot risky orders *before* they ship?** Scoring pre-shipment delivery risk using seller track record, route distance, and product weight so operations can intervene early.
4. **How do we keep dashboards trustworthy and actionable?** Catching daily KPI spikes, impossible timestamps, and logistics outliers automatically—then handing stakeholders both an executive **Power BI** suite and a **What-If ROI Excel workbook**.

---

## Key Business Findings

| Metric / Finding | Verified Result | Business Takeaway |
| :--- | :--- | :--- |
| **Late Delivery Penalty** | **46.21%** 1-star rate on late orders vs. **6.54%** on-time (**7.0× higher**; avg score drops `4.30 → 2.57`) | Delivery SLA breaches are the single biggest preventable driver of bad ratings and churn. |
| **Voice of Customer (AI #1 — NLP)** | **49.5%** (`7,163 / 14,475`) of low-score reviews (`1–3★`) cite **Late / Missing Delivery**, vs. **26.4%** product quality | Logistics—not merchandising—is the #1 root cause of customer dissatisfaction. |
| **Pre-Shipment SLA Risk (AI #2 — LightGBM)** | **High-Risk Tier** (`9,027` orders, **R$ 1.74M GMV**) sees a **31.42%** actual late rate vs. **3.89%** in Low Risk (**8× separation**; `0.715` holdout ROC-AUC) | Operations can flag high-risk sellers and long-distance routes *before* dispatch. |
| **Automated Data Health (AI #3 — Zero-LLM)** | Flagged **2,830 anomalies**: `56` daily KPI shifts (e.g., Black Friday `z = +24.31`), `1,359` impossible timestamps, `366` freight >150% of item price, `965` Isolation Forest outliers | Protects executive dashboards from silent ETL bugs and extreme shipping anomalies. |
| **Customer Retention (SQL RFM)** | **14,511 At-Risk High-Value customers** represent **R$ 4.49M** in historical GMV (`R$ 309.66` avg LTV) | Targeted win-back campaigns paired with delivery guarantees unlock high-value retention. |

---

## Power BI & Excel Showcase

**Interactive Power BI Workbook:** [ecommerce_sla_dashboard.pbix](powerbi/ecommerce_sla_dashboard.pbix) *(Executive Slate & Ocean Teal theme, 24 DAX measures, connected to live PostgreSQL views)*  
**Interactive Excel Deliverable:** [Executive_SLA_and_Margin_Workbook.xlsx](excel/Executive_SLA_and_Margin_Workbook.xlsx) *(KPI summary, `INDEX/MATCH` seller lookup, What-If SLA ROI simulator, High-Risk & Anomaly queues)*

### 1. Executive Commercial Overview
![Page 1 - Executive Commercial Overview](docs/dashboard_screenshots/page1_executive_overview.png)

### 2. Logistics SLA, Pre-Shipment AI Risk & Anomaly Control Tower
![Page 2 - Logistics SLA, Risk & Anomaly Control Tower](docs/dashboard_screenshots/page2_sla_risk_anomalies.png)

### 3. Customer RFM Retention & Voice of Customer (Pretrained NLP)
![Page 3 - Customer RFM & Voice of Customer](docs/dashboard_screenshots/page3_rfm_voice_of_customer.png)

---

## End-to-End Architecture

```mermaid
flowchart LR
    A["Raw Kaggle CSVs<br/>(9 Tables, 99.4k Orders)"] --> B["Python ETL<br/>Cleaning + Haversine SLA"]
    B --> C1["AI #1: Pretrained NLP<br/>Sentiment & Complaint Themes"]
    B --> C2["AI #2: LightGBM Risk<br/>Pre-Shipment SLA Risk Tiers"]
    B --> C3["AI #3: Zero-LLM QA<br/>Rolling Z-Score + Isolation Forest"]
    C1 & C2 & C3 --> D[("PostgreSQL 17<br/>Star Schema Warehouse<br/>10 Tables + 5 BI Views")]
    D --> E["Power BI Desktop<br/>3-Page Executive Dashboard<br/>(DAX + Custom JSON Theme)"]
    D --> F["Advanced Excel<br/>KPI Summary, INDEX/MATCH,<br/>What-If ROI & Action Lists"]
```

---

## Tech Stack & Offline AI Modules

* **Python (`pandas`, `numpy`, `scipy`, `openpyxl`):** Multi-table ETL, zip-level geolocation deduplication, Haversine seller-to-buyer distance calculation, and automated Excel generation.
* **PostgreSQL 17 (`SQL`, `psycopg2`):** Normalized star schema (`sql/01_schema_ddl.sql`), primary/foreign keys, indexes, and analytical SQL scripts using **CTEs, multi-table joins, window functions (`LAG`, `RANK`, `DENSE_RANK`, `NTILE`, 3-month rolling averages)**, RFM segmentation, monthly cohort retention, and 5 reporting views.
* **Power BI Desktop (`DAX`, `theme.json`):** Custom **Executive Slate & Ocean Teal** JSON theme (`powerbi/executive_slate_teal_theme.json`), 24 DAX measures (`powerbi/dax_measures.dax`), and 3 executive pages connected directly to PostgreSQL views.
* **Advanced Excel (`excel/Executive_SLA_and_Margin_Workbook.xlsx`):** 5-tab business deliverable with live KPI formulas, native Excel charts, an interactive `INDEX/MATCH` Seller SLA Lookup panel, a dynamic **What-If SLA Sensitivity Simulator**, and operations/QA sign-off queues.
* **3 Offline AI Modules (Zero LLMs, Zero API Keys, Zero Extra Training Data):**
  1. **Review Sentiment & Complaint Classifier (`src/02_ai_review_nlp.py`):** Pretrained multilingual DistilBERT sentiment + MiniLM semantic embeddings over 42,293 Portuguese reviews.
  2. **Pre-Shipment Late-Delivery Risk Predictor (`src/03_ai_delivery_risk.py`):** Leak-free chronological `LightGBM` vs. `LogisticRegression` classifier trained directly on Olist's `is_late` ground truth.
  3. **Zero-LLM Anomaly & Data-Quality Monitor (`src/04_ai_anomalies.py`):** Shifted 30-day Rolling Z-Score on daily KPIs + deterministic data-quality rules + multivariate `IsolationForest`.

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
   * **Power BI:** Open `powerbi/ecommerce_sla_dashboard.pbix` and click **Refresh** (or follow `powerbi/POWERBI_BUILD_GUIDE.md` to rebuild from scratch).
   * **Excel:** Open `excel/Executive_SLA_and_Margin_Workbook.xlsx` (edit blue cells on `SLA_WhatIf_Simulator` or Seller ID `B5` on `Seller_SLA_Lookup`).

---

## Repository Structure

```text
├── PIPELINE.md                    # Master project blueprint
├── run_pipeline.py                # One-command pipeline orchestrator
├── requirements.txt               # Python dependencies
├── .env.example                   # PostgreSQL connection template
├── docs/
│   └── dashboard_screenshots/     # Exported Power BI page previews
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
│   ├── ecommerce_sla_dashboard.pbix
│   ├── executive_slate_teal_theme.json
│   ├── dax_measures.dax
│   └── POWERBI_BUILD_GUIDE.md
└── excel/
    └── Executive_SLA_and_Margin_Workbook.xlsx
```
