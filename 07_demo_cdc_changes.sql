-- ============================================================
-- 07_demo_cdc_changes.sql
-- Pharmacy CDC Demo - Live CDC Demonstration Script
-- Run these statements in PostgreSQL (via psql or pgAdmin)
-- to demonstrate real-time data propagation through the pipeline:
--   PostgreSQL -> Debezium -> Kafka -> Snowflake Bronze
--   -> Silver Dynamic Tables -> Gold Dynamic Tables -> Dashboard
-- ============================================================

-- ============================================================
-- STEP 1: INSERT - New Store Opening
-- ============================================================
INSERT INTO stores (store_name, store_code, region_id, address, phone, store_type, open_date, is_active, latitude, longitude)
VALUES ('Pharmacy Demo Store 001', 'PH-DEMO-001', 1, 'Demo Street No.1', '08211234567', 'retail', CURRENT_DATE, true, -6.1754, 106.8272);

-- ============================================================
-- STEP 2: INSERT - New Customers
-- ============================================================
INSERT INTO customers (customer_name, phone, email, gender, date_of_birth, loyalty_card_number, loyalty_tier, region_id, registered_store_id, is_active)
VALUES
  ('Demo Customer Alpha', '08129990001', 'demo.alpha@example.com', 'male', '1990-01-15', 'PH-DEMO-ALPHA', 'gold', 1, 1, true),
  ('Demo Customer Beta', '08129990002', 'demo.beta@example.com', 'female', '1985-06-20', 'PH-DEMO-BETA', 'platinum', 1, 1, true);

-- ============================================================
-- STEP 3: INSERT - New Sales Transaction (with items)
-- ============================================================
INSERT INTO sales_transactions (transaction_code, store_id, customer_id, employee_id, transaction_date, transaction_time, payment_method, total_amount, total_discount, net_amount, status)
VALUES ('TRX-DEMO-001', 1, 1, 1, CURRENT_DATE, CURRENT_TIME, 'qris', 250000, 25000, 225000, 'completed');

INSERT INTO sales_transaction_items (transaction_id, product_id, quantity, unit_price, subtotal, discount_amount, net_amount)
VALUES
  (currval('sales_transactions_transaction_id_seq'), 1, 2, 75000, 150000, 15000, 135000),
  (currval('sales_transactions_transaction_id_seq'), 2, 1, 100000, 100000, 10000, 90000);

INSERT INTO discount_applications (transaction_id, program_id, discount_amount, original_amount)
VALUES (currval('sales_transactions_transaction_id_seq'), 1, 25000, 250000);

-- ============================================================
-- STEP 4: INSERT - Delivery Order
-- ============================================================
INSERT INTO delivery_orders (delivery_code, transaction_id, store_id, customer_id, courier, delivery_address, delivery_city, delivery_status, delivery_fee, estimated_delivery_date)
VALUES ('DEL-DEMO-001', currval('sales_transactions_transaction_id_seq'), 1, 1, 'Express A', 'Demo Delivery St. No.1', 'City A1', 'pending', 15000, CURRENT_DATE + INTERVAL '1 day');

-- ============================================================
-- STEP 5: INSERT - Inventory Movement
-- ============================================================
INSERT INTO inventory_movements (store_id, product_id, movement_type, quantity, reference_type, stock_before, stock_after, movement_date)
VALUES (1, 1, 'sale', -2, 'sale', 100, 98, NOW());

-- ============================================================
-- WAIT 1-2 MINUTES FOR DATA TO PROPAGATE
-- Then check in Snowflake:
--   SELECT * FROM PHARMACY_DEMO.BRONZE.RAW_STORES WHERE STORE_CODE = 'PH-DEMO-001';
--   SELECT * FROM PHARMACY_DEMO.SILVER.DIM_STORES WHERE STORE_CODE = 'PH-DEMO-001';
-- ============================================================

-- ============================================================
-- STEP 6: UPDATE - Store address change
-- ============================================================
UPDATE stores SET address = 'Demo Street No.1 UPDATED', updated_at = NOW()
WHERE store_code = 'PH-DEMO-001';

-- ============================================================
-- STEP 7: UPDATE - Delivery status change (pending -> delivered)
-- ============================================================
UPDATE delivery_orders SET delivery_status = 'delivered', actual_delivery_date = CURRENT_DATE, updated_at = NOW()
WHERE delivery_code = 'DEL-DEMO-001';

-- ============================================================
-- WAIT 1-2 MINUTES FOR UPDATES TO PROPAGATE
-- Then verify in Snowflake:
--   SELECT * FROM PHARMACY_DEMO.BRONZE.RAW_STORES WHERE STORE_CODE = 'PH-DEMO-001';
--   -- Should show updated address
--   SELECT * FROM PHARMACY_DEMO.SILVER.FACT_DELIVERY WHERE DELIVERY_CODE = 'DEL-DEMO-001';
--   -- Should show delivered status
-- ============================================================

-- ============================================================
-- STEP 8: INSERT - Batch of new transactions (simulate burst)
-- ============================================================
DO $$
DECLARE
    i INTEGER;
    tx_id INTEGER;
BEGIN
    FOR i IN 1..50 LOOP
        INSERT INTO sales_transactions (transaction_code, store_id, customer_id, employee_id, transaction_date, transaction_time, payment_method, total_amount, total_discount, net_amount, status)
        VALUES (
            'TRX-DEMO-BATCH-' || LPAD(i::TEXT, 3, '0'),
            (1 + (i % 10)),
            (1 + (i % 100)),
            (1 + (i % 50)),
            CURRENT_DATE,
            CURRENT_TIME,
            CASE i % 4 WHEN 0 THEN 'cash' WHEN 1 THEN 'qris' WHEN 2 THEN 'debit_card' ELSE 'wallet_b' END,
            50000 + (i * 10000),
            5000 + (i * 1000),
            45000 + (i * 9000),
            'completed'
        ) RETURNING transaction_id INTO tx_id;

        INSERT INTO sales_transaction_items (transaction_id, product_id, quantity, unit_price, subtotal, discount_amount, net_amount)
        VALUES (tx_id, (1 + (i % 100)), 1 + (i % 5), 25000 + (i * 5000), (1 + (i % 5)) * (25000 + (i * 5000)), 5000, (1 + (i % 5)) * (25000 + (i * 5000)) - 5000);
    END LOOP;
END $$;

-- ============================================================
-- STEP 9: DELETE - Remove demo customer (shows CDC delete handling)
-- ============================================================
DELETE FROM customers WHERE loyalty_card_number = 'PH-DEMO-BETA';

-- ============================================================
-- VERIFICATION QUERIES (Run in Snowflake after 2-5 minutes)
-- ============================================================
-- Check Bronze layer:
--   SELECT COUNT(*) FROM PHARMACY_DEMO.BRONZE.RAW_SALES_TRANSACTIONS WHERE TRANSACTION_CODE LIKE 'TRX-DEMO%';
--
-- Check Silver layer (should auto-refresh):
--   SELECT * FROM PHARMACY_DEMO.SILVER.FACT_SALES WHERE TRANSACTION_CODE LIKE 'TRX-DEMO%';
--
-- Check Gold layer (should auto-aggregate):
--   SELECT * FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_STORE WHERE TRANSACTION_DATE >= CURRENT_DATE - 1;
--
-- Check delete propagation:
--   SELECT * FROM PHARMACY_DEMO.BRONZE.RAW_CUSTOMERS WHERE LOYALTY_CARD_NUMBER = 'PH-DEMO-BETA';
--   -- Should show record with __OP = 'd'
--   SELECT * FROM PHARMACY_DEMO.SILVER.DIM_CUSTOMERS WHERE LOYALTY_CARD_NUMBER = 'PH-DEMO-BETA';
--   -- Should NOT appear (filtered out in Silver)

-- ============================================================
-- CLEANUP (Optional - after demo)
-- ============================================================
-- DELETE FROM sales_transaction_items WHERE transaction_id IN (SELECT transaction_id FROM sales_transactions WHERE transaction_code LIKE 'TRX-DEMO%');
-- DELETE FROM discount_applications WHERE transaction_id IN (SELECT transaction_id FROM sales_transactions WHERE transaction_code LIKE 'TRX-DEMO%');
-- DELETE FROM delivery_order_items WHERE delivery_id IN (SELECT delivery_id FROM delivery_orders WHERE delivery_code LIKE 'DEL-DEMO%');
-- DELETE FROM delivery_orders WHERE delivery_code LIKE 'DEL-DEMO%';
-- DELETE FROM inventory_movements WHERE store_id = 1 AND product_id = 1 AND reference_type = 'sale' AND stock_before = 100;
-- DELETE FROM sales_transactions WHERE transaction_code LIKE 'TRX-DEMO%';
-- DELETE FROM customers WHERE loyalty_card_number LIKE 'PH-DEMO%';
-- DELETE FROM stores WHERE store_code = 'PH-DEMO-001';
