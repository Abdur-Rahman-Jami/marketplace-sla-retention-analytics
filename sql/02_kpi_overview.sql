-- Stage 5: Core Commercial KPI Overview (CTEs & Window Functions)

-- 1. Monthly Revenue, Orders, AOV, Late Rate, MoM Growth %, and 3-Month Rolling Revenue
WITH monthly AS (
    SELECT
        d.year_month,
        COUNT(o.order_id) AS total_orders,
        SUM(CASE WHEN o.is_delivered = 1 THEN 1 ELSE 0 END) AS delivered_orders,
        ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS total_gmv,
        ROUND(AVG(o.total_order_value)::NUMERIC, 2) AS avg_order_value,
        ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS late_delivery_pct,
        ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score
    FROM fact_orders o
    JOIN dim_date d ON o.purchase_date = d.date_key
    WHERE d.year_month BETWEEN '2017-01' AND '2018-08'
    GROUP BY d.year_month
)
SELECT
    year_month,
    total_orders,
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
    avg_review_score
FROM monthly
ORDER BY year_month;

-- 2. Top 12 Product Categories by GMV with Revenue Share % and Late Rate
WITH cat_metrics AS (
    SELECT
        p.product_category_english AS category,
        COUNT(DISTINCT i.order_id) AS orders,
        ROUND(SUM(i.item_total_value)::NUMERIC, 2) AS category_gmv,
        ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS late_rate_pct,
        ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score
    FROM fact_order_items i
    JOIN dim_products p ON i.product_id = p.product_id
    JOIN fact_orders o ON i.order_id = o.order_id
    GROUP BY p.product_category_english
)
SELECT
    RANK() OVER (ORDER BY category_gmv DESC) AS revenue_rank,
    category,
    orders,
    category_gmv,
    ROUND(category_gmv / SUM(category_gmv) OVER () * 100, 2) AS gmv_share_pct,
    late_rate_pct,
    avg_review_score
FROM cat_metrics
ORDER BY category_gmv DESC
LIMIT 12;

-- 3. Payment Method Mix
SELECT
    COALESCE(primary_payment_type, 'unknown') AS payment_type,
    COUNT(*) AS orders,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS order_share_pct,
    ROUND(SUM(COALESCE(total_payment_value, 0))::NUMERIC, 2) AS total_payment_value,
    ROUND(AVG(payment_installments_max)::NUMERIC, 2) AS avg_max_installments
FROM fact_orders
GROUP BY COALESCE(primary_payment_type, 'unknown')
ORDER BY orders DESC;
