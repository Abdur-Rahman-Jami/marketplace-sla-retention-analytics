-- Stage 5: BI-Ready Reporting Views for Power BI Desktop & Excel Power Query

-- 1. Executive Order-Level Master View (joins Date, Product, Review NLP, Delivery Risk)
CREATE OR REPLACE VIEW vw_executive_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    o.primary_seller_id,
    o.primary_product_id,
    o.purchase_date,
    d.year,
    d.quarter,
    d.month,
    d.year_month,
    o.order_status,
    o.is_delivered,
    o.is_canceled,
    o.is_late,
    o.customer_state,
    o.seller_state,
    o.same_state_flag,
    o.seller_to_buyer_km,
    o.item_count,
    o.total_items_price,
    o.total_freight_value,
    o.total_order_value,
    o.freight_ratio,
    o.primary_payment_type,
    o.payment_installments_max,
    o.actual_delivery_days,
    o.estimated_delivery_days,
    o.delay_days,
    o.seller_prep_days,
    p.product_category_english,
    o.review_score,
    COALESCE(rev.ai_sentiment, 'No Comment') AS ai_sentiment,
    COALESCE(rev.complaint_theme, 'No Comment') AS complaint_theme,
    r.late_probability,
    r.risk_tier,
    r.primary_risk_driver,
    r.revenue_at_risk
FROM fact_orders o
LEFT JOIN dim_customers c ON o.customer_id = c.customer_id
LEFT JOIN dim_date d ON o.purchase_date = d.date_key
LEFT JOIN dim_products p ON o.primary_product_id = p.product_id
LEFT JOIN dim_review_enriched rev ON o.review_id = rev.review_id
LEFT JOIN fact_delivery_risk r ON o.order_id = r.order_id;

-- 2. Seller SLA Scorecard View (for Power BI & Excel XLOOKUP)
CREATE OR REPLACE VIEW vw_seller_scorecard AS
SELECT
    s.seller_id,
    s.seller_city,
    s.seller_state,
    COUNT(o.order_id) AS total_orders,
    SUM(CASE WHEN o.is_delivered = 1 THEN 1 ELSE 0 END) AS delivered_orders,
    ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS total_gmv,
    ROUND(AVG(o.total_order_value)::NUMERIC, 2) AS avg_order_value,
    ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS late_delivery_pct,
    ROUND(AVG(o.seller_prep_days)::NUMERIC, 2) AS avg_prep_days,
    ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score,
    SUM(CASE WHEN r.risk_tier = 'High' THEN 1 ELSE 0 END) AS high_risk_orders,
    ROUND(SUM(COALESCE(r.revenue_at_risk, 0))::NUMERIC, 2) AS total_revenue_at_risk,
    CASE
        WHEN AVG(o.is_late) >= 0.15 THEN 'Red - Action Required'
        WHEN AVG(o.is_late) >= 0.08 THEN 'Amber - Watch'
        ELSE 'Green - Healthy'
    END AS sla_health_status
FROM dim_sellers s
LEFT JOIN fact_orders o ON s.seller_id = o.primary_seller_id
LEFT JOIN fact_delivery_risk r ON o.order_id = r.order_id
GROUP BY s.seller_id, s.seller_city, s.seller_state;

-- 3. Customer RFM View
CREATE OR REPLACE VIEW vw_customer_rfm AS
WITH ref AS (
    SELECT MAX(purchase_date) + INTERVAL '1 day' AS ref_dt
    FROM fact_orders
    WHERE is_delivered = 1
),
base AS (
    SELECT
        c.customer_unique_id,
        MAX(c.customer_state) AS customer_state,
        (SELECT ref_dt::DATE FROM ref) - MAX(o.purchase_date) AS recency_days,
        COUNT(DISTINCT o.order_id) AS frequency,
        ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS monetary,
        ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score,
        ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS late_order_pct
    FROM fact_orders o
    JOIN dim_customers c ON o.customer_id = c.customer_id
    WHERE o.is_delivered = 1
    GROUP BY c.customer_unique_id
),
scored AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
        CASE
            WHEN frequency >= 3 THEN 5
            WHEN frequency = 2 THEN 4
            ELSE NTILE(3) OVER (ORDER BY frequency ASC, monetary ASC)
        END AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC) AS m_score
    FROM base
)
SELECT
    customer_unique_id,
    customer_state,
    recency_days,
    frequency,
    monetary,
    avg_review_score,
    late_order_pct,
    r_score,
    f_score,
    m_score,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN frequency >= 2 AND r_score >= 3 THEN 'Loyal Repeaters'
        WHEN r_score >= 4 AND m_score >= 4 THEN 'Recent Big Spenders'
        WHEN r_score >= 4 THEN 'Recent Regulars'
        WHEN r_score <= 2 AND m_score >= 4 THEN 'At-Risk High Value'
        ELSE 'Hibernating / Low Value'
    END AS rfm_segment
FROM scored;

-- 4. Unified Anomaly Alerts View
CREATE OR REPLACE VIEW vw_anomaly_alerts AS
SELECT
    anomaly_id,
    anomaly_scope,
    entity_id,
    anomaly_date,
    metric_name,
    metric_value,
    severity,
    detection_method,
    reason
FROM fact_anomalies;

-- 5. Monthly KPI Summary View
CREATE OR REPLACE VIEW vw_monthly_kpis AS
WITH monthly AS (
    SELECT
        d.year_month,
        MIN(d.date_key) AS month_start_date,
        COUNT(o.order_id) AS total_orders,
        SUM(CASE WHEN o.is_delivered = 1 THEN 1 ELSE 0 END) AS delivered_orders,
        ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS total_gmv,
        ROUND(AVG(o.total_order_value)::NUMERIC, 2) AS avg_order_value,
        ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS late_delivery_pct,
        ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score,
        ROUND(SUM(COALESCE(r.revenue_at_risk, 0))::NUMERIC, 2) AS revenue_at_risk
    FROM fact_orders o
    JOIN dim_date d ON o.purchase_date = d.date_key
    LEFT JOIN fact_delivery_risk r ON o.order_id = r.order_id
    WHERE d.year_month BETWEEN '2017-01' AND '2018-08'
    GROUP BY d.year_month
)
SELECT
    year_month,
    month_start_date,
    total_orders,
    delivered_orders,
    total_gmv,
    avg_order_value,
    ROUND(
        (total_gmv - LAG(total_gmv) OVER (ORDER BY year_month))
        / NULLIF(LAG(total_gmv) OVER (ORDER BY year_month), 0) * 100,
        2
    ) AS mom_gmv_growth_pct,
    ROUND(
        AVG(total_gmv) OVER (
            ORDER BY year_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS rolling_3m_avg_gmv,
    late_delivery_pct,
    avg_review_score,
    revenue_at_risk
FROM monthly
ORDER BY year_month;
