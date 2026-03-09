#!/usr/bin/env python3
"""
generate_source_data.py
Generates synthetic pharmacy retail data for the CDC demo.
Run this AFTER the PostgreSQL container is up and the schema is created.

Usage:
  pip install psycopg2-binary
  python generate_source_data.py

Environment variables (see .env.example):
  PG_HOST     (default: localhost)
  PG_PORT     (default: 5432)
  PG_DB       (default: pharmacy_demo)
  PG_USER     (default: postgres)
  PG_PASSWORD (default: changeme_pg_password)
"""

import os
import random
import hashlib
from datetime import datetime, date, time, timedelta
from decimal import Decimal

import psycopg2
from psycopg2.extras import execute_values

PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DB = os.getenv("PG_DB", "pharmacy_demo")
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "changeme_pg_password")

random.seed(42)

# ============================================================
# REFERENCE DATA
# ============================================================

PROVINCES = {
    "Province A":  {"cities": ["City A1","City A2","City A3","City A4","City A5"], "island": "Island 1", "weight": 15},
    "Province B":  {"cities": ["City B1","City B2","City B3","City B4","City B5","City B6","City B7","City B8"], "island": "Island 1", "weight": 18},
    "Province C":  {"cities": ["City C1","City C2","City C3","City C4","City C5","City C6","City C7","City C8"], "island": "Island 1", "weight": 14},
    "Province D":  {"cities": ["City D1","City D2","City D3","City D4","City D5","City D6","City D7","City D8"], "island": "Island 1", "weight": 16},
    "Province E":  {"cities": ["City E1","City E2","City E3","City E4"], "island": "Island 1", "weight": 4},
    "Province F":  {"cities": ["City F1","City F2","City F3","City F4"], "island": "Island 1", "weight": 6},
    "Province G":  {"cities": ["City G1","City G2","City G3","City G4"], "island": "Island 2", "weight": 5},
    "Province H":  {"cities": ["City H1","City H2","City H3"], "island": "Island 2", "weight": 3},
    "Province I":  {"cities": ["City I1","City I2","City I3"], "island": "Island 2", "weight": 2},
    "Province J":  {"cities": ["City J1","City J2","City J3"], "island": "Island 2", "weight": 2},
    "Province K":  {"cities": ["City K1","City K2","City K3"], "island": "Island 2", "weight": 2},
    "Province L":  {"cities": ["City L1","City L2","City L3","City L4"], "island": "Island 3", "weight": 2},
    "Province M":  {"cities": ["City M1","City M2"], "island": "Island 4", "weight": 1},
    "Province N":  {"cities": ["City N1","City N2"], "island": "Island 4", "weight": 1},
    "Province O":  {"cities": ["City O1","City O2","City O3"], "island": "Island 5", "weight": 3},
    "Province P":  {"cities": ["City P1","City P2","City P3"], "island": "Island 5", "weight": 1},
    "Province Q":  {"cities": ["City Q1","City Q2","City Q3"], "island": "Island 3", "weight": 1},
    "Province R":  {"cities": ["City R1","City R2","City R3"], "island": "Island 3", "weight": 1},
    "Province S":  {"cities": ["City S1","City S2","City S3"], "island": "Island 6", "weight": 1},
    "Province T":  {"cities": ["City T1","City T2"], "island": "Island 7", "weight": 1},
}

CATEGORY_DATA = [
    ("Prescription Drugs", "prescription", True, "Drugs requiring prescription"),
    ("OTC Drugs", "otc", False, "Over-the-counter medications"),
    ("Limited OTC", "limited_otc", False, "Restricted OTC medications"),
    ("Vitamins & Supplements", "supplement", False, "Vitamins, minerals, supplements"),
    ("Medical Devices", "medical_device", False, "Medical devices and equipment"),
    ("Beauty & Care", "beauty", False, "Beauty and personal care products"),
    ("Nutrition", "nutrition", False, "Formula and specialty nutrition"),
    ("Herbal Medicine", "herbal", False, "Traditional and herbal remedies"),
    ("Baby Products", "baby", False, "Baby care products"),
    ("Antibiotics", "antibiotic", True, "Prescription antibiotics"),
    ("Diabetes Medication", "diabetes", True, "Diabetes treatment drugs"),
    ("Cardiovascular", "cardiovascular", True, "Heart medication"),
    ("Hypertension", "hypertension", True, "Blood pressure medication"),
    ("Pain Relief", "pain_relief", False, "Analgesics and antipyretics"),
    ("Cold & Flu", "cough_flu", False, "Cold, cough, and flu medication"),
    ("Eye Care", "eye_care", False, "Eye drops and treatments"),
    ("Dermatology", "dermatology", False, "Skin creams and treatments"),
    ("Gastrointestinal", "gastrointestinal", False, "Stomach and digestion"),
    ("Allergy", "allergy", False, "Antihistamines and allergy meds"),
    ("PPE", "ppe", False, "Masks, gloves, protective equipment"),
    ("Sanitizers", "sanitizer", False, "Hand sanitizer and disinfectant"),
    ("Respiratory", "respiratory", True, "Inhalers and asthma drugs"),
    ("Contraception", "contraception", False, "Contraceptive products"),
    ("Cholesterol", "cholesterol", True, "Cholesterol-lowering drugs"),
    ("Wound Care", "wound_care", False, "Bandages, plasters, wound care"),
]

MEDICINE_BRANDS = [
    "Paracetamol","Amoxicillin","Metformin","Amlodipine","Omeprazole","Cetirizine",
    "Ibuprofen","Dexamethasone","Ranitidine","Loratadine","Captopril","Glimepiride",
    "Simvastatin","Ciprofloxacin","Salbutamol","Diclofenac","Mefenamic Acid",
    "Clopidogrel","Lansoprazole","Azithromycin","Chloramphenicol","Doxycycline",
    "Methylprednisolone","Ketoconazole","Acyclovir","Nifedipine","Bisoprolol",
    "Candesartan","Valsartan","Atorvastatin","Gabapentin","Tramadol",
]

PRODUCT_BRANDS = [
    "PharmaCorp","BioGen","MediLab","HealthFirst","CureWell",
    "VitaPlus","PharmaLine","GenMed","NovaCare","GlobalPharma",
    "ZenithHealth","PrimeMed","ApexBio","NeoPharm","BlueCross",
    "MedTrust","SynergyHealth","CoreMed","WellPath","PureLife",
    "NutriGen","HerbalOne","CareFirst","MedPrime","VitalCure",
    "RapidMed","LifeScience","OmniHealth",
]

SUPPLEMENT_NAMES = [
    "Vitamin C 1000mg","Vitamin D3","Vitamin E","Vitamin B Complex","Multivitamin",
    "Omega-3 Fish Oil","Calcium + D3","Iron Supplement","Zinc","Probiotics",
    "Glutathione","Collagen","Spirulina","Curcumin","Propolis",
    "Vitamin A","Folic Acid","Biotin","Magnesium","CoQ10",
]

BEAUTY_PRODUCTS = [
    "Sunscreen SPF 50","Moisturizer","Facial Wash","Toner","Serum Vitamin C",
    "Lip Balm","Hand Cream","Body Lotion","Micellar Water","Eye Cream",
    "Night Cream","Sheet Mask","Aloe Vera Gel","Anti-Aging Cream","Whitening Cream",
]

BABY_PRODUCTS = [
    "Baby Formula A","Baby Formula B","Baby Diapers","Baby Wipes",
    "Baby Oil","Baby Powder","Baby Shampoo","Baby Balm","Essential Oil",
    "Baby Cream","Diaper Rash Cream",
]

HERBAL_PRODUCTS = [
    "Herbal Tonic","Turmeric Extract","Wild Honey","Ginger Capsule",
    "Black Seed Oil","Olive Oil Supplement","Detox Tea","Red Ginger",
    "Noni Capsule","Fish Oil Herbal",
]

SUPPLIER_NAMES = [
    "PharmaCorp Inc","BioGen Labs","MediLab Corp","HealthFirst Supply",
    "CureWell Pharmaceuticals","VitaPlus Distribution","PharmaLine Industries","GenMed Corp",
    "NovaCare Pharma","GlobalPharma Trading","ZenithHealth Labs",
    "PrimeMed Supply","ApexBio Industries","NeoPharm Corp",
    "BlueCross Pharma","MedTrust Distribution","SynergyHealth Labs",
    "CoreMed Supply","WellPath Pharma","PureLife Industries",
    "NutriGen Corp","HerbalOne Supply","CareFirst Distribution",
    "MedPrime Trading","VitalCure Labs","RapidMed Wholesale",
    "National Pharma Distributor","Community Health Supply","Premium Pharma Corp",
    "MegaPharma Distribution","United Pharma Supply","Millennium Pharma",
]

DISCOUNT_PROGRAMS = [
    ("Government Health Insurance", "GOV-INS", "government", 100.0, None, "Government health insurance program"),
    ("Health Card Program", "HEALTH-CARD", "government", 100.0, None, "Health card for low-income families"),
    ("Silver Member Discount", "MBR-SLV", "loyalty", 5.0, 50000, "Discount for Silver tier members"),
    ("Gold Member Discount", "MBR-GLD", "loyalty", 10.0, 100000, "Discount for Gold tier members"),
    ("Platinum Member Discount", "MBR-PLT", "loyalty", 15.0, 200000, "Discount for Platinum tier members"),
    ("Health Day Promo", "HLTH-DAY", "seasonal", 20.0, 150000, "National Health Day promotion"),
    ("Holiday Promo", "HOLIDAY", "seasonal", 15.0, 100000, "Holiday season promotion"),
    ("Year-End Sale", "YEAREND", "seasonal", 25.0, 200000, "Year-end clearance sale"),
    ("National Day Promo", "NATL-DAY", "seasonal", 17.0, 170000, "National Day promotion"),
    ("Family Promo", "FAMILY", "seasonal", 10.0, 80000, "Family products promotion"),
    ("Corporate Partner A", "CORP-A", "corporate", 10.0, 100000, "Corporate partner A discount"),
    ("Corporate Partner B", "CORP-B", "corporate", 8.0, 80000, "Corporate partner B discount"),
    ("Corporate Partner C", "CORP-C", "corporate", 7.0, 70000, "Corporate partner C discount"),
    ("Senior Discount", "SENIOR", "special", 10.0, 100000, "Discount for seniors 60+"),
    ("Student Discount", "STUDENT", "special", 5.0, 30000, "Discount for students"),
    ("Buy 2 Get 1", "B2G1", "promotion", 33.0, None, "Buy 2 get 1 free on select items"),
    ("Cashback Wallet A", "CB-WLTA", "cashback", 10.0, 50000, "Cashback via digital wallet A"),
    ("Cashback Wallet B", "CB-WLTB", "cashback", 10.0, 50000, "Cashback via digital wallet B"),
    ("Cashback Wallet C", "CB-WLTC", "cashback", 15.0, 30000, "Cashback via digital wallet C"),
    ("Flash Sale", "FLASH", "promotion", 30.0, 100000, "Flash sale on selected products"),
]

PAYMENT_METHODS = ["cash","debit_card","credit_card","wallet_a","wallet_b","wallet_c","wallet_d","qris","transfer"]
COURIERS = ["Express A","Express B","Courier C","Courier D","Courier E","Courier F","Internal Courier"]
STORE_TYPES = ["retail","hospital_pharmacy","clinic_pharmacy","mall","mini_market"]
EMPLOYEE_ROLES = ["pharmacist","assistant_pharmacist","cashier","store_manager","warehouse_staff"]
LOYALTY_TIERS = ["bronze","silver","gold","platinum"]
MOVEMENT_TYPES = ["sale","purchase_in","return","adjustment","transfer_in","transfer_out","expired"]
GENDERS = ["male","female"]

FIRST_NAMES_M = ["Alex","Brian","Carlos","David","Eric","Frank","George","Henry","Ivan","James",
    "Kevin","Leo","Mike","Nathan","Oscar","Paul","Ryan","Steve","Tom","Victor",
    "William","Yusuf","Aaron","Ben","Chris","Daniel","Edward","Gary","Hugo","Ian"]
FIRST_NAMES_F = ["Alice","Beth","Clara","Diana","Eva","Fiona","Grace","Helen","Iris","Jane",
    "Karen","Laura","Maria","Nina","Olivia","Paula","Rachel","Sarah","Tina","Uma",
    "Vera","Wendy","Yara","Zoe","Anna","Bella","Dina","Emma","Flora","Gina"]
LAST_NAMES = ["Smith","Johnson","Williams","Brown","Jones","Garcia","Miller","Davis","Rodriguez","Martinez",
    "Anderson","Taylor","Thomas","Moore","Jackson","Martin","Lee","White","Harris","Clark",
    "Lewis","Robinson","Walker","Young","Allen","King"]


def gen_phone():
    prefix = random.choice(["0800","0801","0802","0803","0804","0805","0806","0807","0808","0809"])
    return f"{prefix}{random.randint(10000000,99999999)}"

def gen_email(name):
    domain = random.choice(["gmail.com","yahoo.com","outlook.com","hotmail.com"])
    clean = name.lower().replace(" ",".")
    return f"{clean}{random.randint(1,999)}@{domain}"


def main():
    conn = psycopg2.connect(host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=PG_USER, password=PG_PASSWORD)
    conn.autocommit = False
    cur = conn.cursor()

    print("=== Generating Pharmacy Demo Synthetic Data ===\n")

    # --------------------------------------------------
    # 1. REGIONS
    # --------------------------------------------------
    print("[1/15] Generating regions...")
    regions = []
    for prov, info in PROVINCES.items():
        for city in info["cities"]:
            tz = "UTC"
            if info["island"] in ("Island 4","Island 3","Island 5"):
                tz = "UTC+1"
            elif info["island"] in ("Island 6","Island 7"):
                tz = "UTC+2"
            regions.append((prov, city, info["island"], tz))
    execute_values(cur,
        "INSERT INTO regions (province, city, island, timezone) VALUES %s",
        regions)
    conn.commit()
    cur.execute("SELECT region_id, province, city FROM regions")
    region_rows = cur.fetchall()
    region_ids = [r[0] for r in region_rows]
    region_lookup = {r[0]: (r[1], r[2]) for r in region_rows}
    print(f"  -> {len(region_rows)} regions inserted")

    # --------------------------------------------------
    # 2. PRODUCT CATEGORIES
    # --------------------------------------------------
    print("[2/15] Generating product categories...")
    cat_data = [(c[0], c[1], c[2], c[3]) for c in CATEGORY_DATA]
    execute_values(cur,
        "INSERT INTO product_categories (category_name, category_type, requires_prescription, description) VALUES %s",
        cat_data)
    conn.commit()
    cur.execute("SELECT category_id, category_type, requires_prescription FROM product_categories")
    cat_rows = cur.fetchall()
    cat_lookup = {r[0]: (r[1], r[2]) for r in cat_rows}
    print(f"  -> {len(cat_rows)} categories inserted")

    # --------------------------------------------------
    # 3. SUPPLIERS
    # --------------------------------------------------
    print("[3/15] Generating suppliers...")
    suppliers = []
    for i, name in enumerate(SUPPLIER_NAMES):
        code = f"SUP-{i+1:04d}"
        person = f"{random.choice(FIRST_NAMES_M + FIRST_NAMES_F)} {random.choice(LAST_NAMES)}"
        city = random.choice(["City A1","City B1","City D1","City C1","City G1","City E1"])
        suppliers.append((name, code, person, gen_phone(), gen_email(person), f"Street No.{random.randint(1,200)}, {city}", city, True))
    execute_values(cur,
        "INSERT INTO suppliers (supplier_name, supplier_code, contact_person, phone, email, address, city, is_active) VALUES %s",
        suppliers)
    conn.commit()
    cur.execute("SELECT supplier_id FROM suppliers")
    supplier_ids = [r[0] for r in cur.fetchall()]
    print(f"  -> {len(supplier_ids)} suppliers inserted")

    # --------------------------------------------------
    # 4. STORES (1200)
    # --------------------------------------------------
    print("[4/15] Generating 1200 stores...")
    stores = []
    store_region_map = {}
    province_weights = []
    for prov, info in PROVINCES.items():
        for city in info["cities"]:
            province_weights.append((prov, city, info["weight"]))

    weighted_regions = []
    for r in region_rows:
        rid, prov, city = r
        w = 1
        for pw in province_weights:
            if pw[0] == prov and pw[1] == city:
                w = pw[2]
                break
        weighted_regions.extend([(rid, prov, city)] * w)

    for i in range(1200):
        rid, prov, city = random.choice(weighted_regions)
        branch = i + 1
        stype = random.choices(STORE_TYPES, weights=[60,10,10,12,8])[0]
        name = f"Pharmacy {city} {branch:04d}"
        code = f"PH-{branch:04d}"
        addr = f"Street No.{random.randint(1,300)}, {city}"
        odate = date(random.randint(2010,2024), random.randint(1,12), random.randint(1,28))
        lat = random.uniform(-8.5, 5.5)
        lng = random.uniform(95.0, 141.0)
        stores.append((name, code, rid, addr, gen_phone(), stype, odate, True, round(lat,7), round(lng,7)))
        store_region_map[i] = rid

    execute_values(cur,
        "INSERT INTO stores (store_name, store_code, region_id, address, phone, store_type, open_date, is_active, latitude, longitude) VALUES %s",
        stores)
    conn.commit()
    cur.execute("SELECT store_id FROM stores")
    store_ids = [r[0] for r in cur.fetchall()]
    print(f"  -> {len(store_ids)} stores inserted")

    # --------------------------------------------------
    # 5. PRODUCTS (5000)
    # --------------------------------------------------
    print("[5/15] Generating 5000 products...")
    products = []
    cat_ids = list(cat_lookup.keys())

    for i in range(5000):
        cid = random.choice(cat_ids)
        ctype, req_rx = cat_lookup[cid]
        sid = random.choice(supplier_ids)
        brand = random.choice(PRODUCT_BRANDS)

        if ctype in ("prescription","antibiotic","diabetes","cardiovascular","hypertension","cholesterol","respiratory"):
            med = random.choice(MEDICINE_BRANDS)
            dose = random.choice(["500mg","250mg","100mg","50mg","10mg","5mg","1000mg"])
            form = random.choice(["Tablet","Caplet","Capsule","Syrup","Injection","Ointment"])
            pname = f"{med} {dose} {form}"
            price = random.randint(5000, 500000)
        elif ctype == "supplement":
            pname = random.choice(SUPPLEMENT_NAMES) + " " + brand
            price = random.randint(20000, 350000)
        elif ctype == "beauty":
            pname = random.choice(BEAUTY_PRODUCTS) + " " + brand
            price = random.randint(15000, 250000)
        elif ctype == "baby":
            pname = random.choice(BABY_PRODUCTS) + " " + brand
            price = random.randint(25000, 400000)
        elif ctype == "herbal":
            pname = random.choice(HERBAL_PRODUCTS) + " " + brand
            price = random.randint(10000, 150000)
        else:
            pname = f"Product {ctype.title()} {brand} #{i+1}"
            price = random.randint(5000, 200000)

        code = f"PRD-{i+1:05d}"
        unit = random.choice(["pcs","box","bottle","tube","strip","sachet"])
        cost = int(price * random.uniform(0.4, 0.75))
        products.append((pname, code, cid, sid, brand, unit, price, cost, True, req_rx))

    execute_values(cur,
        "INSERT INTO products (product_name, product_code, category_id, supplier_id, brand, unit, unit_price, cost_price, is_active, requires_prescription) VALUES %s",
        products)
    conn.commit()
    cur.execute("SELECT product_id, unit_price FROM products")
    product_rows = cur.fetchall()
    product_ids = [r[0] for r in product_rows]
    product_price = {r[0]: float(r[1]) for r in product_rows}
    print(f"  -> {len(product_ids)} products inserted")

    # --------------------------------------------------
    # 6. CUSTOMERS (50,000)
    # --------------------------------------------------
    NUM_CUSTOMERS = 50000
    print(f"[6/15] Generating {NUM_CUSTOMERS} customers...")
    customers = []
    for i in range(NUM_CUSTOMERS):
        gender = random.choice(GENDERS)
        if gender == "male":
            fname = random.choice(FIRST_NAMES_M)
        else:
            fname = random.choice(FIRST_NAMES_F)
        lname = random.choice(LAST_NAMES)
        name = f"{fname} {lname}"
        dob = date(random.randint(1950,2005), random.randint(1,12), random.randint(1,28))
        loyalty = random.choices(LOYALTY_TIERS, weights=[50,30,15,5])[0]
        card = f"PH-{hashlib.md5(f'{name}{i}'.encode()).hexdigest()[:10].upper()}"
        rid = random.choice(region_ids)
        sid = random.choice(store_ids)
        customers.append((name, gen_phone(), gen_email(name), gender, dob, card, loyalty, rid, sid, True))

    BATCH = 5000
    for b in range(0, len(customers), BATCH):
        execute_values(cur,
            "INSERT INTO customers (customer_name, phone, email, gender, date_of_birth, loyalty_card_number, loyalty_tier, region_id, registered_store_id, is_active) VALUES %s",
            customers[b:b+BATCH])
    conn.commit()
    cur.execute("SELECT customer_id FROM customers")
    customer_ids = [r[0] for r in cur.fetchall()]
    print(f"  -> {len(customer_ids)} customers inserted")

    # --------------------------------------------------
    # 7. EMPLOYEES (8000)
    # --------------------------------------------------
    print("[7/15] Generating 8000 employees...")
    employees = []
    for i in range(8000):
        gender = random.choice(GENDERS)
        if gender == "male":
            fname = random.choice(FIRST_NAMES_M)
        else:
            fname = random.choice(FIRST_NAMES_F)
        lname = random.choice(LAST_NAMES)
        name = f"{fname} {lname}"
        code = f"EMP-{i+1:05d}"
        sid = random.choice(store_ids)
        role = random.choices(EMPLOYEE_ROLES, weights=[15,25,35,5,20])[0]
        is_pharm = role in ("pharmacist","assistant_pharmacist")
        hdate = date(random.randint(2010,2025), random.randint(1,12), random.randint(1,28))
        employees.append((name, code, sid, role, is_pharm, hdate, True))

    execute_values(cur,
        "INSERT INTO employees (employee_name, employee_code, store_id, role, is_pharmacist, hire_date, is_active) VALUES %s",
        employees)
    conn.commit()
    cur.execute("SELECT employee_id, store_id FROM employees")
    emp_rows = cur.fetchall()
    emp_ids = [r[0] for r in emp_rows]
    store_emp_map = {}
    for eid, sid in emp_rows:
        store_emp_map.setdefault(sid, []).append(eid)
    print(f"  -> {len(emp_ids)} employees inserted")

    # --------------------------------------------------
    # 8. DISCOUNT PROGRAMS
    # --------------------------------------------------
    print("[8/15] Generating discount programs...")
    programs = []
    for p in DISCOUNT_PROGRAMS:
        sd = date(2024, 1, 1)
        ed = date(2026, 12, 31)
        if p[2] == "seasonal":
            sd = date(2025, random.randint(1,12), 1)
            ed = sd + timedelta(days=30)
        programs.append((p[0], p[1], p[2], p[3], p[4], sd, ed, True, p[5]))
    execute_values(cur,
        "INSERT INTO discount_programs (program_name, program_code, program_type, discount_percentage, discount_max_amount, start_date, end_date, is_active, description) VALUES %s",
        programs)
    conn.commit()
    cur.execute("SELECT program_id, discount_percentage, discount_max_amount, program_type FROM discount_programs")
    prog_rows = cur.fetchall()
    program_ids = [r[0] for r in prog_rows]
    prog_lookup = {r[0]: {"pct": float(r[1]), "max": float(r[2]) if r[2] else None, "type": r[3]} for r in prog_rows}
    print(f"  -> {len(program_ids)} discount programs inserted")

    # --------------------------------------------------
    # 9-11. SALES TRANSACTIONS + ITEMS + DISCOUNTS
    # --------------------------------------------------
    NUM_TRANSACTIONS = 200000
    print(f"[9/15] Generating {NUM_TRANSACTIONS} sales transactions with items and discounts...")

    tx_batch = []
    item_batch = []
    discount_batch = []
    tx_for_delivery = []
    inv_movements_sale = []

    tx_counter = 0
    start_date = date(2024, 1, 1)
    end_date = date(2026, 3, 5)
    date_range = (end_date - start_date).days

    for i in range(NUM_TRANSACTIONS):
        tx_counter += 1
        sid = random.choice(store_ids)
        cid = random.choice(customer_ids) if random.random() < 0.7 else None
        eid = random.choice(store_emp_map.get(sid, emp_ids))
        tx_date = start_date + timedelta(days=random.randint(0, date_range))
        hour = random.choices(range(7,22), weights=[3,5,8,10,10,12,12,10,8,6,5,4,3,2,1])[0]
        minute = random.randint(0,59)
        second = random.randint(0,59)
        tx_time = time(hour, minute, second)
        pay = random.choices(PAYMENT_METHODS, weights=[25,15,10,10,10,8,7,10,5])[0]
        tx_code = f"TRX-{tx_date.strftime('%Y%m%d')}-{tx_counter:07d}"

        num_items = random.choices([1,2,3,4,5,6,7,8], weights=[20,30,25,12,6,3,2,2])[0]
        selected_products = random.sample(product_ids, min(num_items, len(product_ids)))

        total = 0.0
        total_disc = 0.0
        items_for_tx = []
        for pid in selected_products:
            qty = random.choices([1,2,3,4,5], weights=[40,30,15,10,5])[0]
            price = product_price[pid]
            sub = round(price * qty, 2)
            disc = 0.0
            net = round(sub - disc, 2)
            total += sub
            items_for_tx.append((pid, qty, price, sub, disc, net))

        has_discount = random.random() < 0.35
        applied_disc_total = 0.0
        if has_discount and cid:
            prog_id = random.choice(program_ids)
            info = prog_lookup[prog_id]
            disc_amt = round(total * info["pct"] / 100.0, 2)
            if info["max"] and disc_amt > info["max"]:
                disc_amt = info["max"]
            applied_disc_total = disc_amt
            discount_batch.append((tx_counter, prog_id, disc_amt, total))

        final_items = []
        for idx, (pid, qty, price, sub, disc, net) in enumerate(items_for_tx):
            if applied_disc_total > 0 and total > 0:
                item_disc = round(applied_disc_total * (sub / total), 2)
            else:
                item_disc = 0.0
            item_net = round(sub - item_disc, 2)
            final_items.append((tx_counter, pid, qty, price, sub, item_disc, item_net))
            inv_movements_sale.append((sid, pid, "sale", -qty, tx_date))

        total_disc = applied_disc_total
        net_total = round(total - total_disc, 2)

        tx_batch.append((tx_code, sid, cid, eid, tx_date, tx_time, pay, round(total,2), round(total_disc,2), net_total, "completed"))
        item_batch.extend(final_items)

        if random.random() < 0.08:
            tx_for_delivery.append((tx_counter, sid, cid, tx_date))

        if len(tx_batch) >= 10000:
            _flush_transactions(cur, conn, tx_batch, item_batch, discount_batch)
            tx_batch, item_batch, discount_batch = [], [], []

    if tx_batch:
        _flush_transactions(cur, conn, tx_batch, item_batch, discount_batch)

    print(f"  -> {NUM_TRANSACTIONS} transactions inserted")
    print(f"  -> ~{NUM_TRANSACTIONS * 3} transaction items inserted")
    print(f"  -> discount applications inserted")

    # --------------------------------------------------
    # 12. DELIVERY ORDERS
    # --------------------------------------------------
    print(f"[12/15] Generating {len(tx_for_delivery)} delivery orders...")
    deliveries = []
    del_items = []
    for idx, (tx_id, sid, cid, tx_date) in enumerate(tx_for_delivery):
        dcode = f"DEL-{tx_date.strftime('%Y%m%d')}-{idx+1:06d}"
        courier = random.choice(COURIERS)
        city = random.choice(list(PROVINCES.keys()))
        status = random.choices(["delivered","in_transit","pending","cancelled"], weights=[70,15,10,5])[0]
        fee = random.choice([0, 5000, 8000, 10000, 12000, 15000, 20000, 25000])
        est = tx_date + timedelta(days=random.randint(1,5))
        act = est + timedelta(days=random.randint(-1,2)) if status == "delivered" else None
        deliveries.append((dcode, tx_id, sid, cid, courier, f"Delivery St. No.{random.randint(1,100)}, {city}", city, status, fee, est, act))

        num_del_items = random.randint(1,3)
        for _ in range(num_del_items):
            pid = random.choice(product_ids)
            qty = random.randint(1,3)
            del_items.append((idx+1, pid, qty))

    if deliveries:
        execute_values(cur,
            "INSERT INTO delivery_orders (delivery_code, transaction_id, store_id, customer_id, courier, delivery_address, delivery_city, delivery_status, delivery_fee, estimated_delivery_date, actual_delivery_date) VALUES %s",
            deliveries)
        conn.commit()

        cur.execute("SELECT delivery_id FROM delivery_orders ORDER BY delivery_id")
        del_ids = [r[0] for r in cur.fetchall()]
        real_del_items = []
        for i, (_, pid, qty) in enumerate(del_items):
            did_idx = i // 2
            if did_idx < len(del_ids):
                real_del_items.append((del_ids[did_idx], pid, qty))
        if real_del_items:
            execute_values(cur,
                "INSERT INTO delivery_order_items (delivery_id, product_id, quantity) VALUES %s",
                real_del_items)
        conn.commit()
    print(f"  -> {len(deliveries)} delivery orders inserted")

    # --------------------------------------------------
    # 13. INVENTORY MOVEMENTS
    # --------------------------------------------------
    NUM_INV = 100000
    print(f"[13/15] Generating {NUM_INV} inventory movements...")
    inv_batch = []
    for i in range(NUM_INV):
        sid = random.choice(store_ids)
        pid = random.choice(product_ids)
        mtype = random.choices(MOVEMENT_TYPES, weights=[35,30,5,5,10,10,5])[0]
        qty = random.randint(1,100) if mtype in ("purchase_in","transfer_in") else -random.randint(1,20)
        if mtype == "sale":
            qty = -random.randint(1,10)
        elif mtype in ("return","adjustment"):
            qty = random.choice([-5,-3,-1,1,3,5])
        elif mtype == "expired":
            qty = -random.randint(1,20)
        stock_before = random.randint(0,500)
        stock_after = max(0, stock_before + qty)
        mdate = start_date + timedelta(days=random.randint(0, date_range), hours=random.randint(0,23), minutes=random.randint(0,59))
        inv_batch.append((sid, pid, mtype, qty, mtype, None, stock_before, stock_after, mdate))

    for b in range(0, len(inv_batch), 10000):
        execute_values(cur,
            "INSERT INTO inventory_movements (store_id, product_id, movement_type, quantity, reference_type, reference_id, stock_before, stock_after, movement_date) VALUES %s",
            inv_batch[b:b+10000])
    conn.commit()
    print(f"  -> {NUM_INV} inventory movements inserted")

    # --------------------------------------------------
    # 14. PURCHASE ORDERS
    # --------------------------------------------------
    NUM_PO = 50000
    print(f"[14/15] Generating {NUM_PO} purchase orders...")
    po_batch = []
    for i in range(NUM_PO):
        sup_id = random.choice(supplier_ids)
        sid = random.choice(store_ids)
        odate = start_date + timedelta(days=random.randint(0, date_range))
        exp_del = odate + timedelta(days=random.randint(3,14))
        status = random.choices(["completed","pending","in_transit","cancelled"], weights=[60,15,20,5])[0]
        act_del = exp_del + timedelta(days=random.randint(-2,5)) if status == "completed" else None
        total = round(random.uniform(500000, 50000000), 2)
        po_code = f"PO-{odate.strftime('%Y%m%d')}-{i+1:06d}"
        po_batch.append((po_code, sup_id, sid, odate, exp_del, act_del, total, status))

    for b in range(0, len(po_batch), 10000):
        execute_values(cur,
            "INSERT INTO purchase_orders (po_code, supplier_id, store_id, order_date, expected_delivery_date, actual_delivery_date, total_amount, status) VALUES %s",
            po_batch[b:b+10000])
    conn.commit()
    print(f"  -> {NUM_PO} purchase orders inserted")

    # --------------------------------------------------
    # 15. FINAL COUNTS
    # --------------------------------------------------
    print("\n[15/15] Final row counts:")
    tables = ["regions","product_categories","stores","suppliers","products","customers",
              "employees","discount_programs","sales_transactions","sales_transaction_items",
              "delivery_orders","delivery_order_items","inventory_movements","purchase_orders",
              "discount_applications"]
    for t in tables:
        cur.execute(f"SELECT COUNT(*) FROM {t}")
        cnt = cur.fetchone()[0]
        print(f"  {t:35s} -> {cnt:>10,} rows")

    cur.close()
    conn.close()
    print("\n=== Data generation complete! ===")


def _flush_transactions(cur, conn, tx_batch, item_batch, discount_batch):
    execute_values(cur,
        "INSERT INTO sales_transactions (transaction_code, store_id, customer_id, employee_id, transaction_date, transaction_time, payment_method, total_amount, total_discount, net_amount, status) VALUES %s",
        tx_batch)
    conn.commit()

    if item_batch:
        execute_values(cur,
            "INSERT INTO sales_transaction_items (transaction_id, product_id, quantity, unit_price, subtotal, discount_amount, net_amount) VALUES %s",
            item_batch)
        conn.commit()

    if discount_batch:
        execute_values(cur,
            "INSERT INTO discount_applications (transaction_id, program_id, discount_amount, original_amount) VALUES %s",
            discount_batch)
        conn.commit()


if __name__ == "__main__":
    main()
