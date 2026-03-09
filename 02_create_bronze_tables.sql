-- ============================================================
-- 02_create_bronze_tables.sql
-- Pharmacy CDC Demo - Bronze Layer Tables
-- NOTE: These tables are AUTO-CREATED by the Snowflake Kafka
-- Connector with schematization + schema evolution enabled.
-- This script is for REFERENCE only. Do NOT run it if the
-- connector has already created the tables.
--
-- Data type notes (Debezium wal2json serialization):
--   DATE columns -> NUMBER (epoch days since 1970-01-01)
--   TIME columns -> NUMBER (milliseconds since midnight)
--   TIMESTAMP columns -> NUMBER (epoch milliseconds)
--   NUMERIC/DECIMAL columns -> FLOAT
--   Debezium metadata columns: __OP, __TABLE, __SOURCE_TS_MS, __DELETED
--   Connector metadata: RECORD_METADATA (VARIANT)
--
-- The Silver layer Dynamic Tables handle all type conversions.
-- ============================================================

USE ROLE SYSADMIN;
USE WAREHOUSE PHARMACY_DEMO_WH;
USE SCHEMA PHARMACY_DEMO.BRONZE;

-- Tables auto-created by Snowflake Kafka Connector:
--   RAW_REGIONS
--   RAW_PRODUCT_CATEGORIES
--   RAW_STORES
--   RAW_SUPPLIERS
--   RAW_PRODUCTS
--   RAW_CUSTOMERS
--   RAW_EMPLOYEES
--   RAW_DISCOUNT_PROGRAMS
--   RAW_SALES_TRANSACTIONS
--   RAW_SALES_TRANSACTION_ITEMS
--   RAW_DELIVERY_ORDERS
--   RAW_DELIVERY_ORDER_ITEMS
--   RAW_INVENTORY_MOVEMENTS
--   RAW_PURCHASE_ORDERS
--   RAW_DISCOUNT_APPLICATIONS
