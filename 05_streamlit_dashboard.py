import streamlit as st
import pandas as pd
from snowflake.snowpark.context import get_active_session

st.set_page_config(page_title="Pharmacy Analytics Dashboard", layout="wide")

session = get_active_session()

def run_query(sql):
    return session.sql(sql).to_pandas()

PAGES = [
    "Executive Summary",
    "Store Performance",
    "Product Analytics",
    "Discount & Promotion",
    "Delivery Performance",
    "Inventory Health",
]

st.sidebar.title("Pharmacy Analytics")
page = st.sidebar.radio("Navigation", PAGES)

# ============================================================
# PAGE 1: EXECUTIVE SUMMARY
# ============================================================
if page == "Executive Summary":
    st.title("Executive Summary")

    kpi = run_query("""
        SELECT
            SUM(TOTAL_REVENUE) AS TOTAL_REVENUE,
            SUM(TOTAL_TRANSACTIONS) AS TOTAL_TRANSACTIONS,
            ROUND(AVG(AVG_BASKET_SIZE), 0) AS AVG_BASKET,
            COUNT(DISTINCT STORE_ID) AS ACTIVE_STORES,
            SUM(TOTAL_DISCOUNT) AS TOTAL_DISCOUNT
        FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_STORE
    """)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Revenue", f"{kpi['TOTAL_REVENUE'].iloc[0]:,.0f}")
    c2.metric("Total Transactions", f"{kpi['TOTAL_TRANSACTIONS'].iloc[0]:,.0f}")
    c3.metric("Avg Basket Size", f"{kpi['AVG_BASKET'].iloc[0]:,.0f}")
    c4.metric("Active Stores", f"{kpi['ACTIVE_STORES'].iloc[0]:,.0f}")

    st.subheader("Daily Revenue Trend")
    daily = run_query("""
        SELECT TRANSACTION_DATE, SUM(TOTAL_REVENUE) AS REVENUE
        FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_STORE
        GROUP BY 1 ORDER BY 1
    """)
    st.line_chart(daily, x="TRANSACTION_DATE", y="REVENUE")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Revenue by Island")
        island = run_query("""
            SELECT ISLAND, SUM(TOTAL_REVENUE) AS REVENUE
            FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_REGION
            GROUP BY 1 ORDER BY 2 DESC
        """)
        st.bar_chart(island, x="ISLAND", y="REVENUE")

    with col2:
        st.subheader("Revenue by Payment Method")
        pay = run_query("""
            SELECT fs.PAYMENT_METHOD, SUM(fs.ITEM_NET_AMOUNT) AS REVENUE
            FROM PHARMACY_DEMO.SILVER.FACT_SALES fs
            GROUP BY 1 ORDER BY 2 DESC
        """)
        st.bar_chart(pay, x="PAYMENT_METHOD", y="REVENUE")

    st.subheader("Top 10 Provinces by Revenue")
    prov = run_query("""
        SELECT PROVINCE, SUM(TOTAL_REVENUE) AS REVENUE, SUM(TOTAL_TRANSACTIONS) AS TRANSACTIONS
        FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_REGION
        GROUP BY 1 ORDER BY 2 DESC LIMIT 10
    """)
    st.dataframe(prov, use_container_width=True)

# ============================================================
# PAGE 2: STORE PERFORMANCE
# ============================================================
elif page == "Store Performance":
    st.title("Store Performance")

    provinces = run_query("SELECT DISTINCT PROVINCE FROM PHARMACY_DEMO.SILVER.DIM_STORES ORDER BY 1")
    sel_prov = st.sidebar.selectbox("Province", ["All"] + provinces["PROVINCE"].tolist())

    prov_filter = ""
    if sel_prov != "All":
        prov_filter = f"WHERE PROVINCE = '{sel_prov}'"

    st.subheader("Monthly Store Rankings")
    ranking = run_query(f"""
        SELECT STORE_NAME, STORE_CODE, PROVINCE, CITY, STORE_TYPE,
               CURRENT_MONTH_REVENUE, PREV_MONTH_REVENUE, MOM_GROWTH_PCT, CURRENT_RANK
        FROM PHARMACY_DEMO.GOLD.TOP_STORES_RANKING
        {prov_filter}
        ORDER BY CURRENT_RANK LIMIT 20
    """)
    st.dataframe(ranking, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Top 10 Stores")
        top10 = ranking.head(10)[["STORE_NAME","CURRENT_MONTH_REVENUE"]]
        st.bar_chart(top10, x="STORE_NAME", y="CURRENT_MONTH_REVENUE")

    with col2:
        st.subheader("Revenue by Store Type")
        stype = run_query("""
            SELECT STORE_TYPE, SUM(TOTAL_REVENUE) AS REVENUE
            FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_STORE
            GROUP BY 1 ORDER BY 2 DESC
        """)
        st.bar_chart(stype, x="STORE_TYPE", y="REVENUE")

    st.subheader("Store Detail")
    stores_list = run_query("SELECT DISTINCT STORE_NAME FROM PHARMACY_DEMO.SILVER.DIM_STORES ORDER BY 1 LIMIT 100")
    sel_store = st.selectbox("Select Store", stores_list["STORE_NAME"].tolist())
    if sel_store:
        detail = run_query(f"""
            SELECT TRANSACTION_DATE, TOTAL_REVENUE, TOTAL_TRANSACTIONS, AVG_BASKET_SIZE
            FROM PHARMACY_DEMO.GOLD.DAILY_SALES_BY_STORE
            WHERE STORE_NAME = '{sel_store}'
            ORDER BY 1
        """)
        st.line_chart(detail, x="TRANSACTION_DATE", y="TOTAL_REVENUE")

# ============================================================
# PAGE 3: PRODUCT ANALYTICS
# ============================================================
elif page == "Product Analytics":
    st.title("Product Analytics")

    categories = run_query("SELECT DISTINCT CATEGORY_NAME FROM PHARMACY_DEMO.SILVER.DIM_PRODUCTS ORDER BY 1")
    sel_cat = st.sidebar.selectbox("Category", ["All"] + categories["CATEGORY_NAME"].tolist())

    cat_filter = ""
    if sel_cat != "All":
        cat_filter = f"WHERE CATEGORY_NAME = '{sel_cat}'"

    st.subheader("Top 20 Products by Revenue")
    top_prod = run_query(f"""
        SELECT PRODUCT_NAME, CATEGORY_NAME, BRAND,
               SUM(MONTHLY_REVENUE) AS TOTAL_REVENUE,
               SUM(MONTHLY_QUANTITY_SOLD) AS TOTAL_QTY,
               SUM(MONTHLY_PROFIT) AS TOTAL_PROFIT
        FROM PHARMACY_DEMO.GOLD.PRODUCT_PERFORMANCE
        {cat_filter}
        GROUP BY 1,2,3 ORDER BY 4 DESC LIMIT 20
    """)
    st.dataframe(top_prod, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Revenue by Category")
        cat_rev = run_query("""
            SELECT CATEGORY_NAME, SUM(MONTHLY_REVENUE) AS REVENUE
            FROM PHARMACY_DEMO.GOLD.PRODUCT_PERFORMANCE
            GROUP BY 1 ORDER BY 2 DESC LIMIT 15
        """)
        st.bar_chart(cat_rev, x="CATEGORY_NAME", y="REVENUE")

    with col2:
        st.subheader("Category by Type (Rx vs OTC)")
        cat_type = run_query("""
            SELECT CATEGORY_TYPE, SUM(MONTHLY_REVENUE) AS REVENUE
            FROM PHARMACY_DEMO.GOLD.PRODUCT_PERFORMANCE
            GROUP BY 1 ORDER BY 2 DESC
        """)
        st.bar_chart(cat_type, x="CATEGORY_TYPE", y="REVENUE")

    st.subheader("Monthly Revenue Trend by Category")
    trend = run_query("""
        SELECT MONTH, CATEGORY_NAME, SUM(MONTHLY_REVENUE) AS REVENUE
        FROM PHARMACY_DEMO.GOLD.PRODUCT_PERFORMANCE
        GROUP BY 1,2 ORDER BY 1
    """)
    pivot = trend.pivot_table(index="MONTH", columns="CATEGORY_NAME", values="REVENUE", aggfunc="sum").fillna(0)
    st.line_chart(pivot)

# ============================================================
# PAGE 4: DISCOUNT & PROMOTION
# ============================================================
elif page == "Discount & Promotion":
    st.title("Discount & Promotion Analysis")

    st.subheader("Program Summary")
    promo = run_query("""
        SELECT PROGRAM_NAME, PROGRAM_TYPE, PROGRAM_DISCOUNT_PCT,
               SUM(TIMES_APPLIED) AS TOTAL_APPLIED,
               SUM(TRANSACTIONS_WITH_DISCOUNT) AS TOTAL_TX,
               SUM(TOTAL_DISCOUNT_GIVEN) AS TOTAL_DISCOUNT,
               SUM(TOTAL_ORIGINAL_AMOUNT) AS TOTAL_ORIGINAL,
               ROUND(AVG(AVG_EFFECTIVE_DISCOUNT_PCT), 2) AS AVG_DISC_PCT
        FROM PHARMACY_DEMO.GOLD.DISCOUNT_PROGRAM_ANALYSIS
        GROUP BY 1,2,3 ORDER BY 6 DESC
    """)
    st.dataframe(promo, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Discount by Program Type")
        ptype = run_query("""
            SELECT PROGRAM_TYPE, SUM(TOTAL_DISCOUNT_GIVEN) AS TOTAL_DISCOUNT
            FROM PHARMACY_DEMO.GOLD.DISCOUNT_PROGRAM_ANALYSIS
            GROUP BY 1 ORDER BY 2 DESC
        """)
        st.bar_chart(ptype, x="PROGRAM_TYPE", y="TOTAL_DISCOUNT")

    with col2:
        st.subheader("Monthly Discount Trend")
        dtrend = run_query("""
            SELECT MONTH, SUM(TOTAL_DISCOUNT_GIVEN) AS DISCOUNT, SUM(TOTAL_ORIGINAL_AMOUNT) AS ORIGINAL
            FROM PHARMACY_DEMO.GOLD.DISCOUNT_PROGRAM_ANALYSIS
            GROUP BY 1 ORDER BY 1
        """)
        st.line_chart(dtrend, x="MONTH", y=["DISCOUNT","ORIGINAL"])

    st.subheader("Discount as % of Gross Revenue")
    ratio = run_query("""
        SELECT MONTH,
               ROUND(SUM(TOTAL_DISCOUNT_GIVEN) / NULLIF(SUM(TOTAL_ORIGINAL_AMOUNT), 0) * 100, 2) AS DISCOUNT_RATIO
        FROM PHARMACY_DEMO.GOLD.DISCOUNT_PROGRAM_ANALYSIS
        GROUP BY 1 ORDER BY 1
    """)
    st.line_chart(ratio, x="MONTH", y="DISCOUNT_RATIO")

# ============================================================
# PAGE 5: DELIVERY PERFORMANCE
# ============================================================
elif page == "Delivery Performance":
    st.title("Delivery Performance")

    kpi = run_query("""
        SELECT
            SUM(TOTAL_DELIVERIES) AS TOTAL_DEL,
            SUM(DELIVERED_COUNT) AS DELIVERED,
            SUM(CANCELLED_COUNT) AS CANCELLED,
            SUM(TOTAL_DELIVERY_FEES) AS TOTAL_FEES,
            ROUND(AVG(AVG_DELIVERY_DELAY_DAYS), 1) AS AVG_DELAY,
            ROUND(AVG(ON_TIME_PERCENTAGE), 1) AS ON_TIME_PCT
        FROM PHARMACY_DEMO.GOLD.DELIVERY_PERFORMANCE
    """)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Deliveries", f"{kpi['TOTAL_DEL'].iloc[0]:,.0f}")
    c2.metric("Delivered", f"{kpi['DELIVERED'].iloc[0]:,.0f}")
    c3.metric("Avg Delay (days)", f"{kpi['AVG_DELAY'].iloc[0]}")
    c4.metric("On-Time %", f"{kpi['ON_TIME_PCT'].iloc[0]}%")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Deliveries by Courier")
        courier = run_query("""
            SELECT COURIER, SUM(TOTAL_DELIVERIES) AS DELIVERIES,
                   ROUND(AVG(ON_TIME_PERCENTAGE), 1) AS ON_TIME_PCT
            FROM PHARMACY_DEMO.GOLD.DELIVERY_PERFORMANCE
            GROUP BY 1 ORDER BY 2 DESC
        """)
        st.dataframe(courier, use_container_width=True)
        st.bar_chart(courier, x="COURIER", y="DELIVERIES")

    with col2:
        st.subheader("Monthly Delivery Trend")
        dtrend = run_query("""
            SELECT MONTH, SUM(TOTAL_DELIVERIES) AS DELIVERIES, SUM(TOTAL_DELIVERY_FEES) AS FEES
            FROM PHARMACY_DEMO.GOLD.DELIVERY_PERFORMANCE
            GROUP BY 1 ORDER BY 1
        """)
        st.line_chart(dtrend, x="MONTH", y="DELIVERIES")

    st.subheader("Delivery Fee by Courier")
    fee = run_query("""
        SELECT COURIER, ROUND(AVG(AVG_DELIVERY_FEE), 0) AS AVG_FEE, SUM(TOTAL_DELIVERY_FEES) AS TOTAL_FEES
        FROM PHARMACY_DEMO.GOLD.DELIVERY_PERFORMANCE
        GROUP BY 1 ORDER BY 3 DESC
    """)
    st.bar_chart(fee, x="COURIER", y="TOTAL_FEES")

# ============================================================
# PAGE 6: INVENTORY HEALTH
# ============================================================
elif page == "Inventory Health":
    st.title("Inventory Health")

    alerts = run_query("""
        SELECT STOCK_STATUS, COUNT(*) AS COUNT
        FROM PHARMACY_DEMO.GOLD.UNDERSTOCK_OVERSTOCK
        GROUP BY 1 ORDER BY 2 DESC
    """)
    st.subheader("Stock Status Distribution")
    st.bar_chart(alerts, x="STOCK_STATUS", y="COUNT")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Critical Low / Out of Stock")
        critical = run_query("""
            SELECT STORE_NAME, PRODUCT_NAME, CATEGORY_NAME, CURRENT_STOCK,
                   MONTHLY_SOLD, DAYS_ON_HAND, SUGGESTED_REORDER_QTY
            FROM PHARMACY_DEMO.GOLD.UNDERSTOCK_OVERSTOCK
            WHERE STOCK_STATUS IN ('OUT_OF_STOCK','CRITICAL_LOW')
            ORDER BY DAYS_ON_HAND ASC LIMIT 20
        """)
        st.dataframe(critical, use_container_width=True)

    with col2:
        st.subheader("Overstock Alerts")
        overstock = run_query("""
            SELECT STORE_NAME, PRODUCT_NAME, CATEGORY_NAME, CURRENT_STOCK,
                   MONTHLY_SOLD, DAYS_ON_HAND
            FROM PHARMACY_DEMO.GOLD.UNDERSTOCK_OVERSTOCK
            WHERE STOCK_STATUS IN ('OVERSTOCK','CRITICAL_OVERSTOCK')
            ORDER BY DAYS_ON_HAND DESC LIMIT 20
        """)
        st.dataframe(overstock, use_container_width=True)

    st.subheader("Inventory Turnover by Category")
    turnover = run_query("""
        SELECT CATEGORY_NAME,
               ROUND(AVG(TURNOVER_RATIO), 2) AS AVG_TURNOVER,
               ROUND(AVG(DAYS_ON_HAND), 0) AS AVG_DAYS_ON_HAND
        FROM PHARMACY_DEMO.GOLD.INVENTORY_TURNOVER
        WHERE MONTH = DATE_TRUNC('month', CURRENT_DATE())
        GROUP BY 1 ORDER BY 2 DESC LIMIT 15
    """)
    st.dataframe(turnover, use_container_width=True)
    st.bar_chart(turnover, x="CATEGORY_NAME", y="AVG_TURNOVER")
