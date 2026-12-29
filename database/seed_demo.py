"""Optional Local Development Demo Data Seeder for KrishiMitra AI.

Creates realistic Indian agriculture demonstration accounts and records so you
can immediately inspect populated dashboards, Chart.js graphs, calendars,
notifications, and the Administrator Console.

NEVER run this script in production.
Safe to re-run (idempotent checks skip duplicate accounts/records).

Usage:
    python database/seed_demo.py
    # or:
    flask seed-demo
"""
from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models import (
    AuditLog,
    CalendarEvent,
    ContactMessage,
    Crop,
    CropRecommendation,
    Expense,
    Farm,
    Harvest,
    IrrigationLog,
    MarketPrice,
    Notification,
    Resource,
    Role,
    SystemSetting,
    Task,
    User,
)

# Local development demo credentials (override via environment variables if desired)
DEMO_FARMER_EMAIL = "farmer.demo@krishimitra.local"
DEMO_FARMER_PASS = os.getenv("DEMO_FARMER_PASSWORD", "Farmer@2026")
DEMO_FARMER2_EMAIL = "suresh.patel@krishimitra.local"
DEMO_FARMER2_PASS = os.getenv("DEMO_FARMER2_PASSWORD", "Farmer@2026")
DEMO_ADMIN_EMAIL = "admin.demo@krishimitra.local"
DEMO_ADMIN_PASS = os.getenv("DEMO_ADMIN_PASSWORD", "Admin@2026")


def _get_or_create_role(name: str, description: str) -> Role:
    role = Role.query.filter_by(name=name).first()
    if not role:
        role = Role(name=name, description=description)
        db.session.add(role)
        db.session.flush()
    return role


def _get_or_create_user(role: Role, email: str, password: str, **kwargs) -> tuple[User, bool]:
    user = User.query.filter(db.func.lower(User.email) == email.lower()).first()
    if user:
        return user, False
    user = User(role_id=role.id, email=email.lower(), is_active=True, is_verified=True, **kwargs)
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    return user, True


def seed_all() -> dict:
    db.create_all()
    today = date.today()
    summary = {"users_created": 0, "farms": 0, "crops": 0, "expenses": 0, "harvests": 0, "resources": 0, "market_rows": 0}

    farmer_role = _get_or_create_role("farmer", "Standard farmer account with private workspace")
    admin_role = _get_or_create_role("admin", "Platform administrator with oversight access")

    # Default settings safety
    for k, v, g, d in (
        ("site_name", "KrishiMitra", "general", "Public brand title"),
        ("support_email", "support@krishimitra.local", "general", "Public contact email"),
        ("default_language", "en", "localization", "Default UI language"),
        ("default_weather_city", "Kolkata, IN", "integrations", "Default weather location"),
        ("allow_registration", "1", "security", "Allow farmer self-registration"),
        ("maintenance_note", "", "general", "Optional logged-in banner message"),
    ):
        if not SystemSetting.query.filter_by(setting_key=k).first():
            db.session.add(SystemSetting(setting_key=k, setting_value=v, setting_group=g, description=d, is_secret=False))

    # 1. Demo Users
    rajesh, r_new = _get_or_create_user(
        farmer_role,
        DEMO_FARMER_EMAIL,
        DEMO_FARMER_PASS,
        full_name="Rajesh Mondal",
        mobile="9830011223",
        state="West Bengal",
        district="Hooghly",
        village="Tarakeswar",
        preferred_language="en",
    )
    if r_new:
        summary["users_created"] += 1

    suresh, s_new = _get_or_create_user(
        farmer_role,
        DEMO_FARMER2_EMAIL,
        DEMO_FARMER2_PASS,
        full_name="Suresh Patel",
        mobile="9825044556",
        state="Maharashtra",
        district="Nashik",
        village="Pimpalgaon",
        preferred_language="hi",
    )
    if s_new:
        summary["users_created"] += 1

    admin, a_new = _get_or_create_user(
        admin_role,
        DEMO_ADMIN_EMAIL,
        DEMO_ADMIN_PASS,
        full_name="Ananya Sen",
        mobile="9830000001",
        state="West Bengal",
        district="Kolkata",
        village="Salt Lake",
        preferred_language="en",
    )
    if a_new:
        summary["users_created"] += 1

    # 2. Populate Rajesh's realistic farm workspace (only if he has no farms yet)
    if rajesh.farms.count() == 0:
        f1 = Farm(
            user_id=rajesh.id,
            name="North Paddy Block",
            location="Near Damodar Canal Gate 3",
            state="West Bengal",
            district="Hooghly",
            area_acres=3.50,
            soil_type="Alluvial",
            irrigation_type="Canal / Furrow",
            water_source="Damodar Canal",
            soil_ph=6.40,
            nitrogen=88,
            phosphorus=44,
            potassium=42,
            notes="Double-cropped paddy and mustard rotation with strong alluvial fertility.",
        )
        f2 = Farm(
            user_id=rajesh.id,
            name="Canal-Side Potato Plot",
            location="Tarakeswar East Bund",
            state="West Bengal",
            district="Hooghly",
            area_acres=2.25,
            soil_type="Sandy Loam",
            irrigation_type="Drip",
            water_source="Submersible Borewell",
            soil_ph=6.10,
            nitrogen=96,
            phosphorus=52,
            potassium=64,
            notes="High-value Jyoti potato plot fitted with inline 16mm drip laterals.",
        )
        f3 = Farm(
            user_id=rajesh.id,
            name="West Mustard & Pulses Field",
            location="Behind Panchayat Road",
            state="West Bengal",
            district="Hooghly",
            area_acres=1.75,
            soil_type="Loamy",
            irrigation_type="Sprinkler",
            water_source="Tubewell / Borewell",
            soil_ph=6.75,
            nitrogen=62,
            phosphorus=36,
            potassium=38,
            notes="Low-water winter rotation for yellow mustard and lentil intercropping.",
        )
        db.session.add_all([f1, f2, f3])
        db.session.flush()
        summary["farms"] += 3

        crops = [
            Crop(user_id=rajesh.id, farm_id=f1.id, crop_name="Paddy (Swarna)", variety="MTU-7029", season="Kharif", area_acres=3.50, sowing_date=today - timedelta(days=112), expected_harvest_date=today + timedelta(days=18), growth_stage="Fruiting / Grain Fill", status="growing", expected_yield_kg=6400),
            Crop(user_id=rajesh.id, farm_id=f2.id, crop_name="Potato", variety="Jyoti", season="Rabi", area_acres=1.75, sowing_date=today - timedelta(days=52), expected_harvest_date=today + timedelta(days=42), growth_stage="Vegetative", status="growing", expected_yield_kg=14500),
            Crop(user_id=rajesh.id, farm_id=f2.id, crop_name="Tomato", variety="Hybrid Abhilash", season="Rabi", area_acres=0.50, sowing_date=today - timedelta(days=68), expected_harvest_date=today + timedelta(days=25), growth_stage="Flowering", status="growing", expected_yield_kg=4200),
            Crop(user_id=rajesh.id, farm_id=f3.id, crop_name="Yellow Mustard", variety="B-9 (Benoy)", season="Rabi", area_acres=1.75, sowing_date=today - timedelta(days=40), expected_harvest_date=today + timedelta(days=55), growth_stage="Flowering", status="growing", expected_yield_kg=1180),
            Crop(user_id=rajesh.id, farm_id=f1.id, crop_name="Sesame (Til)", variety="Rama", season="Zaid", area_acres=2.00, sowing_date=today - timedelta(days=210), expected_harvest_date=today - timedelta(days=125), growth_stage="Harvested", status="harvested", expected_yield_kg=780),
        ]
        db.session.add_all(crops)
        db.session.flush()
        summary["crops"] += len(crops)

        tasks = [
            Task(user_id=rajesh.id, farm_id=f2.id, crop_id=crops[1].id, title="Flush inline drip mainline & check emitter pressure", category="irrigation", priority="high", due_date=today + timedelta(days=1), status="pending", description="Inspect tail-end emitters along rows 8–14 before morning irrigation."),
            Task(user_id=rajesh.id, farm_id=f1.id, crop_id=crops[0].id, title="Scout lower paddy canopy for sheath blight spots", category="pest_control", priority="high", due_date=today + timedelta(days=2), status="pending", description="Walk diagonal transect; photograph any lesions in morning diffuse light."),
            Task(user_id=rajesh.id, farm_id=f3.id, crop_id=crops[3].id, title="Apply light irrigation at flowering stage", category="irrigation", priority="medium", due_date=today + timedelta(days=4), status="pending", description="Hold cycle if rainfall exceeds 10 mm in forecast."),
            Task(user_id=rajesh.id, farm_id=f2.id, crop_id=crops[2].id, title="Stake tomato rows & prune suckers", category="maintenance", priority="medium", due_date=today + timedelta(days=5), status="in_progress"),
            Task(user_id=rajesh.id, farm_id=f1.id, title="Book combine/labour crew for paddy harvest", category="harvest", priority="low", due_date=today + timedelta(days=14), status="pending"),
            Task(user_id=rajesh.id, farm_id=f2.id, crop_id=crops[1].id, title="Earthing up ridge soil around potato tubers", category="general", priority="medium", due_date=today - timedelta(days=6), status="completed"),
        ]
        db.session.add_all(tasks)

        events = [
            CalendarEvent(user_id=rajesh.id, farm_id=f2.id, title="Morning Drip Cycle — Potato Block", event_type="irrigation", start_date=today + timedelta(days=1), notes="45 min cycle, check moisture at 15 cm."),
            CalendarEvent(user_id=rajesh.id, farm_id=f1.id, title="Kharif Paddy Disease Scouting", event_type="scouting", start_date=today + timedelta(days=2), notes="Focus on damp canal-side border."),
            CalendarEvent(user_id=rajesh.id, farm_id=f3.id, title="Mustard Pod Monitoring", event_type="field_work", start_date=today + timedelta(days=8)),
            CalendarEvent(user_id=rajesh.id, farm_id=f1.id, title="Paddy Harvest Window Opens", event_type="harvest", start_date=today + timedelta(days=18), end_date=today + timedelta(days=24)),
            CalendarEvent(user_id=rajesh.id, farm_id=f1.id, title="Tarakeswar Mandi Grade-A Auction", event_type="market", start_date=today + timedelta(days=27)),
        ]
        db.session.add_all(events)

        # 6 months of expenses so Chart.js cash flow & category mix look rich and realistic
        exp_data = [
            (150, f1.id, "seeds", "Swarna Paddy Certified Seed (105 kg)", 4850, "Bank Transfer", "WB State Seed Corp"),
            (132, f1.id, "labour", "Transplanting Labour Crew (6 days)", 14400, "Cash", "Local Village Team"),
            (118, f1.id, "fertilizer", "Urea & DAP Basal Application", 7200, "UPI", "Hooghly Agro Kendra"),
            (94, f1.id, "pesticide", "Neem Oil & Trichoderma Bio-fungicide", 2950, "UPI", "Kisan Seva Depot"),
            (72, f2.id, "seeds", "Jyoti Potato Seed Tubers (28 bags)", 18600, "Bank Transfer", "Tarakeswar Cold Store"),
            (61, f2.id, "fertilizer", "MOP Potash & Vermicompost (2 ton)", 9800, "UPI", "GreenEarth Organics"),
            (46, f2.id, "irrigation", "Submersible Pump Electricity Bill", 3400, "UPI", "WBSEDCL"),
            (38, f3.id, "seeds", "Yellow Mustard B-9 Seed Pack", 2150, "Cash", "Block Agri Store"),
            (24, f2.id, "fuel", "Power Tiller Diesel & Servicing", 4600, "Cash", "Burdwan Service Point"),
            (11, f2.id, "transport", "Crate Transport to Tarakeswar Mandi", 3200, "UPI", "Maa Durga Freight"),
            (4, f1.id, "labour", "Weeding & Bund Maintenance", 5400, "Cash", "Local Village Team"),
        ]
        for days_ago, fid, cat, title, amt, method, vendor in exp_data:
            db.session.add(
                Expense(
                    user_id=rajesh.id,
                    farm_id=fid,
                    category=cat,
                    title=title,
                    amount=amt,
                    expense_date=today - timedelta(days=days_ago),
                    payment_method=method,
                    vendor=vendor,
                )
            )
        summary["expenses"] += len(exp_data)

        harvests = [
            Harvest(user_id=rajesh.id, farm_id=f1.id, crop_name="Sesame (Til)", harvest_date=today - timedelta(days=125), quantity_kg=740, quality_grade="Grade A", market_price_per_kg=112.00, total_revenue=82880, buyer_name="Memari Oil Mill", storage_location="Dry Shed B"),
            Harvest(user_id=rajesh.id, farm_id=f2.id, crop_name="Summer Bhindi (Okra)", harvest_date=today - timedelta(days=92), quantity_kg=1180, quality_grade="Grade A", market_price_per_kg=28.50, total_revenue=33630, buyer_name="Tarakeswar Wholesale", storage_location="Direct Sale"),
            Harvest(user_id=rajesh.id, farm_id=f3.id, crop_name="Green Moong Pulse", harvest_date=today - timedelta(days=58), quantity_kg=520, quality_grade="Grade B", market_price_per_kg=74.00, total_revenue=38480, buyer_name="Krishak Mandi Buyer", storage_location="Jute Bags Room 1"),
            Harvest(user_id=rajesh.id, farm_id=f2.id, crop_name="Early Tomato Pick", harvest_date=today - timedelta(days=14), quantity_kg=640, quality_grade="Grade A", market_price_per_kg=21.00, total_revenue=13440, buyer_name="Sheoraphuli Market", storage_location="Crates / Shade"),
        ]
        db.session.add_all(harvests)
        summary["harvests"] += len(harvests)

        for d_ago, fid, dur, vol, method, moist, status in (
            (18, f2.id, 45, 2200, "Drip", 54.0, "Normal Schedule"),
            (13, f1.id, 90, 6800, "Canal / Furrow", 71.0, "Normal Schedule"),
            (9, f2.id, 40, 1950, "Drip", 58.5, "Irrigate Early"),
            (5, f3.id, 35, 1600, "Sprinkler", 49.0, "Normal Schedule"),
            (2, f2.id, 50, 2400, "Drip", 62.0, "Normal Schedule"),
        ):
            db.session.add(
                IrrigationLog(
                    user_id=rajesh.id,
                    farm_id=fid,
                    irrigation_date=today - timedelta(days=d_ago),
                    duration_minutes=dur,
                    water_volume_liters=vol,
                    method=method,
                    soil_moisture_pct=moist,
                    advisory_status=status,
                    weather_note="Demo historical field log entry.",
                )
            )

        db.session.add_all([
            Notification(user_id=rajesh.id, title="Drip Line Check Due Tomorrow", message="Inspect tail-end emitters along rows 8–14 in Canal-Side Potato Plot.", level="warning", category="task", link_url="/tasks"),
            Notification(user_id=rajesh.id, title="Welcome to Your Demo Workspace", message="Explore sample farms, crops, 6-month expense charts, harvests, and PDF/CSV exports.", level="info", category="welcome", link_url="/reports"),
            Notification(user_id=rajesh.id, title="Harvest Window Approaching", message="Paddy (Swarna) in North Paddy Block reaches maturity in ~18 days.", level="success", category="crop", link_url="/crops"),
        ])

        db.session.add(
            CropRecommendation(
                user_id=rajesh.id,
                farm_id=f1.id,
                nitrogen=88,
                phosphorus=44,
                potassium=42,
                temperature=26.5,
                humidity=79,
                ph=6.4,
                rainfall=210,
                season="Kharif",
                status="model_unavailable",
                recommended_crop=None,
                confidence=None,
                model_name=None,
            )
        )

    # 3. Second demo farmer (Suresh in Maharashtra) for realistic admin views
    if suresh.farms.count() == 0:
        sf = Farm(
            user_id=suresh.id,
            name="Pimpalgaon Onion & Grape Estate",
            location="Agra Road Mile 4",
            state="Maharashtra",
            district="Nashik",
            area_acres=5.00,
            soil_type="Black (Regur)",
            irrigation_type="Drip",
            water_source="Farm Pond & Borewell",
            soil_ph=7.10,
            nitrogen=74,
            phosphorus=48,
            potassium=82,
        )
        db.session.add(sf)
        db.session.flush()
        summary["farms"] += 1
        db.session.add_all([
            Crop(user_id=suresh.id, farm_id=sf.id, crop_name="Red Onion", variety="N-53", season="Kharif", area_acres=2.50, growth_stage="Fruiting / Grain Fill", status="growing", expected_yield_kg=22000),
            Crop(user_id=suresh.id, farm_id=sf.id, crop_name="Table Grapes", variety="Thompson Seedless", season="Perennial", area_acres=2.50, growth_stage="Flowering", status="growing", expected_yield_kg=16000),
        ])
        summary["crops"] += 2
        db.session.add(
            Harvest(user_id=suresh.id, farm_id=sf.id, crop_name="Red Onion", harvest_date=today - timedelta(days=45), quantity_kg=9500, quality_grade="Grade A", market_price_per_kg=20.50, total_revenue=194750, buyer_name="Lasalgaon APMC", storage_location="Kanda Chawl")
        )
        summary["harvests"] += 1

    # 4. Additional rich resources (EN, BN, HI)
    extra_resources = [
        (
            "Rainwater Harvesting and Farm Pond Sizing for Dryland Plots",
            "rainwater-harvesting-farm-pond-sizing-dryland",
            "Irrigation",
            "en",
            "How smallholders capture peak monsoon runoff into lined farm ponds to secure critical life-saving irrigation during dry spells.",
            "Even a 1-acre dryland plot in a 750 mm rainfall zone receives over 3 million litres of rainwater annually. Directing field bund runoff through a silt trap into a 15 m × 15 m × 3 m pond provides crucial supplemental irrigation at flowering and grain fill.\n\nKeep pond embankments grassed with vetiver or local fodder grasses to arrest erosion, and cover storage pits with shade nets during peak summer months to lower evaporation losses by up to 25%.\n\nAlways pair stored pond water with drip or sprinkler emitters rather than flood channels so every cubic metre translates directly into grain or fruit weight.",
            "KrishiMitra Water Advisory",
            "/static/images/hero-farm.jpg",
        ),
        (
            "ধানের জমিতে সুষম সার ও জল ব্যবস্থাপনা নির্দেশিকা",
            "paddy-balanced-fertilizer-water-management-bn",
            "Soil Health",
            "bn",
            "উচ্চ ফলনশীল আমন ও বোরো ধানের জন্য নাইট্রোজেন ভাগ করে প্রয়োগ এবং পর্যায়ক্রমিক ভেজা-শুকনো সেচ পদ্ধতির ব্যবহারিক নিয়ম।",
            "ধানের জমিতে সবসময় দাঁড়িয়ে থাকা জল রাখা বাধ্যতামূলক নয়। চারা রোপণের পর পর্যায়ক্রমিক ভেজা ও শুকনো পদ্ধতি (AWD) ব্যবহার করলে সেচের জল প্রায় ২৫% সাশ্রয় হয় এবং শিকড়ের স্বাস্থ্য ভালো থাকে।\n\nইউরিয়া সার একবারে না দিয়ে মূল চাষের সময়, কুশি বের হওয়ার সময় এবং থোড় আসার সময় — এই তিন ধাপে প্রয়োগ করলে অপচয় কমে এবং দানার পুষ্টি ঠিক থাকে।\n\nপাতার নিচের অংশ নিয়মিত পর্যবেক্ষণ করুন ও বাদামী দাগ বা পোকার আক্রমণ দেখা গেলে নিকটবর্তী কৃষি বিজ্ঞান কেন্দ্রের পরামর্শ নিন।",
            "কৃষিমিত্র কৃষি ডেস্ক",
            "/static/images/disease-leaf.jpg",
        ),
        (
            "रबी गेहूँ की बुवाई, मिट्टी जाँच और पहली सिंचाई का सही समय",
            "rabi-wheat-sowing-soil-test-first-irrigation-hi",
            "Seasonal Guide",
            "hi",
            "गेहूँ की बेहतर पैदावार के लिए बीज उपचार, उचित पंक्ति दूरी और बुवाई के 21 दिन बाद क्राउन रूट सिंचाई का महत्व।",
            "रबी मौसम में गेहूँ की समय पर बुवाई (नवंबर के पहले पखवाड़े में) करने से मार्च की गर्मी से दानों का सिकुड़ना रोका जा सकता है। बुवाई से पहले मिट्टी जाँच कार्ड के अनुसार फॉस्फोरस व पोटाश की पूरी मात्रा आधार रूप में दें।\n\nपहली सिंचाई बुवाई के 20 से 22 दिन बाद क्राउन रूट इनीशिएशन (CRI) अवस्था में अत्यंत आवश्यक होती है। इस समय नमी की कमी से जड़ों का विकास और कल्लों की संख्या सीधे प्रभावित होती है।\n\nखरपतवार नियंत्रण व हल्की निराई-गुड़ाई से पोषक तत्वों का सीधा लाभ मुख्य फसल को मिलता है।",
            "कृषिमित्र सलाह केंद्र",
            "/static/images/soil-care.jpg",
        ),
    ]
    for title, slug, cat, lang, summ, content, author, img in extra_resources:
        if not Resource.query.filter_by(slug=slug).first():
            db.session.add(
                Resource(
                    title=title,
                    slug=slug,
                    category=cat,
                    language=lang,
                    summary=summ,
                    content=content,
                    author=author,
                    image_url=img,
                    is_published=True,
                    created_by=admin.id,
                )
            )
            summary["resources"] += 1

    # 5. Additional clearly labelled demo market rows
    extra_prices = [
        ("Chilli (Dry)", "Guntur Sannam", "Guntur Yard", "Guntur", "Andhra Pradesh", 13800, 16200, 15100),
        ("Turmeric", "Finger", "Erode Mandi", "Erode", "Tamil Nadu", 11800, 13600, 12900),
        ("Maize", "Hybrid Yellow", "Davangere Market", "Davangere", "Karnataka", 2050, 2320, 2190),
        ("Sugarcane", "Co-0238", "Muzaffarnagar Mandi", "Muzaffarnagar", "Uttar Pradesh", 340, 385, 370),
        ("Groundnut", "Bold", "Junagadh APMC", "Junagadh", "Gujarat", 5900, 6650, 6320),
        ("Chana (Gram)", "Desi", "Vidisha Mandi", "Vidisha", "Madhya Pradesh", 5450, 5980, 5740),
        ("Garlic", "Ooty", "Mandsaur Mandi", "Mandsaur", "Madhya Pradesh", 9800, 13200, 11400),
        ("Green Pea", "Arkel", "Varanasi Mandi", "Varanasi", "Uttar Pradesh", 2850, 3600, 3250),
    ]
    for comm, var, mkt, dist, st, mn, mx, md in extra_prices:
        if not MarketPrice.query.filter_by(commodity=comm, market_name=mkt, is_demo=True).first():
            db.session.add(
                MarketPrice(
                    commodity=comm,
                    variety=var,
                    market_name=mkt,
                    district=dist,
                    state=st,
                    min_price=mn,
                    max_price=mx,
                    modal_price=md,
                    unit="₹/Quintal",
                    price_date=today,
                    source="demo_reference",
                    is_demo=True,
                )
            )
            summary["market_rows"] += 1

    # 6. Sample contact inquiries & audit logs for Admin Console
    if ContactMessage.query.count() == 0:
        db.session.add_all([
            ContactMessage(name="Biplab Das", email="biplab.das@example.com", phone="9831223344", subject="Bengali voice recognition microphone setup", message="My mobile Chrome captures Bengali speech accurately — how can I set Bengali as my default workspace language permanently?", status="new"),
            ContactMessage(name="Kavita Deshmukh", email="kavita.d@example.com", phone="9822334455", subject="Soil Health Card NPK mapping", message="Our KVK report lists organic carbon and zinc in addition to NPK. Should we keep those in the plot notes field?", status="in_review", admin_notes="Drafting guide update covering micronutrients."),
            ContactMessage(name="Harpreet Singh", email="harpreet.gill@example.com", phone="9814556677", subject="Exporting seasonal PDF report for cooperative", message="Used the ReportLab PDF export for our cooperative review meeting — worked cleanly. Would appreciate Punjabi translation in a future update.", status="resolved", admin_notes="Logged Punjabi localization request."),
        ])

    if AuditLog.query.count() == 0:
        db.session.add_all([
            AuditLog(user_id=admin.id, action="system.demo_seeded", target_type="database", target_id="krishimitra_ai", details="Loaded local development demo accounts and reference records", ip_address="127.0.0.1"),
            AuditLog(user_id=rajesh.id, action="auth.login_success", target_type="user", target_id=str(rajesh.id), details="Demo farmer signed in", ip_address="127.0.0.1"),
            AuditLog(user_id=admin.id, action="admin.resource_created", target_type="resource", target_id="guides", details="Published multilingual EN/BN/HI field guides", ip_address="127.0.0.1"),
        ])

    db.session.commit()
    return summary


if __name__ == "__main__":
    app = create_app("development")
    with app.app_context():
        result = seed_all()
        print("[OK] Demo seed completed:", result)
        print("--------------------------------------------------------------")
        print(" LOCAL DEVELOPMENT DEMO ACCOUNTS (Do NOT use in production)")
        print(f"   Farmer 1 : {DEMO_FARMER_EMAIL}  |  Password: {DEMO_FARMER_PASS}  |  Mobile: 9830011223")
        print(f"   Farmer 2 : {DEMO_FARMER2_EMAIL} |  Password: {DEMO_FARMER2_PASS}  |  Mobile: 9825044556")
        print(f"   Admin    : {DEMO_ADMIN_EMAIL}   |  Password: {DEMO_ADMIN_PASS}")
        print("--------------------------------------------------------------")
