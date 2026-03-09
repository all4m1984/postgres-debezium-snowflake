# Run Guide

## Prerequisites

- **Docker Desktop** installed and running
- **Python 3.8+** with `pip`
- **Snowflake account** with SYSADMIN and ACCOUNTADMIN access
- **Snowflake key pair** for Kafka connector authentication

---

## Architecture

```
PostgreSQL 9.6 + wal2json (Docker) --> Debezium 1.9.7 (Docker) --> Kafka (Docker) --> Snowflake Kafka Connector
    |                                                                                     |
  Source DB                                                                       Bronze (Raw CDC)
                                                                                         |
                                                                                 Silver (Dynamic Tables)
                                                                                   [TARGET_LAG = DOWNSTREAM for mid-tier]
                                                                                   [Explicit lag for root/leaf tables]
                                                                                         |
                                                                                  Gold (Dynamic Tables)
                                                                                         |
                                                                                 Streamlit Dashboard
```

---

## Quick Start

```bash
# 1. Copy and fill in environment variables
cp .env.example .env
# Edit .env with your Snowflake credentials and desired passwords

# 2. Start Docker stack
docker-compose up -d --build

# 3. Wait for all services to be healthy (~2-3 min)
docker-compose ps

# 4. Generate synthetic data
pip install psycopg2-binary
python generate_source_data.py

# 5. Run Snowflake setup (in Snowsight)
#    01_setup_infrastructure.sql
#    03_create_silver_dynamic_tables.sql
#    04_create_gold_dynamic_tables.sql

# 6. Configure and register connectors
#    Edit snowflake_sink_connector.json with your Snowflake credentials
bash setup_connectors.sh

# 7. Wait for data to flow (~5-10 min for initial snapshot)
# 8. Deploy dashboard
#    06_deploy_streamlit.sql
```

---

## Step-by-Step Execution

### Phase 1: Docker Infrastructure

> **System:** Local machine (Docker)

#### Step 1.1: Configure Environment

```bash
cp .env.example .env
# Edit .env with your passwords and Snowflake connection info
```

#### Step 1.2: Build the Custom PostgreSQL Image

This demo requires a custom PG 9.6 image with the `wal2json` plugin:

```bash
# If you don't have the pg96-wal2json image, build it:
# (See DEMO_PLAN.md for why wal2json is required instead of pgoutput)
```

**IMPORTANT**: PostgreSQL 9.6 does NOT support `pgoutput` (requires PG 10+). The `wal2json` plugin must be compiled into the image. The Docker image `pg96-wal2json:9.6` must be available locally.

#### Step 1.3: Start Docker Stack

```bash
docker-compose up -d --build
```

This starts 5 services:

| Service | Port | Description |
|---------|------|-------------|
| postgres | 5432 | PostgreSQL 9.6 + wal2json |
| zookeeper | 2181 | Kafka dependency |
| kafka | 29092 | Message broker |
| kafka-connect | 8083 | Debezium + Snowflake connectors |
| kafka-ui | 8080 | Web UI for monitoring |

#### Step 1.4: Verify All Services Are Running

```bash
docker-compose ps
# Wait until all services show healthy (2-3 minutes)

curl http://localhost:8083/connectors
# Should return: []
```

#### Step 1.5: Verify PostgreSQL Schema

```bash
docker exec -it pharmacy-demo-postgres psql -U postgres -d pharmacy_demo -c "\dt"
# Should show 15 tables
```

---

### Phase 2: Load Source Data

> **System:** Local machine (Python)

```bash
pip install psycopg2-binary
python generate_source_data.py
```

Takes 3-5 minutes. Generates ~500K+ rows across 15 tables.

**Environment variables** (from `.env` or command line):

| Variable | Default | Description |
|----------|---------|-------------|
| PG_HOST | localhost | PostgreSQL host |
| PG_PORT | 5432 | PostgreSQL port |
| PG_DB | pharmacy_demo | Database name |
| PG_USER | postgres | Username |
| PG_PASSWORD | changeme_pg_password | Password |

---

### Phase 3: Snowflake Setup

> **System:** Snowflake (Snowsight worksheet or SnowSQL)

Run these SQL scripts **in order**:

#### Step 3.1: Infrastructure

```sql
-- Run: 01_setup_infrastructure.sql
-- Creates: database, schemas (BRONZE/SILVER/GOLD/ANALYTICS), warehouses, roles
```

**Note:** This script switches between SYSADMIN and ACCOUNTADMIN. Ensure you have ACCOUNTADMIN access.

#### Step 3.2: Bronze Tables

> **SKIP this step.** Bronze tables are auto-created by the Snowflake Kafka Connector
> with `schematization + schema evolution` enabled.
>
> **IMPORTANT**: Do NOT pre-create Bronze tables. The connector manages the schema.
>
> **Data type notes** (Debezium + wal2json serialization):
> - DATE columns -> epoch days (NUMBER)
> - TIME columns -> milliseconds since midnight (NUMBER)
> - TIMESTAMP columns -> epoch milliseconds (NUMBER)
> - NUMERIC/DECIMAL columns -> FLOAT
> - Some INTEGER FKs may arrive as TEXT
> - Debezium metadata: `__OP`, `__TABLE`, `__SOURCE_TS_MS`, `__DELETED`

#### Step 3.3: Silver Dynamic Tables

```sql
-- Run: 03_create_silver_dynamic_tables.sql
-- Creates: 13 Silver Dynamic Tables (8 dimensions + 5 facts)
-- Features: epoch->date/timestamp conversion, TRY_CAST for text FKs, CDC delete filtering
```

**TARGET_LAG strategy:**
- `DOWNSTREAM` for mid-tier DTs that have downstream DT consumers (DIM_REGIONS, DIM_STORES, DIM_PRODUCTS, etc.)
- Explicit lag for root DTs (FACT_SALES = 1 min) and leaf DTs (DIM_EMPLOYEES = 10 min)

#### Step 3.4: Gold Dynamic Tables

```sql
-- Run: 04_create_gold_dynamic_tables.sql
-- Creates: 11 Gold Dynamic Tables (aggregates and KPIs)
```

**TARGET_LAG strategy:**
- `DOWNSTREAM` for mid-tier Gold DTs (DAILY_SALES_BY_STORE, DAILY_SALES_BY_PRODUCT, INVENTORY_TURNOVER)
- Explicit lag for leaf DTs (DAILY_SALES_BY_REGION = 5 min, CUSTOMER_LOYALTY_METRICS = 1 hr, etc.)

---

### Phase 4: Configure CDC Pipeline

> **System:** Local machine (bash)

#### Step 4.1: Generate Snowflake Key Pair

```bash
openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out snowflake_key.p8 -nocrypt
openssl rsa -in snowflake_key.p8 -pubout -out snowflake_key.pub
```

#### Step 4.2: Register Public Key in Snowflake

```sql
ALTER USER <your_user> SET RSA_PUBLIC_KEY='<paste public key content without header/footer>';
```

#### Step 4.3: Update Snowflake Sink Connector Config

Edit `snowflake_sink_connector.json` and replace:

| Placeholder | Example |
|------------|---------|
| `<SNOWFLAKE_ACCOUNT>` | `xy12345.ap-southeast-1` |
| `<SNOWFLAKE_USER>` | `YOUR_USERNAME` |
| `<PASTE_PRIVATE_KEY_CONTENT_HERE>` | Contents of `snowflake_key.p8` (single line, no header/footer) |

#### Step 4.4: Update Debezium Connector Config (if needed)

The `debezium_connector.json` references `${PG_DB:-pharmacy_demo}` and `${DEBEZIUM_PASSWORD:-changeme_debezium_password}`. If using environment variable substitution, ensure your Kafka Connect supports it. Otherwise, edit the values directly.

#### Step 4.5: Register Connectors

```bash
bash setup_connectors.sh
```

#### Step 4.6: Monitor Data Flow

Open **Kafka UI**: http://localhost:8080

Check connector status:
```bash
curl http://localhost:8083/connectors/pharmacy-demo-pg-source/status | python3 -m json.tool
curl http://localhost:8083/connectors/pharmacy-demo-snowflake-sink/status | python3 -m json.tool
```

---

### Phase 5: Verify Data Pipeline

> **System:** Snowflake

```sql
SELECT COUNT(*) FROM PHARMACY_DEMO.BRONZE.RAW_STORES;              -- ~1200
SELECT COUNT(*) FROM PHARMACY_DEMO.BRONZE.RAW_SALES_TRANSACTIONS;  -- ~200000
SELECT COUNT(*) FROM PHARMACY_DEMO.BRONZE.RAW_CUSTOMERS;           -- ~50000

SELECT NAME, SCHEMA_NAME, TARGET_LAG_SEC,
       LATEST_DATA_TIMESTAMP, SCHEDULING_STATE
FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLES(RESULT_LIMIT => 10000))
WHERE DATABASE_NAME = 'PHARMACY_DEMO'
ORDER BY SCHEMA_NAME, NAME;
```

---

### Phase 6: Deploy Dashboard

> **System:** Snowflake (Snowsight or SnowSQL)

```sql
-- Run: 06_deploy_streamlit.sql
```

Navigate in Snowsight: **Streamlit** > **PHARMACY_DEMO_DASHBOARD**

---

### Phase 7: Live CDC Demo

> **System:** PostgreSQL (via Docker)

```bash
docker exec -it pharmacy-demo-postgres psql -U postgres -d pharmacy_demo
```

Run statements from `07_demo_cdc_changes.sql` step by step:

| Step | Action | Wait | Verify In |
|------|--------|------|-----------|
| 1 | INSERT new store | 1-2 min | `BRONZE.RAW_STORES` -> `SILVER.DIM_STORES` |
| 2 | INSERT new customers | 1-2 min | `BRONZE.RAW_CUSTOMERS` -> `SILVER.DIM_CUSTOMERS` |
| 3 | INSERT sales transaction | 1-2 min | `BRONZE` -> `SILVER.FACT_SALES` -> `GOLD.DAILY_SALES_BY_STORE` |
| 4 | INSERT delivery order | 1-2 min | `BRONZE` -> `SILVER.FACT_DELIVERY` |
| 5 | INSERT inventory movement | 1-2 min | `BRONZE.RAW_INVENTORY_MOVEMENTS` |
| 6 | UPDATE store address | 1-2 min | Updated in Bronze and Silver |
| 7 | UPDATE delivery status | 1-2 min | Status change propagated |
| 8 | INSERT 50 transactions (burst) | 2-3 min | Watch Gold aggregates update |
| 9 | DELETE customer | 1-2 min | Record filtered in Silver (`WHERE __OP != 'd'`) |

---

### Phase 8: Validate CDC Pipeline

> **System:** Snowflake (Snowsight worksheet)

After running `07_demo_cdc_changes.sql` and waiting **2-5 minutes**:

```sql
-- Run: 08_validate_cdc_pipeline.sql
```

| Test | What It Validates |
|------|-------------------|
| Test 1 | All 15 Bronze tables have data |
| Test 2 | UPDATE changes propagated (store address, delivery status) |
| Test 3 | DELETE captured with `__OP = 'd'` |
| Test 4 | Batch INSERT (50 transactions) arrived |
| Test 5 | Silver Dynamic Tables refreshed and reflect CDC changes |
| Test 6 | Data type conversions correct (epoch -> date/timestamp/time) using `SYSTEM$TYPEOF()` |
| Test 7 | Gold aggregates updated (uses `CURRENT_DATE - 1` for timezone safety) |
| Test 8 | End-to-end latency / Dynamic Table freshness (compares against `TARGET_LAG_SEC * 2`) |

---

## File Inventory

| File | System | Description |
|------|--------|-------------|
| `.env.example` | Local | Environment variables template |
| `docker-compose.yml` | Docker (local) | Infrastructure stack |
| `Dockerfile.kafka-connect` | Docker (local) | Custom Kafka Connect image |
| `postgres-init/00_pg_hba.sh` | Docker (auto-run) | Adds replication entry to pg_hba.conf |
| `postgres-init/01_create_schema.sql` | Docker (auto-run) | PostgreSQL schema + debezium_user setup |
| `generate_source_data.py` | Local (Python) | Synthetic data generator |
| `debezium_connector.json` | Docker (Kafka Connect API) | Debezium source config |
| `snowflake_sink_connector.json` | Docker (Kafka Connect API) | Snowflake sink config |
| `setup_connectors.sh` | Local (bash) | Register connectors script |
| `01_setup_infrastructure.sql` | Snowflake | DB, schemas, warehouses, roles |
| `02_create_bronze_tables.sql` | Reference only | Bronze schema docs (auto-created by connector) |
| `03_create_silver_dynamic_tables.sql` | Snowflake | Silver Dynamic Tables (DOWNSTREAM + explicit lag) |
| `04_create_gold_dynamic_tables.sql` | Snowflake | Gold Dynamic Tables (DOWNSTREAM + explicit lag) |
| `05_streamlit_dashboard.py` | Snowflake (SiS) | Dashboard app (6 pages) |
| `06_deploy_streamlit.sql` | Snowflake | Deploy dashboard |
| `07_demo_cdc_changes.sql` | PostgreSQL (Docker) | Live CDC demo script |
| `08_validate_cdc_pipeline.sql` | Snowflake | CDC pipeline validation |

---

## Troubleshooting

### Kafka Connect won't start
```bash
docker-compose logs kafka-connect
docker-compose restart kafka-connect
```

### Debezium connector fails
```bash
curl http://localhost:8083/connectors/pharmacy-demo-pg-source/status | python3 -m json.tool
docker exec -it pharmacy-demo-postgres psql -U postgres -c "SELECT * FROM pg_replication_slots;"
```

### No data in Bronze tables
1. Check Kafka topics have messages: http://localhost:8080
2. Check Snowflake sink status
3. Verify key pair authentication is correct
4. Bronze tables are auto-created — do NOT pre-create them
5. The connector uses `topic2table.map` for clean `RAW_*` table names
6. If tables exist but empty, reset consumer offsets:
   ```bash
   docker exec pharmacy-demo-kafka kafka-consumer-groups --bootstrap-server kafka:9092 \
     --group connect-pharmacy-demo-snowflake-sink --reset-offsets --to-earliest --all-topics --execute
   ```

### Dynamic Tables not refreshing
```sql
SELECT NAME, SCHEMA_NAME, TARGET_LAG_SEC,
       LATEST_DATA_TIMESTAMP, SCHEDULING_STATE
FROM TABLE(INFORMATION_SCHEMA.DYNAMIC_TABLES(RESULT_LIMIT => 10000))
WHERE DATABASE_NAME = 'PHARMACY_DEMO';

SHOW WAREHOUSES LIKE 'PHARMACY_DEMO_DT_WH';
```

**IMPORTANT**: Use `TARGET_LAG_SEC` (not `TARGET_LAG`), `LATEST_DATA_TIMESTAMP` (not `LAST_COMPLETED_REFRESH_TIME`), and pass `RESULT_LIMIT => 10000` for WHERE to work.

### PostgreSQL 9.6 + wal2json
- `pgoutput` is NOT available on PG 9.6 (requires PG 10+)
- `CREATE PUBLICATION` is NOT supported on PG 9.6
- Debezium must use `"plugin.name": "wal2json"`
- `wal_level = logical` must be set

```bash
docker exec -it pharmacy-demo-postgres psql -U postgres -c "SHOW wal_level;"
# Should return: logical
```

### Date/Time query mismatches
Snowflake session timezone may differ from PostgreSQL. Use `CURRENT_DATE - 1` for recent-data queries or set:
```sql
ALTER SESSION SET TIMEZONE = 'UTC';
```

---

## Cleanup

```bash
docker-compose down -v
```

```sql
-- In Snowflake:
DROP DATABASE PHARMACY_DEMO;
DROP WAREHOUSE PHARMACY_DEMO_WH;
DROP WAREHOUSE PHARMACY_DEMO_DT_WH;
DROP ROLE PHARMACY_DEMO_INGESTION_ROLE;
DROP ROLE PHARMACY_DEMO_TRANSFORM_ROLE;
DROP ROLE PHARMACY_DEMO_ANALYST_ROLE;
```
