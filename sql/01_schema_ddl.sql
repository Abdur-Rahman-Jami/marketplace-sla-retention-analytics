-- Stage 5: Star Schema & AI Analytics Warehouse DDL (PostgreSQL 17)
-- Idempotent reset so the pipeline can be re-run cleanly at any time.

DROP VIEW IF EXISTS vw_monthly_kpis CASCADE;
DROP VIEW IF EXISTS vw_anomaly_alerts CASCADE;
DROP VIEW IF EXISTS vw_customer_rfm CASCADE;
DROP VIEW IF EXISTS vw_seller_scorecard CASCADE;
DROP VIEW IF EXISTS vw_executive_orders CASCADE;

DROP TABLE IF EXISTS fact_anomalies CASCADE;
DROP TABLE IF EXISTS fact_delivery_risk CASCADE;
DROP TABLE IF EXISTS fact_order_items CASCADE;
DROP TABLE IF EXISTS dim_review_enriched CASCADE;
DROP TABLE IF EXISTS fact_orders CASCADE;
DROP TABLE IF EXISTS model_driver_summary CASCADE;
DROP TABLE IF EXISTS dim_date CASCADE;
DROP TABLE IF EXISTS dim_products CASCADE;
DROP TABLE IF EXISTS dim_sellers CASCADE;
DROP TABLE IF EXISTS dim_customers CASCADE;

-- ============================================================================
-- DIMENSION TABLES
-- ============================================================================

CREATE TABLE dim_customers (
    customer_id              VARCHAR(50) PRIMARY KEY,
    customer_unique_id       VARCHAR(50) NOT NULL,
    customer_zip_code_prefix INTEGER,
    customer_city            VARCHAR(100),
    customer_state           CHAR(2),
    customer_lat             DOUBLE PRECISION,
    customer_lng             DOUBLE PRECISION
);

CREATE TABLE dim_sellers (
    seller_id                VARCHAR(50) PRIMARY KEY,
    seller_zip_code_prefix   INTEGER,
    seller_city              VARCHAR(100),
    seller_state             CHAR(2),
    seller_lat               DOUBLE PRECISION,
    seller_lng               DOUBLE PRECISION
);

CREATE TABLE dim_products (
    product_id                 VARCHAR(50) PRIMARY KEY,
    product_category_name      VARCHAR(100),
    product_category_english   VARCHAR(100),
    product_name_lenght        DOUBLE PRECISION,
    product_description_lenght DOUBLE PRECISION,
    product_photos_qty         DOUBLE PRECISION,
    product_weight_g           DOUBLE PRECISION,
    product_length_cm          DOUBLE PRECISION,
    product_height_cm          DOUBLE PRECISION,
    product_width_cm           DOUBLE PRECISION,
    product_volume_cm3         DOUBLE PRECISION
);

CREATE TABLE dim_date (
    date_key       DATE PRIMARY KEY,
    year           INTEGER NOT NULL,
    quarter        INTEGER NOT NULL,
    month          INTEGER NOT NULL,
    month_name     VARCHAR(10) NOT NULL,
    year_month     CHAR(7) NOT NULL,
    week_of_year   INTEGER NOT NULL,
    day_of_week    INTEGER NOT NULL,
    day_name       VARCHAR(10) NOT NULL,
    is_weekend     INTEGER NOT NULL
);

-- ============================================================================
-- FACT & AI-ENRICHED TABLES
-- ============================================================================

CREATE TABLE fact_orders (
    order_id                      VARCHAR(50) PRIMARY KEY,
    customer_id                   VARCHAR(50) REFERENCES dim_customers(customer_id),
    order_status                  VARCHAR(30),
    order_purchase_timestamp      TIMESTAMP,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP,
    item_count                    DOUBLE PRECISION,
    total_items_price             DOUBLE PRECISION,
    total_freight_value           DOUBLE PRECISION,
    total_order_value             DOUBLE PRECISION,
    freight_ratio                 DOUBLE PRECISION,
    primary_seller_id             VARCHAR(50) REFERENCES dim_sellers(seller_id),
    primary_product_id            VARCHAR(50) REFERENCES dim_products(product_id),
    total_payment_value           DOUBLE PRECISION,
    payment_installments_max      DOUBLE PRECISION,
    payment_records_count         DOUBLE PRECISION,
    primary_payment_type          VARCHAR(30),
    review_id                     VARCHAR(50),
    review_score                  DOUBLE PRECISION,
    has_comment                   DOUBLE PRECISION,
    customer_state                CHAR(2),
    seller_state                  CHAR(2),
    purchase_date                 DATE REFERENCES dim_date(date_key),
    is_delivered                  INTEGER,
    is_canceled                   INTEGER,
    actual_delivery_days          DOUBLE PRECISION,
    estimated_delivery_days       DOUBLE PRECISION,
    delay_days                    DOUBLE PRECISION,
    seller_prep_days              DOUBLE PRECISION,
    is_late                       DOUBLE PRECISION,
    same_state_flag               DOUBLE PRECISION,
    seller_to_buyer_km            DOUBLE PRECISION
);

CREATE TABLE fact_order_items (
    order_id            VARCHAR(50) REFERENCES fact_orders(order_id),
    order_item_id       INTEGER,
    product_id          VARCHAR(50) REFERENCES dim_products(product_id),
    seller_id           VARCHAR(50) REFERENCES dim_sellers(seller_id),
    shipping_limit_date TIMESTAMP,
    price               DOUBLE PRECISION,
    freight_value       DOUBLE PRECISION,
    item_total_value    DOUBLE PRECISION,
    freight_ratio       DOUBLE PRECISION,
    order_status        VARCHAR(30),
    purchase_date       DATE REFERENCES dim_date(date_key),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE dim_review_enriched (
    review_id            VARCHAR(50) PRIMARY KEY,
    order_id             VARCHAR(50) REFERENCES fact_orders(order_id),
    review_score         INTEGER,
    review_creation_date TIMESTAMP,
    has_comment          INTEGER,
    ai_sentiment         VARCHAR(30),
    sentiment_confidence DOUBLE PRECISION,
    complaint_theme      VARCHAR(60),
    theme_similarity     DOUBLE PRECISION
);

CREATE TABLE fact_delivery_risk (
    order_id            VARCHAR(50) PRIMARY KEY REFERENCES fact_orders(order_id),
    primary_seller_id   VARCHAR(50) REFERENCES dim_sellers(seller_id),
    purchase_date       DATE REFERENCES dim_date(date_key),
    dataset_split       VARCHAR(20),
    late_probability    DOUBLE PRECISION,
    risk_tier           VARCHAR(15),
    primary_risk_driver VARCHAR(80),
    total_order_value   DOUBLE PRECISION,
    revenue_at_risk     DOUBLE PRECISION,
    is_late             DOUBLE PRECISION
);

CREATE TABLE fact_anomalies (
    anomaly_id       VARCHAR(20) PRIMARY KEY,
    anomaly_scope    VARCHAR(20),
    entity_id        VARCHAR(50),
    anomaly_date     DATE,
    metric_name      VARCHAR(60),
    metric_value     DOUBLE PRECISION,
    severity         VARCHAR(15),
    detection_method VARCHAR(30),
    reason           TEXT
);

CREATE TABLE model_driver_summary (
    feature          VARCHAR(80) PRIMARY KEY,
    gain_importance  DOUBLE PRECISION,
    split_importance INTEGER,
    gain_share_pct   DOUBLE PRECISION
);

-- ============================================================================
-- INDEXES FOR FAST ANALYTICS & BI QUERIES
-- ============================================================================

CREATE INDEX idx_fact_orders_purchase_date ON fact_orders(purchase_date);
CREATE INDEX idx_fact_orders_customer_state ON fact_orders(customer_state);
CREATE INDEX idx_fact_orders_seller_id ON fact_orders(primary_seller_id);
CREATE INDEX idx_fact_order_items_product ON fact_order_items(product_id);
CREATE INDEX idx_dim_review_order_id ON dim_review_enriched(order_id);
CREATE INDEX idx_dim_review_theme ON dim_review_enriched(complaint_theme);
CREATE INDEX idx_fact_risk_tier ON fact_delivery_risk(risk_tier);
CREATE INDEX idx_fact_anomalies_scope_sev ON fact_anomalies(anomaly_scope, severity);
