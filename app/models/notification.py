from app.extensions import db
from .user import TABLE_OPTS, utcnow


class Notification(db.Model):
    __tablename__ = "notifications"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    level = db.Column(db.String(20), nullable=False, default="info")
    category = db.Column(db.String(40), nullable=False, default="system")
    link_url = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", back_populates="notifications")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "level": self.level,
            "category": self.category,
            "link_url": self.link_url,
            "is_read": self.is_read,
            "created_at": self.created_at.strftime("%d %b %Y, %I:%M %p") if self.created_at else "",
        }


class Resource(db.Model):
    __tablename__ = "resources"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    slug = db.Column(db.String(200), unique=True, nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False, index=True)
    language = db.Column(db.String(5), nullable=False, default="en")
    summary = db.Column(db.String(350), nullable=False)
    content = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(120), nullable=True, default="KrishiMitra Editorial Desk")
    image_url = db.Column(db.String(255), nullable=True)
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class ContactMessage(db.Model):
    __tablename__ = "contact_messages"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), nullable=False)
    phone = db.Column(db.String(25), nullable=True)
    subject = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(25), nullable=False, default="new", index=True)
    admin_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AssistantMessage(db.Model):
    __tablename__ = "assistant_messages"
    __table_args__ = TABLE_OPTS

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = db.Column(db.String(64), nullable=False, default="default", index=True)
    role = db.Column(db.String(20), nullable=False)
    language = db.Column(db.String(5), nullable=False, default="en")
    content = db.Column(db.Text, nullable=False)
    input_mode = db.Column(db.String(15), nullable=False, default="text")
    provider = db.Column(db.String(60), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", back_populates="assistant_messages")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "role": self.role,
            "language": self.language,
            "content": self.content,
            "input_mode": self.input_mode,
            "provider": self.provider,
            "created_at": self.created_at.strftime("%I:%M %p") if self.created_at else "",
        }
