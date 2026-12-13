"""Synthetic retail dataset generator for Business Sales & Performance Analytics.

Generates:
1. Clean, referentially valid CSV datasets inside `data/raw/`:
   - customers.csv (>= 1,000 rows)
   - products.csv (>= 100 rows)
   - orders.csv (>= 5,000 rows)
   - order_details.csv (>= 10,000 rows)
   - payments.csv (corresponding payment records, including retry & refund scenarios)
2. Intentionally dirty datasets inside `data/raw/dirty_sales_data/` containing
   controlled nulls, duplicates, inconsistent casing/whitespace, invalid dates,
   negative/out-of-range numbers, and orphaned foreign keys for data-cleaning tests.

Reproducibility is guaranteed via RANDOM_SEED (default: 42).
Raw datasets are generated cleanly and never modified in-place by cleaning jobs.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from config.settings import get_app_config, get_paths

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------------------
# Reference Master Data (Regions, Cities, Names, Product Catalog Blueprints)
# ------------------------------------------------------------------------------
GEOGRAPHY: list[tuple[str, str, str]] = [
    # (city, state, region)
    ("Delhi", "Delhi", "North"),
    ("Jaipur", "Rajasthan", "North"),
    ("Lucknow", "Uttar Pradesh", "North"),
    ("Chandigarh", "Chandigarh", "North"),
    ("Bengaluru", "Karnataka", "South"),
    ("Chennai", "Tamil Nadu", "South"),
    ("Hyderabad", "Telangana", "South"),
    ("Kochi", "Kerala", "South"),
    ("Kolkata", "West Bengal", "East"),
    ("Bhubaneswar", "Odisha", "East"),
    ("Patna", "Bihar", "East"),
    ("Guwahati", "Assam", "East"),
    ("Mumbai", "Maharashtra", "West"),
    ("Pune", "Maharashtra", "West"),
    ("Ahmedabad", "Gujarat", "West"),
    ("Surat", "Gujarat", "West"),
    ("Bhopal", "Madhya Pradesh", "Central"),
    ("Indore", "Madhya Pradesh", "Central"),
    ("Nagpur", "Maharashtra", "Central"),
    ("Raipur", "Chhattisgarh", "Central"),
]

REGION_WEIGHTS = {
    "West": 0.28,
    "South": 0.26,
    "North": 0.22,
    "East": 0.14,
    "Central": 0.10,
}

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Krishna",
    "Ishaan", "Rohan", "Ananya", "Diya", "Aadhya", "Saanvi", "Meera", "Kavya",
    "Priya", "Neha", "Riya", "Pooja", "Vikram", "Siddharth", "Karan", "Rahul",
    "Sneha", "Tanvi", "Nikhil", "Manish", "Shruti", "Divya", "Amit", "Suresh",
    "Deepak", "Nisha", "Varun", "Komal", "Gaurav", "Swati", "Harsh", "Simran",
]

LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Mehta",
    "Joshi", "Kulkarni", "Deshmukh", "Singh", "Kumar", "Rao", "Das", "Banerjee",
    "Chatterjee", "Kapoor", "Malhotra", "Agarwal", "Bhat", "Menon", "Pillai",
    "Chopra", "Khanna", "Sen", "Bose", "Ghosh", "Mishra", "Tiwari",
]

EMAIL_DOMAINS = ["gmail.com", "outlook.com", "yahoo.com", "proton.me", "company.in"]
GENDERS = ["Male", "Female", "Non-Binary", "Other"]
GENDER_WEIGHTS = [0.47, 0.47, 0.04, 0.02]

PAYMENT_METHODS = [
    "Credit Card",
    "Debit Card",
    "UPI",
    "Net Banking",
    "PayPal",
    "Cash on Delivery",
]
PAYMENT_METHOD_WEIGHTS = [0.28, 0.18, 0.30, 0.10, 0.06, 0.08]

# (category, sub_category, base_price_min, base_price_max, margin_min, margin_max, item_prefixes)
PRODUCT_BLUEPRINTS: list[tuple[str, str, float, float, float, float, list[str]]] = [
    ("Electronics", "Laptops", 480.0, 1850.0, 0.16, 0.28, ["ProBook", "AeroLap", "ZenStation", "UltraNote", "WorkMate", "NovaBook", "ByteCore"]),
    ("Electronics", "Smartphones", 220.0, 1150.0, 0.15, 0.26, ["ApexPhone", "PixelWave", "NovaX", "Pulse5G", "SmartEdge", "VibePro", "AuraPhone"]),
    ("Electronics", "Audio & Headphones", 35.0, 320.0, 0.30, 0.48, ["SoundMax", "BassPulse", "QuietBuds", "EchoStudio", "SonicAir", "WavePods"]),
    ("Electronics", "Wearables", 65.0, 410.0, 0.28, 0.44, ["FitBand", "ChronoWatch", "VitalPulse", "ActiveTrack", "SmartRing", "StrideWatch"]),
    ("Home & Kitchen", "Kitchen Appliances", 45.0, 380.0, 0.26, 0.42, ["ChefBlend", "BrewMaster", "AirCrisp", "SteamPro", "NutriMix", "ToastCraft", "RoastKing"]),
    ("Home & Kitchen", "Cookware", 28.0, 195.0, 0.32, 0.50, ["IronSkillet", "NonStick Set", "CopperPan", "ChefWok", "SteelPot", "BakeTray"]),
    ("Home & Kitchen", "Home Decor", 20.0, 160.0, 0.38, 0.58, ["NordicLamp", "LinenCurtain", "CeramicVase", "WallArt", "VelvetCushion", "AromaDiffuser"]),
    ("Fashion", "Men's Apparel", 22.0, 145.0, 0.36, 0.54, ["Classic Oxford", "SlimChino", "DenimJacket", "PoloTee", "LinenShirt", "TailoredBlazer", "TrackHoodie"]),
    ("Fashion", "Women's Apparel", 25.0, 165.0, 0.38, 0.56, ["SilkKurta", "WrapDress", "PleatedSkirt", "CottonTunic", "KnitCardigan", "FormalBlouse", "MaxiDress"]),
    ("Fashion", "Footwear", 35.0, 185.0, 0.34, 0.50, ["CloudRunner", "LeatherLoafer", "TrailBoot", "CanvasSneaker", "StrideSandal", "CourtTrainer"]),
    ("Office & Stationery", "Office Furniture", 95.0, 560.0, 0.28, 0.44, ["ErgoChair", "StandingDesk", "MonitorArm", "MeshTaskChair", "CompactDesk", "DrawerCabinet"]),
    ("Office & Stationery", "Printers & Scanners", 110.0, 440.0, 0.18, 0.30, ["LaserJet", "InkTank", "DocuScan", "PrintPro", "OfficeMFP", "QuickLabel"]),
    ("Office & Stationery", "Desk Accessories", 12.0, 85.0, 0.42, 0.62, ["DeskMat", "LaptopStand", "MechKey", "USBHub", "CableOrganizer", "NotebookSet"]),
    ("Sports & Fitness", "Fitness Equipment", 30.0, 390.0, 0.28, 0.46, ["HexDumbbell", "YogaMat", "Kettlebell", "ResistanceKit", "SpinBike", "PullUpBar"]),
    ("Sports & Fitness", "Outdoor Gear", 28.0, 260.0, 0.30, 0.48, ["TrailPack", "CampTent", "ThermoFlask", "TrekkingPole", "SolarLantern", "CycleHelmet"]),
    ("Sports & Fitness", "Activewear", 20.0, 110.0, 0.40, 0.58, ["DryFitTee", "CompressTight", "RunShorts", "TrainingJacket", "SportsBra", "GymHoodie"]),
    ("Beauty & Personal Care", "Skincare", 15.0, 95.0, 0.45, 0.65, ["HydraSerum", "GlowCream", "SunShield", "ClayCleanser", "VitaminC Mist", "NightRepair"]),
    ("Beauty & Personal Care", "Grooming", 18.0, 140.0, 0.38, 0.55, ["PrecisionTrimmer", "IonicDryer", "BeardKit", "ElectricBrush", "TravelGroomer", "StyleStraight"]),
]


def _generate_customers(rng: np.random.Generator, n_customers: int = 1200) -> pd.DataFrame:
    """Generate realistic customer records across 5 regions."""
    city_weights = np.array([REGION_WEIGHTS[r] for _, _, r in GEOGRAPHY], dtype=float)
    city_weights /= city_weights.sum()

    geo_indices = rng.choice(len(GEOGRAPHY), size=n_customers, p=city_weights)
    genders = rng.choice(GENDERS, size=n_customers, p=GENDER_WEIGHTS)

    reg_start = date(2022, 6, 1)
    reg_end = date(2026, 10, 31)
    reg_span = (reg_end - reg_start).days

    # Bias some registrations earlier so multi-year repeat cohorts exist
    reg_offsets = (rng.beta(1.4, 2.0, size=n_customers) * reg_span).astype(int)

    rows: list[dict[str, Any]] = []
    for cid in range(1, n_customers + 1):
        fname = FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]
        lname = LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]
        full_name = f"{fname} {lname}"
        domain = EMAIL_DOMAINS[int(rng.integers(0, len(EMAIL_DOMAINS)))]
        email = f"{fname.lower()}.{lname.lower()}.{cid}@{domain}"
        phone = f"+91-{int(rng.integers(70000, 99999))}{int(rng.integers(10000, 99999))}"
        city, state, region = GEOGRAPHY[int(geo_indices[cid - 1])]
        reg_date = reg_start + timedelta(days=int(reg_offsets[cid - 1]))
        rows.append(
            {
                "customer_id": cid,
                "customer_name": full_name,
                "email": email,
                "phone": phone,
                "gender": str(genders[cid - 1]),
                "city": city,
                "state": state,
                "region": region,
                "registration_date": reg_date.isoformat(),
            }
        )
    return pd.DataFrame(rows)


def _generate_products(rng: np.random.Generator, n_products: int = 120) -> pd.DataFrame:
    """Generate a realistic product catalog with varied margins and lifecycle profiles."""
    rows: list[dict[str, Any]] = []
    editions = ["Standard", "Plus", "Pro", "Lite", "2024 Edition", "Studio", "Essential"]
    pid = 1
    while pid <= n_products:
        bp = PRODUCT_BLUEPRINTS[(pid - 1) % len(PRODUCT_BLUEPRINTS)]
        category, sub_category, p_min, p_max, m_min, m_max, prefixes = bp
        prefix = prefixes[(pid // len(PRODUCT_BLUEPRINTS)) % len(prefixes)]
        edition = editions[int(rng.integers(0, len(editions)))]
        product_name = f"{prefix} {edition} #{pid:03d}"

        unit_price = round(float(rng.uniform(p_min, p_max)), 2)
        margin = float(rng.uniform(m_min, m_max))
        cost_price = round(unit_price * (1.0 - margin), 2)
        stock_qty = int(rng.integers(15, 450))
        created_offset = int(rng.integers(0, 365))
        created_at = datetime(2022, 1, 1, 9, 0, 0) + timedelta(
            days=created_offset, seconds=int(rng.integers(0, 36000))
        )

        rows.append(
            {
                "product_id": pid,
                "product_name": product_name,
                "category": category,
                "sub_category": sub_category,
                "unit_price": unit_price,
                "cost_price": cost_price,
                "stock_quantity": stock_qty,
                "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        pid += 1
    return pd.DataFrame(rows)


def _build_date_probabilities(start_date: date, end_date: date) -> tuple[list[date], np.ndarray]:
    """Build daily order probabilities with realistic Q4 seasonality & YoY growth."""
    all_days: list[date] = []
    weights: list[float] = []
    month_seasonality = {
        1: 0.78, 2: 0.82, 3: 0.92, 4: 0.94, 5: 0.98, 6: 1.04,
        7: 1.06, 8: 0.98, 9: 1.05, 10: 1.24, 11: 1.42, 12: 1.38,
    }
    year_growth = {2023: 0.85, 2024: 1.00, 2025: 1.18, 2026: 1.32}

    curr = start_date
    while curr <= end_date:
        w = month_seasonality[curr.month] * year_growth.get(curr.year, 1.0)
        if curr.weekday() >= 4:  # Fri-Sun slight retail bump
            w *= 1.12
        all_days.append(curr)
        weights.append(w)
        curr += timedelta(days=1)

    probs = np.array(weights, dtype=float)
    probs /= probs.sum()
    return all_days, probs


def _generate_orders(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    n_orders: int = 10500,
) -> pd.DataFrame:
    """Generate multi-year orders respecting customer registration dates and seasonality."""
    start_date = date(2023, 1, 1)
    end_date = date(2026, 11, 30)
    all_days, day_probs = _build_date_probabilities(start_date, end_date)
    day_index_by_date = {d: i for i, d in enumerate(all_days)}

    n_cust = len(customers_df)
    # Pareto-like customer activity distribution so Champions, Loyal, and At Risk cohorts form naturally
    cust_raw_weights = rng.pareto(1.6, size=n_cust) + 0.25
    # Make ~12% of customers strictly single-order or infrequent
    one_off_mask = rng.random(n_cust) < 0.15
    cust_raw_weights[one_off_mask] *= 0.15
    cust_probs = cust_raw_weights / cust_raw_weights.sum()

    cust_ids = customers_df["customer_id"].to_numpy()
    cust_reg_dates = pd.to_datetime(customers_df["registration_date"]).dt.date.to_numpy()
    cust_cities = customers_df["city"].to_numpy()
    cust_regions = customers_df["region"].to_numpy()

    statuses = ["Completed", "Pending", "Processing", "Cancelled"]
    status_weights = [0.78, 0.08, 0.06, 0.08]

    chosen_cust_idx = rng.choice(n_cust, size=n_orders, p=cust_probs)
    chosen_statuses = rng.choice(statuses, size=n_orders, p=status_weights)

    rows: list[dict[str, Any]] = []
    for oid in range(1, n_orders + 1):
        cidx = int(chosen_cust_idx[oid - 1])
        cid = int(cust_ids[cidx])
        reg_d = cust_reg_dates[cidx]
        min_order_d = max(start_date, reg_d)
        if min_order_d >= end_date:
            order_d = end_date
        else:
            min_idx = day_index_by_date[min_order_d]
            sub_probs = day_probs[min_idx:]
            sub_probs = sub_probs / sub_probs.sum()
            order_d = all_days[int(rng.choice(np.arange(min_idx, len(all_days)), p=sub_probs))]

        # ~12% orders ship to a different city/region than home address
        if rng.random() < 0.88:
            ship_city = str(cust_cities[cidx])
            ship_region = str(cust_regions[cidx])
        else:
            alt_city, _, alt_region = GEOGRAPHY[int(rng.integers(0, len(GEOGRAPHY)))]
            ship_city, ship_region = alt_city, alt_region

        status = str(chosen_statuses[oid - 1])
        # Recent orders (last 21 days) have higher likelihood of Pending/Processing
        if (end_date - order_d).days <= 21 and status == "Completed" and rng.random() < 0.30:
            status = "Processing" if rng.random() < 0.5 else "Pending"

        rows.append(
            {
                "order_id": oid,
                "customer_id": cid,
                "order_date": order_d.isoformat(),
                "order_status": status,
                "shipping_city": ship_city,
                "shipping_region": ship_region,
            }
        )

    orders_df = pd.DataFrame(rows).sort_values(["order_date", "order_id"]).reset_index(drop=True)
    orders_df["order_id"] = np.arange(1, len(orders_df) + 1)
    return orders_df


def _generate_order_details(
    rng: np.random.Generator,
    orders_df: pd.DataFrame,
    products_df: pd.DataFrame,
) -> pd.DataFrame:
    """Generate >= 10,000 order detail lines with product demand & declining product trends."""
    n_prod = len(products_df)
    prod_ids = products_df["product_id"].to_numpy()
    prod_prices = products_df["unit_price"].to_numpy()

    # Base product popularity weights
    base_prod_weights = rng.pareto(2.0, size=n_prod) + 0.5
    # Designate first 8 products as high-volume flagships and last 10 as declining legacy products
    flagship_mask = np.zeros(n_prod, dtype=bool)
    flagship_mask[:8] = True
    declining_mask = np.zeros(n_prod, dtype=bool)
    declining_mask[-10:] = True

    base_prod_weights[flagship_mask] *= 2.8

    basket_sizes = np.array([1, 2, 3, 4, 5])
    basket_probs = np.array([0.22, 0.30, 0.26, 0.14, 0.08])  # Avg = 2.56 -> ~14,080 details

    discount_levels = np.array([0.00, 0.05, 0.10, 0.15, 0.20, 0.25])
    normal_disc_probs = np.array([0.52, 0.18, 0.15, 0.08, 0.05, 0.02])
    promo_disc_probs = np.array([0.25, 0.20, 0.24, 0.16, 0.10, 0.05])

    qty_choices = np.array([1, 2, 3, 4, 5, 6])
    qty_probs = np.array([0.52, 0.24, 0.12, 0.06, 0.04, 0.02])

    order_dates = pd.to_datetime(orders_df["order_date"])
    order_years = order_dates.dt.year.to_numpy()
    order_months = order_dates.dt.month.to_numpy()
    order_ids = orders_df["order_id"].to_numpy()

    rows: list[dict[str, Any]] = []
    detail_id = 1
    for i, oid in enumerate(order_ids):
        yr = int(order_years[i])
        mo = int(order_months[i])

        # Adjust declining product weights downward in 2025-2026 for realistic trend detection
        w = base_prod_weights.copy()
        if yr == 2023:
            w[declining_mask] *= 2.4
        elif yr == 2024:
            w[declining_mask] *= 1.4
        elif yr == 2025:
            w[declining_mask] *= 0.45
        else:
            w[declining_mask] *= 0.15
        w /= w.sum()

        k_items = int(rng.choice(basket_sizes, p=basket_probs))
        chosen_p_idx = rng.choice(n_prod, size=k_items, replace=False, p=w)
        disc_p = promo_disc_probs if mo in (10, 11, 12, 7) else normal_disc_probs

        for pidx in chosen_p_idx:
            qty = int(rng.choice(qty_choices, p=qty_probs))
            disc = float(rng.choice(discount_levels, p=disc_p))
            price = float(prod_prices[pidx])
            rows.append(
                {
                    "order_detail_id": detail_id,
                    "order_id": int(oid),
                    "product_id": int(prod_ids[pidx]),
                    "quantity": qty,
                    "unit_price": round(price, 2),
                    "discount": round(disc, 4),
                }
            )
            detail_id += 1

    return pd.DataFrame(rows)


def _generate_payments(
    rng: np.random.Generator,
    orders_df: pd.DataFrame,
    order_details_df: pd.DataFrame,
) -> pd.DataFrame:
    """Generate realistic payment records aligned with order totals, including retries & refunds."""
    od = order_details_df.copy()
    od["line_net"] = od["quantity"] * od["unit_price"] * (1.0 - od["discount"])
    order_totals = od.groupby("order_id")["line_net"].sum().round(2).to_dict()

    max_allowed_date = date(2030, 12, 31)
    chosen_methods = rng.choice(PAYMENT_METHODS, size=len(orders_df), p=PAYMENT_METHOD_WEIGHTS)

    rows: list[dict[str, Any]] = []
    pay_id = 1
    for i, order_row in orders_df.iterrows():
        oid = int(order_row["order_id"])
        status = str(order_row["order_status"])
        o_date = date.fromisoformat(str(order_row["order_date"]))
        amount = round(float(order_totals.get(oid, 0.0)), 2)
        method = str(chosen_methods[i])

        if status == "Completed":
            # ~6% of completed orders experience an initial Failed attempt before Completed
            if rng.random() < 0.06:
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": o_date.isoformat(),
                        "payment_method": method,
                        "payment_status": "Failed",
                        "amount": amount,
                    }
                )
                pay_id += 1
                retry_method = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_METHOD_WEIGHTS))
                pay_d = min(max_allowed_date, o_date + timedelta(days=int(rng.integers(0, 2))))
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": pay_d.isoformat(),
                        "payment_method": retry_method,
                        "payment_status": "Completed",
                        "amount": amount,
                    }
                )
                pay_id += 1
            else:
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": o_date.isoformat(),
                        "payment_method": method,
                        "payment_status": "Completed",
                        "amount": amount,
                    }
                )
                pay_id += 1
        elif status in ("Pending", "Processing"):
            rows.append(
                {
                    "payment_id": pay_id,
                    "order_id": oid,
                    "payment_date": o_date.isoformat(),
                    "payment_method": method,
                    "payment_status": "Pending",
                    "amount": amount,
                }
            )
            pay_id += 1
        else:  # Cancelled
            roll = rng.random()
            if roll < 0.55:
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": o_date.isoformat(),
                        "payment_method": method,
                        "payment_status": "Failed",
                        "amount": amount,
                    }
                )
                pay_id += 1
            elif roll < 0.85:
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": min(max_allowed_date, o_date + timedelta(days=2)).isoformat(),
                        "payment_method": method,
                        "payment_status": "Refunded",
                        "amount": amount,
                    }
                )
                pay_id += 1
            else:
                # Paid initially then refunded after cancellation
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": o_date.isoformat(),
                        "payment_method": method,
                        "payment_status": "Completed",
                        "amount": amount,
                    }
                )
                pay_id += 1
                rows.append(
                    {
                        "payment_id": pay_id,
                        "order_id": oid,
                        "payment_date": min(max_allowed_date, o_date + timedelta(days=3)).isoformat(),
                        "payment_method": method,
                        "payment_status": "Refunded",
                        "amount": amount,
                    }
                )
                pay_id += 1

    return pd.DataFrame(rows)


def _generate_dirty_datasets(
    rng: np.random.Generator,
    customers: pd.DataFrame,
    products: pd.DataFrame,
    orders: pd.DataFrame,
    order_details: pd.DataFrame,
    payments: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Create controlled dirty copies with realistic quality defects for cleaning tests."""
    d_cust = customers.sample(n=150, random_state=42).copy().reset_index(drop=True)
    d_prod = products.sample(n=45, random_state=42).copy().reset_index(drop=True)

    valid_cids = set(d_cust["customer_id"])
    valid_pids = set(d_prod["product_id"])

    d_ord_pool = orders[orders["customer_id"].isin(valid_cids)]
    d_ord = d_ord_pool.sample(n=min(200, len(d_ord_pool)), random_state=42).copy().reset_index(drop=True)
    valid_oids = set(d_ord["order_id"])

    d_od_pool = order_details[
        order_details["order_id"].isin(valid_oids) & order_details["product_id"].isin(valid_pids)
    ]
    d_od = d_od_pool.sample(n=min(220, len(d_od_pool)), random_state=42).copy().reset_index(drop=True)

    d_pay_pool = payments[payments["order_id"].isin(valid_oids)]
    d_pay = d_pay_pool.sample(n=min(200, len(d_pay_pool)), random_state=42).copy().reset_index(drop=True)

    # Inject controlled defects into customers
    d_cust.loc[[2, 15, 44], "email"] = None
    d_cust.loc[[5, 22, 61], "city"] = np.nan
    d_cust.loc[[8, 33], "phone"] = ""
    d_cust.loc[[1, 10, 20], "region"] = ["  north ", "SOUTH", "west  "]
    d_cust.loc[[3, 12], "gender"] = ["female", "MALE "]
    d_cust.loc[[4, 18], "customer_name"] = ["  aarav  sharma ", "PRIYA PATEL"]
    d_cust.loc[7, "email"] = "invalid-email-without-at"
    d_cust.loc[9, "registration_date"] = "2025-02-30"
    d_cust.loc[11, "registration_date"] = "15/08/2024"
    d_cust = pd.concat([d_cust, d_cust.iloc[[0, 14, 25]]], ignore_index=True)

    # Inject controlled defects into products
    d_prod.loc[[1, 9], "unit_price"] = [-49.99, 0.0]
    d_prod.loc[[3, 14], "cost_price"] = [-12.50, np.nan]
    d_prod.loc[5, "stock_quantity"] = -15
    d_prod.loc[[6, 17], "category"] = [" electronics ", "HOME & KITCHEN"]
    d_prod.loc[8, "product_name"] = "   "
    d_prod = pd.concat([d_prod, d_prod.iloc[[0, 2]]], ignore_index=True)

    # Inject controlled defects into orders
    d_ord.loc[[2, 18], "customer_id"] = [999999, -5]  # Orphaned FK
    d_ord.loc[[4, 24, 37], "order_status"] = ["completed", "CANCELLED ", "UnknownStatus"]
    d_ord.loc[[6, 31], "order_date"] = ["2099-05-01", "not-a-date"]
    d_ord.loc[8, "shipping_region"] = "  central"
    d_ord = pd.concat([d_ord, d_ord.iloc[[0, 10]]], ignore_index=True)

    # Inject controlled defects into order_details
    d_od.loc[[1, 15], "quantity"] = [0, -3]
    d_od.loc[[4, 28], "unit_price"] = [-100.0, np.nan]
    d_od.loc[[7, 42], "discount"] = [1.25, -0.10]
    d_od.loc[[9, 55], "order_id"] = [888888, 999999]  # Orphaned order FK
    d_od.loc[11, "product_id"] = 777777  # Orphaned product FK
    d_od = pd.concat([d_od, d_od.iloc[[0, 3, 5]]], ignore_index=True)

    # Inject controlled defects into payments
    d_pay.loc[[2, 19], "amount"] = [-250.0, np.nan]
    d_pay.loc[[5, 29], "payment_method"] = ["upi", "CREDIT CARD "]
    d_pay.loc[[8, 41], "payment_status"] = ["completed", None]
    d_pay.loc[12, "order_id"] = 999999  # Orphaned order FK
    d_pay.loc[16, "payment_date"] = "2025-13-45"
    d_pay = pd.concat([d_pay, d_pay.iloc[[0, 7]]], ignore_index=True)

    return {
        "dirty_customers.csv": d_cust,
        "dirty_products.csv": d_prod,
        "dirty_orders.csv": d_ord,
        "dirty_order_details.csv": d_od,
        "dirty_payments.csv": d_pay,
    }


def generate_all_datasets(seed: int | None = None) -> dict[str, Path]:
    """Generate clean raw datasets and dirty testing datasets inside `data/raw/`."""
    paths = get_paths()
    active_seed = seed if seed is not None else get_app_config().random_seed
    rng = np.random.default_rng(active_seed)

    paths.raw_data_dir.mkdir(parents=True, exist_ok=True)
    paths.dirty_data_dir.mkdir(parents=True, exist_ok=True)

    customers_df = _generate_customers(rng, n_customers=1200)
    products_df = _generate_products(rng, n_products=120)
    orders_df = _generate_orders(rng, customers_df, n_orders=10500)
    order_details_df = _generate_order_details(rng, orders_df, products_df)
    payments_df = _generate_payments(rng, orders_df, order_details_df)

    clean_files = {
        "customers.csv": customers_df,
        "products.csv": products_df,
        "orders.csv": orders_df,
        "order_details.csv": order_details_df,
        "payments.csv": payments_df,
    }

    written: dict[str, Path] = {}
    for filename, df in clean_files.items():
        target = paths.raw_data_dir / filename
        df.to_csv(target, index=False)
        written[filename] = target

    dirty_files = _generate_dirty_datasets(
        rng, customers_df, products_df, orders_df, order_details_df, payments_df
    )
    for filename, df in dirty_files.items():
        target = paths.dirty_data_dir / filename
        df.to_csv(target, index=False)
        written[f"dirty_sales_data/{filename}"] = target

    return written


if __name__ == "__main__":
    import json

    outputs = generate_all_datasets()
    summary = {}
    for name, path in outputs.items():
        row_count = len(pd.read_csv(path))
        summary[name] = {"rows": row_count, "path": str(path)}
    print(json.dumps(summary, indent=2))
