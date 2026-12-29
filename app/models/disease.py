from app.extensions import db
from .user import TABLE_OPTS, utcnow


class DiseaseScan(db.Model):
    __tablename__ = "disease_scans"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = db.Column(db.Integer, db.ForeignKey("farms.id", ondelete="SET NULL"), nullable=True)
    crop_id = db.Column(db.Integer, db.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True)
    image_filename = db.Column(db.String(255), nullable=False)
    plant_part = db.Column(db.String(50), nullable=False, default="Leaf")
    status = db.Column(db.String(30), nullable=False, default="model_unavailable", index=True)
    predicted_label = db.Column(db.String(160), nullable=True)
    confidence = db.Column(db.Numeric(5, 2), nullable=True)
    severity = db.Column(db.String(40), nullable=True)
    symptoms = db.Column(db.Text, nullable=True)
    treatment_advice = db.Column(db.Text, nullable=True)
    prevention_advice = db.Column(db.Text, nullable=True)
    image_stats_json = db.Column(db.Text, nullable=True)
    model_name = db.Column(db.String(120), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    owner = db.relationship("User", back_populates="disease_scans")
    farm = db.relationship("Farm", foreign_keys=[farm_id])
    crop = db.relationship("Crop", foreign_keys=[crop_id])
