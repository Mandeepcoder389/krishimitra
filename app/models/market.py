from app.extensions import db
from .user import TABLE_OPTS, utcnow


class MarketPrice(db.Model):
    __tablename__ = "market_prices"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    commodity = db.Column(db.String(100), nullable=False, index=True)
    variety = db.Column(db.String(100), nullable=True)
    market_name = db.Column(db.String(140), nullable=False, index=True)
    district = db.Column(db.String(80), nullable=True, index=True)
    state = db.Column(db.String(80), nullable=False, index=True)
    min_price = db.Column(db.Numeric(10, 2), nullable=False)
    max_price = db.Column(db.Numeric(10, 2), nullable=False)
    modal_price = db.Column(db.Numeric(10, 2), nullable=False)
    unit = db.Column(db.String(30), nullable=False, default="₹/Quintal")
    price_date = db.Column(db.Date, nullable=False, index=True)
    source = db.Column(db.String(80), nullable=False, default="agmarknet")
    is_demo = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "commodity": self.commodity,
            "variety": self.variety or "Common",
            "market_name": self.market_name,
            "district": self.district or "",
            "state": self.state,
            "min_price": float(self.min_price or 0),
            "max_price": float(self.max_price or 0),
            "modal_price": float(self.modal_price or 0),
            "unit": self.unit,
            "price_date": self.price_date.isoformat() if self.price_date else None,
            "source": self.source,
            "is_demo": self.is_demo,
        }


class WeatherSnapshot(db.Model):
    __tablename__ = "weather_snapshots"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    location_query = db.Column(db.String(140), nullable=False, index=True)
    city = db.Column(db.String(100), nullable=True)
    country = db.Column(db.String(20), nullable=True)
    temperature_c = db.Column(db.Numeric(5, 2), nullable=True)
    feels_like_c = db.Column(db.Numeric(5, 2), nullable=True)
    humidity = db.Column(db.Integer, nullable=True)
    wind_speed = db.Column(db.Numeric(6, 2), nullable=True)
    rainfall_mm = db.Column(db.Numeric(6, 2), nullable=True)
    condition_main = db.Column(db.String(60), nullable=True)
    condition_desc = db.Column(db.String(140), nullable=True)
    icon_code = db.Column(db.String(20), nullable=True)
    raw_json = db.Column(db.Text, nullable=True)
    fetched_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
