from app.extensions import db
from .user import TABLE_OPTS, utcnow


class Farm(db.Model):
    __tablename__ = "farms"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(160), nullable=True)
    state = db.Column(db.String(80), nullable=True)
    district = db.Column(db.String(80), nullable=True)
    area_acres = db.Column(db.Numeric(10, 2), nullable=False, default=1.00)
    soil_type = db.Column(db.String(60), nullable=True)
    irrigation_type = db.Column(db.String(60), nullable=True)
    water_source = db.Column(db.String(80), nullable=True)
    soil_ph = db.Column(db.Numeric(4, 2), nullable=True)
    nitrogen = db.Column(db.Numeric(7, 2), nullable=True)
    phosphorus = db.Column(db.Numeric(7, 2), nullable=True)
    potassium = db.Column(db.Numeric(7, 2), nullable=True)
    latitude = db.Column(db.Numeric(9, 6), nullable=True)
    longitude = db.Column(db.Numeric(9, 6), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    owner = db.relationship("User", back_populates="farms")
    crops = db.relationship("Crop", back_populates="farm", cascade="all, delete-orphan", lazy="dynamic")
    irrigation_logs = db.relationship("IrrigationLog", back_populates="farm", cascade="all, delete-orphan", lazy="dynamic")
    harvests = db.relationship("Harvest", back_populates="farm", cascade="all, delete-orphan", lazy="dynamic")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location or ", ".join(p for p in (self.district, self.state) if p),
            "state": self.state,
            "district": self.district,
            "area_acres": float(self.area_acres or 0),
            "soil_type": self.soil_type,
            "irrigation_type": self.irrigation_type,
            "water_source": self.water_source,
            "soil_ph": float(self.soil_ph) if self.soil_ph is not None else None,
        }


class Task(db.Model):
    __tablename__ = "tasks"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="SET NULL"), nullable=True, index=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True, index=True)
    title = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(50), nullable=False, default="general")
    priority = db.Column(db.String(20), nullable=False, default="medium")
    due_date = db.Column(db.Date, nullable=True, index=True)
    status = db.Column(db.String(25), nullable=False, default="pending", index=True)
    description = db.Column(db.Text, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    owner = db.relationship("User", back_populates="tasks")
    farm = db.relationship("Farm", foreign_keys=[farm_id])
    crop = db.relationship("Crop", foreign_keys=[crop_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "priority": self.priority,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "status": self.status,
            "farm_id": self.farm_id,
            "farm_name": self.farm.name if self.farm else None,
            "crop_id": self.crop_id,
            "crop_name": self.crop.crop_name if self.crop else None,
            "description": self.description,
        }


class CalendarEvent(db.Model):
    __tablename__ = "calendar_events"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="SET NULL"), nullable=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(160), nullable=False)
    event_type = db.Column(db.String(40), nullable=False, default="field_work")
    start_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    owner = db.relationship("User", back_populates="calendar_events")
    farm = db.relationship("Farm", foreign_keys=[farm_id])
    crop = db.relationship("Crop", foreign_keys=[crop_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "event_type": self.event_type,
            "start_date": self.start_date.isoformat() if self.start_date else None,
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "farm_name": self.farm.name if self.farm else None,
            "crop_name": self.crop.crop_name if self.crop else None,
            "notes": self.notes,
        }


class Expense(db.Model):
    __tablename__ = "expenses"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="SET NULL"), nullable=True, index=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True)
    category = db.Column(db.String(50), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False, index=True)
    payment_method = db.Column(db.String(40), nullable=True)
    vendor = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    owner = db.relationship("User", back_populates="expenses")
    farm = db.relationship("Farm", foreign_keys=[farm_id])
    crop = db.relationship("Crop", foreign_keys=[crop_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category": self.category,
            "title": self.title,
            "amount": float(self.amount or 0),
            "expense_date": self.expense_date.isoformat() if self.expense_date else None,
            "payment_method": self.payment_method,
            "vendor": self.vendor,
            "farm_name": self.farm.name if self.farm else None,
        }


class Harvest(db.Model):
    __tablename__ = "harvests"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True)
    crop_name = db.Column(db.String(100), nullable=False)
    harvest_date = db.Column(db.Date, nullable=False, index=True)
    quantity_kg = db.Column(db.Numeric(12, 2), nullable=False)
    quality_grade = db.Column(db.String(30), nullable=True, default="Grade A")
    market_price_per_kg = db.Column(db.Numeric(10, 2), nullable=True, default=0)
    total_revenue = db.Column(db.Numeric(14, 2), nullable=True, default=0)
    buyer_name = db.Column(db.String(120), nullable=True)
    storage_location = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    owner = db.relationship("User", back_populates="harvests")
    farm = db.relationship("Farm", back_populates="harvests")
    crop = db.relationship("Crop", foreign_keys=[crop_id])

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "crop_name": self.crop_name,
            "harvest_date": self.harvest_date.isoformat() if self.harvest_date else None,
            "quantity_kg": float(self.quantity_kg or 0),
            "quality_grade": self.quality_grade,
            "market_price_per_kg": float(self.market_price_per_kg or 0),
            "total_revenue": float(self.total_revenue or 0),
            "farm_name": self.farm.name if self.farm else None,
        }
