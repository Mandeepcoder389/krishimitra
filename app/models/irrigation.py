from app.extensions import db
from .user import TABLE_OPTS, utcnow


class IrrigationLog(db.Model):
    __tablename__ = "irrigation_logs"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False, index=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True)
    irrigation_date = db.Column(db.Date, nullable=False, index=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=30)
    water_volume_liters = db.Column(db.Numeric(12, 2), nullable=True)
    method = db.Column(db.String(50), nullable=False, default="Drip")
    soil_moisture_pct = db.Column(db.Numeric(5, 2), nullable=True)
    advisory_status = db.Column(db.String(50), nullable=True)
    weather_note = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    owner = db.relationship("User", back_populates="irrigation_logs")
    farm = db.relationship("Farm", back_populates="irrigation_logs")
    crop = db.relationship("Crop", foreign_keys=[crop_id])
