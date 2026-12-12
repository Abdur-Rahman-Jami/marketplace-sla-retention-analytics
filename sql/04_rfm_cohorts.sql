-- Stage 5: Customer RFM Segmentation & Monthly Retention Cohorts

-- 1. Customer RFM Segmentation (NTILE(5) Window Functions on customer_unique_id)
WITH reference_date AS (
    SELECT MAX(purchase_date) + INTERVAL '1 day' AS ref_dt
    FROM fact_orders
    WHERE is_delivered = 1
),
customer_rfm AS (
    SELECT
        c.customer_unique_id,
        (SELECT ref_dt::DATE FROM reference_date) - MAX(o.purchase_date) AS recency_days,
        COUNT(DISTINCT o.order_id) AS frequency,
        ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS monetary
    FROM fact_orders o
    JOIN dim_customers c ON o.customer_id = c.customer_id
    WHERE o.is_delivered = 1
    GROUP BY c.customer_unique_id
),
scored AS (
    SELECT
        customer_unique_id,
        recency_days,
        frequency,
        monetary,
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
        CASE
            WHEN frequency >= 3 THEN 5
            WHEN frequency = 2 THEN 4
            ELSE NTILE(3) OVER (ORDER BY frequency ASC, monetary ASC)
        END AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC) AS m_score
    FROM customer_rfm
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
            WHEN frequency >= 2 AND r_score >= 3 THEN 'Loyal Repeaters'
            WHEN r_score >= 4 AND m_score >= 4 THEN 'Recent Big Spenders'
            WHEN r_score >= 4 THEN 'Recent Regulars'
            WHEN r_score <= 2 AND m_score >= 4 THEN 'At-Risk High Value'
            ELSE 'Hibernating / Low Value'
        END AS rfm_segment
    FROM scored
)
SELECT
    rfm_segment,
    COUNT(*) AS customers,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS customer_share_pct,
    ROUND(AVG(recency_days)::NUMERIC, 1) AS avg_recency_days,
    ROUND(AVG(frequency)::NUMERIC, 2) AS avg_orders,
    ROUND(AVG(monetary)::NUMERIC, 2) AS avg_ltv,
    ROUND(SUM(monetary)::NUMERIC, 2) AS total_segment_gmv
FROM segmented
GROUP BY rfm_segment
ORDER BY total_segment_gmv DESC;

-- 2. Monthly Acquisition Cohort Repeat-Purchase Retention (First 6 Months)
WITH customer_orders AS (
    SELECT
        c.customer_unique_id,
        DATE_TRUNC('month', o.purchase_date)::DATE AS order_month
    FROM fact_orders o
    JOIN dim_customers c ON o.customer_id = c.customer_id
    WHERE o.is_delivered = 1
      AND o.purchase_date BETWEEN '2017-01-01' AND '2018-08-31'
),
cohorts AS (
    SELECT
        customer_unique_id,
        MIN(order_month) AS cohort_month
    FROM customer_orders
    GROUP BY customer_unique_id
),
cohort_activity AS (
    SELECT
        co.cohort_month,
        (
            (EXTRACT(YEAR FROM o.order_month) - EXTRACT(YEAR FROM co.cohort_month)) * 12
            + (EXTRACT(MONTH FROM o.order_month) - EXTRACT(MONTH FROM co.cohort_month))
        )::INTEGER AS month_offset,
        COUNT(DISTINCT o.customer_unique_id) AS active_customers
    FROM customer_orders o
    JOIN cohorts co ON o.customer_unique_id = co.customer_unique_id
    GROUP BY 1, 2
),
cohort_sizes AS (
    SELECT cohort_month, active_customers AS cohort_size
    FROM cohort_activity
    WHERE month_offset = 0
)
SELECT
    TO_CHAR(a.cohort_month, 'YYYY-MM') AS cohort_month,
    s.cohort_size,
    MAX(CASE WHEN a.month_offset = 1 THEN ROUND(a.active_customers * 100.0 / s.cohort_size, 2) END) AS m1_pct,
    MAX(CASE WHEN a.month_offset = 2 THEN ROUND(a.active_customers * 100.0 / s.cohort_size, 2) END) AS m2_pct,
    MAX(CASE WHEN a.month_offset = 3 THEN ROUND(a.active_customers * 100.0 / s.cohort_size, 2) END) AS m3_pct,
    MAX(CASE WHEN a.month_offset = 6 THEN ROUND(a.active_customers * 100.0 / s.cohort_size, 2) END) AS m6_pct
FROM cohort_activity a
JOIN cohort_sizes s ON a.cohort_month = s.cohort_month
GROUP BY a.cohort_month, s.cohort_size
ORDER BY a.cohort_month;
