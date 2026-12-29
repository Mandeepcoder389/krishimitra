from datetime import datetime, timezone
import hashlib
import secrets

import bcrypt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from flask_login import UserMixin

from app.extensions import db

_argon2 = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

TABLE_OPTS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Role(db.Model):
    __tablename__ = "roles"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(32), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)

    users = db.relationship("User", back_populates="role", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    mobile = db.Column(db.String(20), unique=True, nullable=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    preferred_language = db.Column(db.String(5), nullable=False, default="en")
    state = db.Column(db.String(80), nullable=True)
    district = db.Column(db.String(80), nullable=True)
    village = db.Column(db.String(120), nullable=True)
    avatar_url = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    theme_preference = db.Column(db.String(12), nullable=False, default="light")
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    role = db.relationship("Role", back_populates="users")
    farms = db.relationship("Farm", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    crops = db.relationship("Crop", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    disease_scans = db.relationship("DiseaseScan", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    crop_recommendations = db.relationship("CropRecommendation", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    irrigation_logs = db.relationship("IrrigationLog", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    tasks = db.relationship("Task", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    calendar_events = db.relationship("CalendarEvent", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    expenses = db.relationship("Expense", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    harvests = db.relationship("Harvest", back_populates="owner", cascade="all, delete-orphan", lazy="dynamic")
    notifications = db.relationship("Notification", back_populates="user", cascade="all, delete-orphan", lazy="dynamic")
    assistant_messages = db.relationship("AssistantMessage", back_populates="user", cascade="all, delete-orphan", lazy="dynamic")
    reset_tokens = db.relationship("PasswordResetToken", back_populates="user", cascade="all, delete-orphan", lazy="dynamic")

    def set_password(self, raw_password: str) -> None:
        self.password_hash = _argon2.hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        if not self.password_hash or not raw_password:
            return False
        if self.password_hash.startswith("$argon2"):
            try:
                return _argon2.verify(self.password_hash, raw_password)
            except (VerifyMismatchError, InvalidHashError):
                return False
        if self.password_hash.startswith(("$2a$", "$2b$", "$2y$")):
            try:
                return bcrypt.checkpw(raw_password.encode("utf-8"), self.password_hash.encode("utf-8"))
            except ValueError:
                return False
        return False

    @property
    def is_admin(self) -> bool:
        return self.role is not None and self.role.name == "admin"

    @property
    def is_farmer(self) -> bool:
        return self.role is not None and self.role.name == "farmer"

    @property
    def role_name(self) -> str:
        return self.role.name if self.role else "farmer"

    @property
    def location_label(self) -> str:
        parts = [p for p in (self.village, self.district, self.state) if p]
        return ", ".join(parts) if parts else "Not set"

    @property
    def initials(self) -> str:
        words = [w for w in (self.full_name or "U").split() if w]
        if len(words) >= 2:
            return (words[0][0] + words[-1][0]).upper()
        return words[0][:2].upper()

    def get_id(self) -> str:
        return str(self.id)

    def to_safe_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "mobile": self.mobile,
            "role": self.role_name,
            "preferred_language": self.preferred_language,
            "state": self.state,
            "district": self.district,
            "village": self.village,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="reset_tokens")

    @staticmethod
    def hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    @classmethod
    def issue(cls, user_id: int, raw_token: str | None = None, expires_at: datetime | None = None) -> tuple["PasswordResetToken", str]:
        token = raw_token or secrets.token_urlsafe(32)
        record = cls(
            user_id=user_id,
            token_hash=cls.hash_token(token),
            expires_at=expires_at or utcnow(),
        )
        return record, token

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and self.expires_at > utcnow()


class EmailOTP(db.Model):
    __tablename__ = "email_otps"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    email = db.Column(db.String(160), nullable=False, index=True)
    otp_hash = db.Column(db.String(64), nullable=False, index=True)
    purpose = db.Column(db.String(32), nullable=False, default="register")
    attempts = db.Column(db.Integer, nullable=False, default=0)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", foreign_keys=[user_id])

    @staticmethod
    def hash_otp(raw_otp: str, email: str) -> str:
        payload = f"{email.strip().lower()}:{raw_otp.strip()}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @classmethod
    def issue(cls, user_id: int, email: str, expires_at: datetime, purpose: str = "register") -> tuple["EmailOTP", str]:
        raw_otp = f"{secrets.randbelow(900000) + 100000:06d}"
        record = cls(
            user_id=user_id,
            email=email.strip().lower(),
            otp_hash=cls.hash_otp(raw_otp, email),
            purpose=purpose,
            expires_at=expires_at,
        )
        return record, raw_otp

    @property
    def is_usable(self) -> bool:
        return self.used_at is None and self.expires_at > utcnow() and self.attempts < 5


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = db.Column(db.String(80), nullable=False, index=True)
    target_type = db.Column(db.String(60), nullable=True)
    target_id = db.Column(db.String(60), nullable=True)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", foreign_keys=[user_id])


class SystemSetting(db.Model):
    __tablename__ = "system_settings"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    setting_key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    setting_value = db.Column(db.Text, nullable=True)
    setting_group = db.Column(db.String(50), nullable=False, default="general", index=True)
    description = db.Column(db.String(255), nullable=True)
    is_secret = db.Column(db.Boolean, nullable=False, default=False)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    @classmethod
    def get_value(cls, key: str, default: str = "") -> str:
        row = cls.query.filter_by(setting_key=key).first()
        return row.setting_value if row and row.setting_value is not None else default
