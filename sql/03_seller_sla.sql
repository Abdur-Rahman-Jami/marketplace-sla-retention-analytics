-- Stage 5: Seller SLA, Delivery Bottlenecks & Review Impact Analytics

-- 1. Late Delivery Impact on Customer Review Scores & 1-Star Rate
SELECT
    CASE
        WHEN o.is_late = 1 THEN 'Late Delivery'
        WHEN o.is_late = 0 THEN 'On-Time Delivery'
        ELSE 'Not Delivered'
    END AS delivery_status,
    COUNT(*) AS orders,
    ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score,
    ROUND(
        SUM(CASE WHEN o.review_score = 1 THEN 1 ELSE 0 END) * 100.0 / NULLIF(COUNT(o.review_score), 0),
        2
    ) AS one_star_rate_pct,
    ROUND(AVG(o.actual_delivery_days)::NUMERIC, 1) AS avg_delivery_days
FROM fact_orders o
GROUP BY 1
ORDER BY orders DESC;

-- 2. Top 15 High-Volume Sellers Ranked by Late Delivery Rate (Min 50 Delivered Orders)
WITH seller_perf AS (
    SELECT
        o.primary_seller_id AS seller_id,
        s.seller_state,
        COUNT(*) AS delivered_orders,
        ROUND(SUM(o.total_order_value)::NUMERIC, 2) AS total_gmv,
        ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS late_rate_pct,
        ROUND(AVG(o.seller_prep_days)::NUMERIC, 2) AS avg_prep_days,
        ROUND(AVG(o.review_score)::NUMERIC, 2) AS avg_review_score,
        ROUND(SUM(COALESCE(r.revenue_at_risk, 0))::NUMERIC, 2) AS total_revenue_at_risk
    FROM fact_orders o
    JOIN dim_sellers s ON o.primary_seller_id = s.seller_id
    LEFT JOIN fact_delivery_risk r ON o.order_id = r.order_id
    WHERE o.is_delivered = 1
    GROUP BY o.primary_seller_id, s.seller_state
    HAVING COUNT(*) >= 50
)
SELECT
    DENSE_RANK() OVER (ORDER BY late_rate_pct DESC) AS worst_sla_rank,
    seller_id,
    seller_state,
    delivered_orders,
    total_gmv,
    late_rate_pct,
    avg_prep_days,
    avg_review_score,
    total_revenue_at_risk
FROM seller_perf
ORDER BY late_rate_pct DESC
LIMIT 15;

-- 3. NLP Complaint Themes Linked to Actual Late Delivery Rate & GMV Impact
SELECT
    r.complaint_theme,
    COUNT(*) AS review_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS theme_share_pct,
    ROUND(AVG(r.review_score)::NUMERIC, 2) AS avg_review_score,
    ROUND((AVG(o.is_late) * 100)::NUMERIC, 2) AS actual_late_rate_pct,
    ROUND(SUM(COALESCE(o.total_order_value, 0))::NUMERIC, 2) AS impacted_gmv
FROM dim_review_enriched r
JOIN fact_orders o ON r.order_id = o.order_id
WHERE r.has_comment = 1
  AND r.review_score <= 3
GROUP BY r.complaint_theme
ORDER BY review_count DESC;
