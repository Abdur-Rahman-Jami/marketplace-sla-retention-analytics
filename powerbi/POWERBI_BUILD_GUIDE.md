# Stage 6: Power BI Desktop Build Guide

This guide walks you through connecting **Power BI Desktop** to your live local PostgreSQL warehouse (`olist_analytics`), applying the **Executive Slate & Ocean Teal** theme, loading the DAX measures, and assembling a recruiter-ready 3-page dashboard.

---

## Step 1 — Connect to PostgreSQL (`olist_analytics`)
1. Open **Power BI Desktop**.
2. Click **Home → Get Data → More... → Database → PostgreSQL database → Connect**.
3. Enter:
   * **Server:** `localhost`
   * **Database:** `olist_analytics`
   * **Data Connectivity mode:** `Import` *(fastest for local dashboards & GitHub `.pbix` sharing)*
4. When prompted for credentials, choose **Database**, enter User `postgres` and your local password → **Connect**.
5. In the Navigator, select these **6 objects** and click **Load**:
   * `dim_date`
   * `vw_executive_orders`
   * `vw_seller_scorecard`
   * `vw_customer_rfm`
   * `vw_anomaly_alerts`
   * `model_driver_summary`

---

## Step 2 — Configure Star Schema Relationships & Date Table
1. Switch to **Model View** (left sidebar).
2. Create/verify these **1-to-Many (Single direction)** relationships:
   * `dim_date[date_key]` `1 → *` `vw_executive_orders[purchase_date]`
   * `dim_date[date_key]` `1 → *` `vw_anomaly_alerts[anomaly_date]`
   * `vw_seller_scorecard[seller_id]` `1 → *` `vw_executive_orders[primary_seller_id]`
   * `vw_customer_rfm[customer_unique_id]` `1 → *` `vw_executive_orders[customer_unique_id]`
3. Right-click `dim_date` → **Mark as date table** → select `date_key`.
4. Click `dim_date[month_name]` → **Sort by column → `month`** (and `dim_date[day_name]` → sort by `day_of_week`).

---

## Step 3 — Apply the Executive Slate & Ocean Teal Theme
1. Go to **View → Themes** (dropdown) → **Browse for themes**.
2. Select `powerbi/executive_slate_teal_theme.json`.
   * Canvas background: `#F8FAFC` (Soft Cool White)
   * Cards: `#FFFFFF` with `#E2E8F0` border & rounded corners
   * Accents: `#1E3A8A` (Corporate Navy), `#0D9488` (Ocean Teal), `#16A34A` (Good), `#D97706` (Amber), `#DC2626` (Critical Red)

---

## Step 4 — Add the DAX Measures
1. Click **Home → Enter Data**, name the table `_Measures`, and click **Load**.
2. Create the measures from `powerbi/dax_measures.dax` inside `_Measures` (format currency as `R$ #,##0`, percentages as `0.0%`, integers as `#,##0`).
3. Hide `Column1` in `_Measures` so Power BI promotes `_Measures` to the top of the Fields pane with a calculator icon.

---

## Step 5 — Build the 3 Executive Dashboard Pages

### Page 1: `01 Executive Commercial Overview`
* **Header bar (top):** Title *"E-Commerce Delivery SLA & Retention Analytics"* + 3 compact horizontal slicers: `dim_date[year]`, `vw_executive_orders[customer_state]`, `vw_executive_orders[product_category_english]`.
* **Row 1 — 5 KPI Cards:** `Total GMV`, `Total Orders`, `Average Order Value`, `Late Delivery %`, `Avg Review Score`.
* **Row 2 — Left (60% width):** **Line and Clustered Column Chart**
  * X-axis: `dim_date[year_month]`
  * Column y-axis: `Total GMV` (`#1E3A8A`)
  * Line y-axis: `Late Delivery %` (`#DC2626`)
* **Row 2 — Right (40% width):** **Clustered Bar Chart — Top 10 Categories by GMV**
  * Y-axis: `product_category_english` (Top N = 10 by `Total GMV`), X-axis: `Total GMV` (`#0D9488`).
* **Row 3 — Left (50%):** **Filled Map / Shape Map** — `customer_state` (Brazil) colored by `Total GMV`.
* **Row 3 — Right (50%):** **Donut Chart** — `primary_payment_type` by `Total Orders`.

### Page 2: `02 Logistics SLA, Risk & Anomaly Control Tower`
* **Row 1 — 4 KPI Cards:** `Late Delivery %`, `Avg Delay Days (Late Orders)`, `High-Risk GMV Exposure`, `High Severity Anomalies`.
* **Row 2 — Left (50%):** **Clustered Bar Chart — Pre-Shipment Risk Drivers**
  * Y-axis: `model_driver_summary[feature]`, X-axis: `model_driver_summary[gain_share_pct]` (`#1E3A8A`).
* **Row 2 — Right (50%):** **Stacked Column Chart — Orders & Actual Late Rate by AI Risk Tier**
  * X-axis: `vw_executive_orders[risk_tier]` (`Low` = `#16A34A`, `Medium` = `#D97706`, `High` = `#DC2626`), Values: `Total Orders` + Line: `Late Delivery %`.
* **Row 3 — Left (55%):** **Table — Top High-Risk Sellers** (`vw_seller_scorecard`: `seller_id`, `seller_state`, `delivered_orders`, `late_delivery_pct`, `total_revenue_at_risk`, `sla_health_status` with conditional formatting icon/color).
* **Row 3 — Right (45%):** **Table — Zero-LLM Anomaly Alert Log** (`vw_anomaly_alerts`: `anomaly_date`, `anomaly_scope`, `metric_name`, `severity`, `reason`, filtered/sorted by `High` severity first).

### Page 3: `03 Customer RFM & Voice of Customer (NLP)`
* **Row 1 — 4 KPI Cards:** `Unique Customers`, `At-Risk High-Value GMV`, `1-Star Review Rate %`, `Delivery Complaint Share %`.
* **Row 2 — Left (50%):** **Clustered Bar Chart — Complaint Themes from Pretrained NLP**
  * Y-axis: `vw_executive_orders[complaint_theme]` (filter out `No Comment` and `No Complaint (Positive/Neutral)`), X-axis: `Total Orders` (`#DC2626` for `Late / Missing Delivery`, `#0D9488` for others).
* **Row 2 — Right (50%):** **Clustered Column Chart — Late vs. On-Time Review Impact**
  * X-axis: `is_late` (`0 = On-Time`, `1 = Late`), Values: `Avg Review Score` & `1-Star Review Rate %`.
* **Row 3 — Full Width:** **Treemap + Summary Table — Customer RFM Segments** (`vw_customer_rfm[rfm_segment]` sized by `SUM(monetary)`, showing customer count, avg recency, avg LTV, and late-order %).

---

## Step 6 — Save & Export Screenshots for GitHub
1. Save the workbook as `powerbi/ecommerce_sla_dashboard.pbix`.
2. Take clean full-screen screenshots (`Win + Shift + S` or **File → Export → Export to PDF** → save pages as PNGs) and save them into `docs/dashboard_screenshots/`:
   * `page1_executive_overview.png`
   * `page2_sla_risk_anomalies.png`
   * `page3_rfm_voice_of_customer.png`
