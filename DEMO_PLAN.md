# Real-Time CDC Pipeline Demo: PostgreSQL to Snowflake

## What This Demo Does

This project demonstrates an **end-to-end real-time Change Data Capture (CDC) pipeline** from a PostgreSQL 9.6 OLTP database into Snowflake, using a **Medallion Architecture** (Bronze / Silver / Gold) powered entirely by **Dynamic Tables** for transformation — no orchestration tools required.

The pipeline captures every INSERT, UPDATE, and DELETE from the source database and propagates changes through cleaned dimensions, fact tables, and business aggregates in near real-time, culminating in an interactive **Streamlit in Snowflake** dashboard.

### Architecture

```
PostgreSQL 9.6          Debezium 1.9.7          Apache Kafka          Snowflake
(Source OLTP)    CDC    (wal2json plugin)   -->  (Message Broker)  --> Kafka Connector
                                                                      (Snowpipe Streaming)
                                                                           |
                                                                     BRONZE (Raw CDC)
                                                                           |
                                                                     SILVER (Dynamic Tables)
                                                                     Cleaned dimensions + facts
                                                                           |
                                                                     GOLD (Dynamic Tables)
                                                                     Aggregates + KPIs
                                                                           |
                                                                     Streamlit Dashboard
```

### Technology Stack

| Component | Version | Purpose |
|-----------|---------|---------|
| PostgreSQL | 9.6 | Source OLTP database (Docker) |
| Debezium | 1.9.7 | CDC connector for PostgreSQL |
| Apache Kafka | 7.3.0 (Confluent) | Message broker |
| Kafka Connect | 7.3.0 (Confluent) | Connector runtime |
| Snowflake Kafka Connector | 2.1.2 | Sink to Snowflake (Snowpipe Streaming) |
| Snowflake Dynamic Tables | - | Silver + Gold layer transformations |
| Streamlit in Snowflake | - | Analytics dashboard (6 pages) |

### Data Model

The demo generates synthetic pharmacy retail data across 15 source tables:

- **Dimensions**: regions (78), product_categories (25), stores (1,200), suppliers (32), products (5,000), customers (50,000), employees (8,000), discount_programs (20)
- **Facts**: sales_transactions (200,000), sales_transaction_items (~550,000), delivery_orders (~16,000), delivery_order_items (~25,000), inventory_movements (100,000), purchase_orders (50,000), discount_applications (~42,000)

### Dynamic Table TARGET_LAG Strategy

The demo uses a deliberate `TARGET_LAG` strategy based on the dependency graph:

| Strategy | When | Tables |
|----------|------|--------|
| **DOWNSTREAM** | Mid-tier DTs with downstream DT consumers | Silver: DIM_REGIONS, DIM_PRODUCT_CATEGORIES, DIM_STORES, DIM_SUPPLIERS, DIM_PRODUCTS, DIM_CUSTOMERS, DIM_DISCOUNT_PROGRAMS, FACT_DISCOUNT. Gold: DAILY_SALES_BY_STORE, DAILY_SALES_BY_PRODUCT, INVENTORY_TURNOVER |
| **Explicit (fast)** | Root DTs reading only from Bronze | Silver: FACT_SALES (1 min), FACT_DELIVERY (5 min), FACT_INVENTORY (5 min) |
| **Explicit (slow)** | Leaf DTs consumed only by queries/dashboard | Gold: DAILY_SALES_BY_REGION (5 min), MONTHLY_STORE_PERFORMANCE (30 min), CUSTOMER_LOYALTY_METRICS (1 hr), etc. |

**Key rule**: Leaf DTs (no downstream DT consumers) must NOT use DOWNSTREAM or they will never refresh.

---

## Lessons Learned & Gotchas

### 1. PostgreSQL 9.6 Requires wal2json (NOT pgoutput)

`pgoutput` is the default logical decoding plugin starting from PostgreSQL 10. On PG 9.6 you must use `wal2json` or `decoderbufs`.

- The demo uses a custom Docker image `pg96-wal2json:9.6` with the wal2json plugin pre-compiled
- Set `"plugin.name": "wal2json"` in the Debezium connector config
- Do NOT use `CREATE PUBLICATION` — that's a PG 10+ feature and will fail on 9.6
- `wal_level = logical` must be set (handled in docker-compose.yml)

### 2. Debezium Data Type Serialization (wal2json)

Debezium with wal2json serializes PostgreSQL types differently than you might expect:

| PostgreSQL Type | Debezium Serialization | Snowflake Bronze Type | Silver Conversion |
|----------------|----------------------|----------------------|-------------------|
| `DATE` | Epoch days (integer) | `NUMBER` | `DATEADD('day', col, '1970-01-01'::DATE)` |
| `TIMESTAMP` | Epoch milliseconds | `NUMBER` | `TO_TIMESTAMP(col, 3)` |
| `TIME` | Milliseconds since midnight | `NUMBER` | `TO_TIME(TO_TIMESTAMP(col/1000))` |
| `NUMERIC/DECIMAL` | Double | `FLOAT` | Use as-is or `ROUND()` |
| `INTEGER` (some FKs) | String in some cases | `TEXT` | `TRY_CAST(col AS NUMBER)` |

**Gotcha**: Some columns that are `INTEGER` in PostgreSQL arrive as `TEXT` in Snowflake (e.g., `CUSTOMER_ID`, `ACTUAL_DELIVERY_DATE`, `REFERENCE_ID`). Always use `TRY_CAST()` for safety.

### 3. Debezium Metadata Columns (Double Underscore)

Debezium adds metadata columns with **double underscore** prefix:
- `__OP` — operation type: `r` (read/snapshot), `c` (create), `u` (update), `d` (delete)
- `__TABLE` — source table name
- `__SOURCE_TS_MS` — source timestamp in epoch milliseconds
- `__DELETED` — boolean flag for deletes

Silver Dynamic Tables filter deletes: `WHERE __OP != 'd' OR __OP IS NULL`

### 4. Snowflake Kafka Connector: Schematization + Schema Evolution

The connector is configured with:
```json
"snowflake.enable.schematization": "true",
"snowflake.schema.evolution": "ENABLE"
```

This means Bronze tables are **auto-created** by the connector — do NOT pre-create them manually or you'll get schema conflicts. The `02_create_bronze_tables.sql` file is reference-only.

### 5. topic2table.map is Required for Clean Table Names

Without `topic2table.map`, Kafka topics like `pharmacy_demo.regions` would create tables named `pharmacy_demo_regions` (dots replaced with underscores). The map routes topics to clean `RAW_*` table names.

### 6. INFORMATION_SCHEMA.DYNAMIC_TABLES() Column Names

The table function uses different column names than you might expect:

| Expected | Actual Column |
|----------|--------------|
| `TARGET_LAG` | `TARGET_LAG_SEC` (returns seconds as NUMBER) |
| `LAST_COMPLETED_REFRESH_TIME` | `LATEST_DATA_TIMESTAMP` |
| `ROWS` | Reserved keyword — must be quoted as `"ROWS"` if used |

Also: you must pass `RESULT_LIMIT => 10000` for `WHERE` clauses to work across all tables.

### 7. TYPEOF() vs SYSTEM$TYPEOF()

- `TYPEOF()` only works on **VARIANT** columns
- `SYSTEM$TYPEOF()` works on **any** data type
- Use `SYSTEM$TYPEOF()` in validation queries to check column types

### 8. Timezone Mismatch: PostgreSQL vs Snowflake

PostgreSQL `CURRENT_DATE` uses the server timezone (typically UTC or local). Snowflake `CURRENT_DATE` uses the **session timezone** (often `America/Los_Angeles` or your account default).

This can cause off-by-one date issues. For example:
- PG inserts with `CURRENT_DATE = 2026-03-09` (UTC)
- Snowflake query with `WHERE TRANSACTION_DATE = CURRENT_DATE` uses `2026-03-08` (PST)

**Fix**: Use `WHERE TRANSACTION_DATE >= CURRENT_DATE - 1` for recent-data queries, or explicitly set Snowflake session timezone: `ALTER SESSION SET TIMEZONE = 'UTC';`

### 9. Dynamic Table Stale Data Warnings

When checking freshness, don't use a hardcoded threshold. Tables have different TARGET_LAG values (from 1 minute to 1 hour). A table with `TARGET_LAG = 1 hour` appearing 15 minutes old is perfectly normal.

**Fix**: Compare `SECONDS_SINCE_REFRESH` against `TARGET_LAG_SEC * 2` (dynamic per-table threshold).

### 10. Snowflake Key Pair Authentication

The Snowflake Kafka Connector requires key pair auth (not password). Common issues:
- Private key must be in PKCS#8 format (`.p8`)
- Remove header/footer lines when pasting into connector config
- The key must be a single line (no line breaks)
- Register the public key with `ALTER USER ... SET RSA_PUBLIC_KEY='...'`

---

## File Structure

```
.
├── .env.example                    # Environment variables template
├── .gitignore                      # Git ignore (keys, .env, etc.)
├── docker-compose.yml              # Kafka + Debezium + PG stack
├── Dockerfile.kafka-connect        # Custom Kafka Connect image
├── postgres-init/
│   ├── 00_pg_hba.sh               # Allow replication connections
│   └── 01_create_schema.sql       # PostgreSQL schema + debezium user
├── generate_source_data.py         # Synthetic data generator (Python)
├── debezium_connector.json         # Debezium source connector config
├── snowflake_sink_connector.json   # Snowflake sink connector config
├── setup_connectors.sh             # Register connectors with Kafka Connect
├── 01_setup_infrastructure.sql     # Snowflake DB, schemas, warehouses, roles
├── 02_create_bronze_tables.sql     # Bronze layer reference (auto-created)
├── 03_create_silver_dynamic_tables.sql  # Silver Dynamic Tables
├── 04_create_gold_dynamic_tables.sql    # Gold Dynamic Tables
├── 05_streamlit_dashboard.py       # Streamlit dashboard (6 pages)
├── 06_deploy_streamlit.sql         # Deploy dashboard to Snowflake
├── 07_demo_cdc_changes.sql         # Live CDC demo (run in PostgreSQL)
├── 08_validate_cdc_pipeline.sql    # Pipeline validation queries
├── DEMO_PLAN.md                    # This file
└── RUN_GUIDE.md                    # Step-by-step execution guide
```
