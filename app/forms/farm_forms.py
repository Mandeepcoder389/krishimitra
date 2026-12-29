from flask_wtf import FlaskForm
from wtforms import DateField, DecimalField, EmailField, IntegerField, SelectField, StringField, TextAreaField, BooleanField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional


SOIL_CHOICES = [
    ("Alluvial", "Alluvial"),
    ("Black (Regur)", "Black (Regur)"),
    ("Red & Yellow", "Red & Yellow"),
    ("Laterite", "Laterite"),
    ("Loamy", "Loamy"),
    ("Sandy Loam", "Sandy Loam"),
    ("Clay Loam", "Clay Loam"),
]

IRRIGATION_CHOICES = [
    ("Drip", "Drip Irrigation"),
    ("Sprinkler", "Sprinkler"),
    ("Canal / Furrow", "Canal / Furrow"),
    ("Tubewell / Borewell", "Tubewell / Borewell"),
    ("Rainfed", "Rainfed"),
]

SEASON_CHOICES = [
    ("Kharif", "Kharif (Monsoon)"),
    ("Rabi", "Rabi (Winter)"),
    ("Zaid", "Zaid (Summer)"),
    ("Perennial", "Perennial"),
]


class FarmForm(FlaskForm):
    name = StringField("Farm / Plot Name", validators=[DataRequired(), Length(max=120)])
    location = StringField("Location / Landmark", validators=[Optional(), Length(max=160)])
    state = StringField("State", validators=[Optional(), Length(max=80)])
    district = StringField("District", validators=[Optional(), Length(max=80)])
    area_acres = DecimalField("Area (Acres)", validators=[DataRequired(), NumberRange(min=0.01, max=10000)], places=2)
    soil_type = SelectField("Soil Type", choices=SOIL_CHOICES, validators=[Optional()])
    irrigation_type = SelectField("Primary Irrigation", choices=IRRIGATION_CHOICES, validators=[Optional()])
    water_source = StringField("Water Source", validators=[Optional(), Length(max=80)])
    soil_ph = DecimalField("Soil pH", validators=[Optional(), NumberRange(min=0, max=14)], places=2)
    nitrogen = DecimalField("Nitrogen (N kg/ha)", validators=[Optional(), NumberRange(min=0, max=500)], places=2)
    phosphorus = DecimalField("Phosphorus (P kg/ha)", validators=[Optional(), NumberRange(min=0, max=500)], places=2)
    potassium = DecimalField("Potassium (K kg/ha)", validators=[Optional(), NumberRange(min=0, max=500)], places=2)
    notes = TextAreaField("Notes", validators=[Optional(), Length(max=1000)])


class CropForm(FlaskForm):
    farm_id = SelectField("Farm / Plot", coerce=int, validators=[DataRequired()])
    crop_name = StringField("Crop Name", validators=[DataRequired(), Length(max=100)])
    variety = StringField("Variety", validators=[Optional(), Length(max=100)])
    season = SelectField("Season", choices=SEASON_CHOICES, default="Kharif")
    area_acres = DecimalField("Planted Area (Acres)", validators=[DataRequired(), NumberRange(min=0.01, max=10000)], places=2)
    sowing_date = DateField("Sowing Date", validators=[Optional()])
    expected_harvest_date = DateField("Expected Harvest Date", validators=[Optional()])
    growth_stage = SelectField(
        "Growth Stage",
        choices=[
            ("Land Preparation", "Land Preparation"),
            ("Sowing / Nursery", "Sowing / Nursery"),
            ("Vegetative", "Vegetative"),
            ("Flowering", "Flowering"),
            ("Fruiting / Grain Fill", "Fruiting / Grain Fill"),
            ("Maturity", "Maturity"),
            ("Harvested", "Harvested"),
        ],
        default="Vegetative",
    )
    status = SelectField(
        "Status",
        choices=[("growing", "Growing"), ("planned", "Planned"), ("harvested", "Harvested"), ("failed", "Damaged / Closed")],
        default="growing",
    )
    expected_yield_kg = DecimalField("Expected Yield (kg)", validators=[Optional(), NumberRange(min=0)], places=2)
    notes = TextAreaField("Notes", validators=[Optional(), Length(max=1000)])


class TaskForm(FlaskForm):
    title = StringField("Task Title", validators=[DataRequired(), Length(max=160)])
    farm_id = SelectField("Farm (Optional)", coerce=int, validators=[Optional()])
    crop_id = SelectField("Crop (Optional)", coerce=int, validators=[Optional()])
    category = SelectField(
        "Category",
        choices=[
            ("irrigation", "Irrigation"),
            ("fertilizer", "Fertilizer / Soil"),
            ("pest_control", "Scouting / Pest Control"),
            ("sowing", "Sowing / Transplanting"),
            ("harvest", "Harvesting"),
            ("maintenance", "Equipment Maintenance"),
            ("market", "Mandi / Selling"),
            ("general", "General"),
        ],
        default="general",
    )
    priority = SelectField("Priority", choices=[("low", "Low"), ("medium", "Medium"), ("high", "High")], default="medium")
    due_date = DateField("Due Date", validators=[Optional()])
    status = SelectField(
        "Status",
        choices=[("pending", "Pending"), ("in_progress", "In Progress"), ("completed", "Completed"), ("cancelled", "Cancelled")],
        default="pending",
    )
    description = TextAreaField("Details", validators=[Optional(), Length(max=1000)])


class CalendarEventForm(FlaskForm):
    title = StringField("Event Title", validators=[DataRequired(), Length(max=160)])
    event_type = SelectField(
        "Event Type",
        choices=[
            ("sowing", "Sowing"),
            ("irrigation", "Irrigation"),
            ("fertilizer", "Fertilizer Application"),
            ("scouting", "Disease Scouting"),
            ("harvest", "Harvest Window"),
            ("market", "Mandi Sale"),
            ("field_work", "General Field Work"),
        ],
        default="field_work",
    )
    farm_id = SelectField("Farm (Optional)", coerce=int, validators=[Optional()])
    start_date = DateField("Start Date", validators=[DataRequired()])
    end_date = DateField("End Date (Optional)", validators=[Optional()])
    notes = TextAreaField("Notes", validators=[Optional(), Length(max=1000)])


class ExpenseForm(FlaskForm):
    title = StringField("Expense Description", validators=[DataRequired(), Length(max=160)])
    farm_id = SelectField("Farm (Optional)", coerce=int, validators=[Optional()])
    crop_id = SelectField("Crop (Optional)", coerce=int, validators=[Optional()])
    category = SelectField(
        "Category",
        choices=[
            ("seeds", "Seeds & Saplings"),
            ("fertilizer", "Fertilizers & Manure"),
            ("pesticide", "Crop Protection"),
            ("labour", "Labour"),
            ("irrigation", "Irrigation / Electricity"),
            ("fuel", "Fuel & Machinery"),
            ("transport", "Transport & Mandi Fees"),
            ("other", "Other"),
        ],
        default="seeds",
    )
    amount = DecimalField("Amount (₹)", validators=[DataRequired(), NumberRange(min=0.01, max=99999999)], places=2)
    expense_date = DateField("Date", validators=[DataRequired()])
    payment_method = SelectField(
        "Payment Method",
        choices=[("UPI", "UPI"), ("Cash", "Cash"), ("Bank Transfer", "Bank Transfer"), ("KCC / Credit", "KCC / Credit")],
        default="UPI",
    )
    vendor = StringField("Vendor / Shop", validators=[Optional(), Length(max=120)])
    notes = TextAreaField("Notes", validators=[Optional(), Length(max=1000)])


class HarvestForm(FlaskForm):
    farm_id = SelectField("Farm", coerce=int, validators=[DataRequired()])
    crop_id = SelectField("Crop Record (Optional)", coerce=int, validators=[Optional()])
    crop_name = StringField("Crop Name", validators=[DataRequired(), Length(max=100)])
    harvest_date = DateField("Harvest Date", validators=[DataRequired()])
    quantity_kg = DecimalField("Quantity (kg)", validators=[DataRequired(), NumberRange(min=0.1, max=9999999)], places=2)
    quality_grade = SelectField(
        "Quality Grade",
        choices=[("Grade A", "Grade A (Premium)"), ("Grade B", "Grade B (Standard)"), ("Grade C", "Grade C (Fair)")],
        default="Grade A",
    )
    market_price_per_kg = DecimalField("Sale Rate (₹/kg)", validators=[Optional(), NumberRange(min=0, max=100000)], places=2)
    buyer_name = StringField("Buyer / Mandi", validators=[Optional(), Length(max=120)])
    storage_location = StringField("Storage Location", validators=[Optional(), Length(max=120)])
    notes = TextAreaField("Notes", validators=[Optional(), Length(max=1000)])


class IrrigationLogForm(FlaskForm):
    farm_id = SelectField("Farm", coerce=int, validators=[DataRequired()])
    crop_id = SelectField("Crop (Optional)", coerce=int, validators=[Optional()])
    irrigation_date = DateField("Irrigation Date", validators=[DataRequired()])
    duration_minutes = IntegerField("Duration (Minutes)", validators=[DataRequired(), NumberRange(min=1, max=1440)])
    water_volume_liters = DecimalField("Water Volume (Litres)", validators=[Optional(), NumberRange(min=0, max=9999999)], places=2)
    method = SelectField("Method", choices=IRRIGATION_CHOICES, default="Drip")
    soil_moisture_pct = DecimalField("Observed Soil Moisture (%)", validators=[Optional(), NumberRange(min=0, max=100)], places=1)
    notes = TextAreaField("Notes", validators=[Optional(), Length(max=1000)])


class CropRecommendationForm(FlaskForm):
    farm_id = SelectField("Autofill from Farm (Optional)", coerce=int, validators=[Optional()])
    nitrogen = DecimalField("Nitrogen (N)", validators=[DataRequired(), NumberRange(min=0, max=250)], places=2)
    phosphorus = DecimalField("Phosphorus (P)", validators=[DataRequired(), NumberRange(min=0, max=250)], places=2)
    potassium = DecimalField("Potassium (K)", validators=[DataRequired(), NumberRange(min=0, max=300)], places=2)
    temperature = DecimalField("Temperature (°C)", validators=[DataRequired(), NumberRange(min=-5, max=60)], places=2)
    humidity = DecimalField("Humidity (%)", validators=[DataRequired(), NumberRange(min=0, max=100)], places=2)
    ph = DecimalField("Soil pH", validators=[DataRequired(), NumberRange(min=0, max=14)], places=2)
    rainfall = DecimalField("Rainfall (mm)", validators=[DataRequired(), NumberRange(min=0, max=1000)], places=2)
    season = SelectField("Season", choices=SEASON_CHOICES, default="Kharif")


class ContactForm(FlaskForm):
    name = StringField("Your Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = EmailField("Email Address", validators=[DataRequired(), Email(), Length(max=160)])
    phone = StringField("Phone (Optional)", validators=[Optional(), Length(max=25)])
    subject = StringField("Subject", validators=[DataRequired(), Length(min=3, max=180)])
    message = TextAreaField("Message", validators=[DataRequired(), Length(min=10, max=3000)])


class ResourceForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=180)])
    category = SelectField(
        "Category",
        choices=[
            ("Soil Health", "Soil Health"),
            ("Irrigation", "Irrigation"),
            ("Crop Protection", "Crop Protection"),
            ("Market Intelligence", "Market Intelligence"),
            ("Seasonal Guide", "Seasonal Guide"),
            ("Government Schemes", "Government Schemes"),
        ],
        default="Soil Health",
    )
    language = SelectField("Language", choices=[("en", "English"), ("bn", "Bengali"), ("hi", "Hindi")], default="en")
    summary = TextAreaField("Short Summary", validators=[DataRequired(), Length(max=350)])
    content = TextAreaField("Article Content", validators=[DataRequired()])
    author = StringField("Author", validators=[Optional(), Length(max=120)], default="KrishiMitra Editorial Desk")
    image_url = StringField("Cover Image URL", validators=[Optional(), Length(max=255)])
    is_published = BooleanField("Publish immediately", default=True)
