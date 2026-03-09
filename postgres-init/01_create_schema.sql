-- 01_create_schema.sql
-- Pharmacy Demo - PostgreSQL Source Database Schema
-- This script runs automatically when the PostgreSQL container starts

-- ============================================================
-- REFERENCE / DIMENSION TABLES
-- ============================================================

CREATE TABLE regions (
    region_id SERIAL PRIMARY KEY,
    province VARCHAR(100) NOT NULL,
    city VARCHAR(100) NOT NULL,
    island VARCHAR(50) NOT NULL,
    timezone VARCHAR(30) DEFAULT 'Asia/Jakarta',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE product_categories (
    category_id SERIAL PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,
    category_type VARCHAR(50) NOT NULL,
    requires_prescription BOOLEAN DEFAULT FALSE,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE stores (
    store_id SERIAL PRIMARY KEY,
    store_name VARCHAR(200) NOT NULL,
    store_code VARCHAR(20) UNIQUE NOT NULL,
    region_id INTEGER REFERENCES regions(region_id),
    address TEXT,
    phone VARCHAR(20),
    store_type VARCHAR(50) DEFAULT 'retail',
    open_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    latitude NUMERIC(10,7),
    longitude NUMERIC(10,7),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE suppliers (
    supplier_id SERIAL PRIMARY KEY,
    supplier_name VARCHAR(200) NOT NULL,
    supplier_code VARCHAR(20) UNIQUE NOT NULL,
    contact_person VARCHAR(100),
    phone VARCHAR(20),
    email VARCHAR(100),
    address TEXT,
    city VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE products (
    product_id SERIAL PRIMARY KEY,
    product_name VARCHAR(300) NOT NULL,
    product_code VARCHAR(30) UNIQUE NOT NULL,
    category_id INTEGER REFERENCES product_categories(category_id),
    supplier_id INTEGER REFERENCES suppliers(supplier_id),
    brand VARCHAR(100),
    unit VARCHAR(30) DEFAULT 'pcs',
    unit_price NUMERIC(15,2) NOT NULL,
    cost_price NUMERIC(15,2),
    is_active BOOLEAN DEFAULT TRUE,
    requires_prescription BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE customers (
    customer_id SERIAL PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL,
    phone VARCHAR(20),
    email VARCHAR(100),
    gender VARCHAR(10),
    date_of_birth DATE,
    loyalty_card_number VARCHAR(30) UNIQUE,
    loyalty_tier VARCHAR(20) DEFAULT 'bronze',
    region_id INTEGER REFERENCES regions(region_id),
    registered_store_id INTEGER REFERENCES stores(store_id),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE employees (
    employee_id SERIAL PRIMARY KEY,
    employee_name VARCHAR(200) NOT NULL,
    employee_code VARCHAR(20) UNIQUE NOT NULL,
    store_id INTEGER REFERENCES stores(store_id),
    role VARCHAR(50) NOT NULL,
    is_pharmacist BOOLEAN DEFAULT FALSE,
    hire_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE discount_programs (
    program_id SERIAL PRIMARY KEY,
    program_name VARCHAR(200) NOT NULL,
    program_code VARCHAR(30) UNIQUE NOT NULL,
    program_type VARCHAR(50) NOT NULL,
    discount_percentage NUMERIC(5,2),
    discount_max_amount NUMERIC(15,2),
    start_date DATE,
    end_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- TRANSACTIONAL TABLES
-- ============================================================

CREATE TABLE sales_transactions (
    transaction_id SERIAL PRIMARY KEY,
    transaction_code VARCHAR(30) UNIQUE NOT NULL,
    store_id INTEGER REFERENCES stores(store_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    employee_id INTEGER REFERENCES employees(employee_id),
    transaction_date DATE NOT NULL,
    transaction_time TIME NOT NULL,
    payment_method VARCHAR(30) NOT NULL,
    total_amount NUMERIC(15,2) NOT NULL,
    total_discount NUMERIC(15,2) DEFAULT 0,
    net_amount NUMERIC(15,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'completed',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE sales_transaction_items (
    item_id SERIAL PRIMARY KEY,
    transaction_id INTEGER REFERENCES sales_transactions(transaction_id),
    product_id INTEGER REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(15,2) NOT NULL,
    subtotal NUMERIC(15,2) NOT NULL,
    discount_amount NUMERIC(15,2) DEFAULT 0,
    net_amount NUMERIC(15,2) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE delivery_orders (
    delivery_id SERIAL PRIMARY KEY,
    delivery_code VARCHAR(30) UNIQUE NOT NULL,
    transaction_id INTEGER REFERENCES sales_transactions(transaction_id),
    store_id INTEGER REFERENCES stores(store_id),
    customer_id INTEGER REFERENCES customers(customer_id),
    courier VARCHAR(50) NOT NULL,
    delivery_address TEXT,
    delivery_city VARCHAR(100),
    delivery_status VARCHAR(30) DEFAULT 'pending',
    delivery_fee NUMERIC(15,2) DEFAULT 0,
    estimated_delivery_date DATE,
    actual_delivery_date DATE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE delivery_order_items (
    delivery_item_id SERIAL PRIMARY KEY,
    delivery_id INTEGER REFERENCES delivery_orders(delivery_id),
    product_id INTEGER REFERENCES products(product_id),
    quantity INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE inventory_movements (
    movement_id SERIAL PRIMARY KEY,
    store_id INTEGER REFERENCES stores(store_id),
    product_id INTEGER REFERENCES products(product_id),
    movement_type VARCHAR(20) NOT NULL,
    quantity INTEGER NOT NULL,
    reference_type VARCHAR(30),
    reference_id INTEGER,
    stock_before INTEGER,
    stock_after INTEGER,
    movement_date TIMESTAMP DEFAULT NOW(),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE purchase_orders (
    po_id SERIAL PRIMARY KEY,
    po_code VARCHAR(30) UNIQUE NOT NULL,
    supplier_id INTEGER REFERENCES suppliers(supplier_id),
    store_id INTEGER REFERENCES stores(store_id),
    order_date DATE NOT NULL,
    expected_delivery_date DATE,
    actual_delivery_date DATE,
    total_amount NUMERIC(15,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE discount_applications (
    application_id SERIAL PRIMARY KEY,
    transaction_id INTEGER REFERENCES sales_transactions(transaction_id),
    program_id INTEGER REFERENCES discount_programs(program_id),
    discount_amount NUMERIC(15,2) NOT NULL,
    original_amount NUMERIC(15,2) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================
-- INDEXES
-- ============================================================

CREATE INDEX idx_stores_region ON stores(region_id);
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_supplier ON products(supplier_id);
CREATE INDEX idx_customers_region ON customers(region_id);
CREATE INDEX idx_employees_store ON employees(store_id);
CREATE INDEX idx_sales_tx_store ON sales_transactions(store_id);
CREATE INDEX idx_sales_tx_customer ON sales_transactions(customer_id);
CREATE INDEX idx_sales_tx_date ON sales_transactions(transaction_date);
CREATE INDEX idx_sales_items_tx ON sales_transaction_items(transaction_id);
CREATE INDEX idx_sales_items_product ON sales_transaction_items(product_id);
CREATE INDEX idx_delivery_tx ON delivery_orders(transaction_id);
CREATE INDEX idx_delivery_items_delivery ON delivery_order_items(delivery_id);
CREATE INDEX idx_inventory_store_product ON inventory_movements(store_id, product_id);
CREATE INDEX idx_inventory_date ON inventory_movements(movement_date);
CREATE INDEX idx_po_supplier ON purchase_orders(supplier_id);
CREATE INDEX idx_discount_app_tx ON discount_applications(transaction_id);
CREATE INDEX idx_discount_app_program ON discount_applications(program_id);

-- ============================================================
-- REPLICATION SETUP
-- ============================================================

CREATE USER debezium_user WITH REPLICATION LOGIN PASSWORD '${DEBEZIUM_PASSWORD:-changeme_debezium_password}';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO debezium_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO debezium_user;
