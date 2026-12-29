import json
from app.extensions import db
from .user import TABLE_OPTS, utcnow


class Crop(db.Model):
    __tablename__ = "crops"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True)
    crop_name = db.Column(db.String(100), nullable=False, index=True)
    variety = db.Column(db.String(100), nullable=True)
    season = db.Column(db.String(30), nullable=False, default="Kharif")
    area_acres = db.Column(db.Numeric(10, 2), nullable=False, default=0.50)
    sowing_date = db.Column(db.Date, nullable=True)
    expected_harvest_date = db.Column(db.Date, nullable=True)
    growth_stage = db.Column(db.String(50), nullable=False, default="Vegetative")
    status = db.Column(db.String(30), nullable=False, default="growing", index=True)
    expected_yield_kg = db.Column(db.Numeric(12, 2), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    owner = db.relationship("User", back_populates="crops")
    farm = db.relationship("Farm", back_populates="crops")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "farm_id": self.farm_id,
            "farm_name": self.farm.name if self.farm else None,
            "crop_name": self.crop_name,
            "variety": self.variety,
            "season": self.season,
            "area_acres": float(self.area_acres or 0),
            "growth_stage": self.growth_stage,
            "status": self.status,
            "sowing_date": self.sowing_date.isoformat() if self.sowing_date else None,
            "expected_harvest_date": self.expected_harvest_date.isoformat() if self.expected_harvest_date else None,
        }


class CropRecommendation(db.Model):
    __tablename__ = "crop_recommendations"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="SET NULL"), nullable=True)
    nitrogen = db.Column(db.Numeric(7, 2), nullable=False)
    phosphorus = db.Column(db.Numeric(7, 2), nullable=False)
    potassium = db.Column(db.Numeric(7, 2), nullable=False)
    temperature = db.Column(db.Numeric(5, 2), nullable=False)
    humidity = db.Column(db.Numeric(5, 2), nullable=False)
    ph = db.Column(db.Numeric(4, 2), nullable=False)
    rainfall = db.Column(db.Numeric(7, 2), nullable=False)
    season = db.Column(db.String(30), nullable=True)
    status = db.Column(db.String(30), nullable=False, default="completed")
    recommended_crop = db.Column(db.String(100), nullable=True)
    confidence = db.Column(db.Numeric(5, 2), nullable=True)
    alternatives_json = db.Column(db.Text, nullable=True)
    model_name = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    owner = db.relationship("User", back_populates="crop_recommendations")
    farm = db.relationship("Farm", foreign_keys=[farm_id])

    @property
    def alternatives(self) -> list:
        if not self.alternatives_json:
            return []
        try:
            return json.loads(self.alternatives_json)
        except (ValueError, TypeError):
            return []
