import re
import uuid
from pathlib import Path
from flask import current_app, request
from PIL import Image, UnidentifiedImageError

from app.extensions import db
from app.models import AuditLog, Notification


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", text or "").strip().lower()
    cleaned = re.sub(r"[\s_-]+", "-", cleaned)
    return cleaned[:180] or f"item-{uuid.uuid4().hex[:8]}"


def log_audit(action: str, target_type: str | None = None, target_id: str | int | None = None, details: str | None = None, user_id: int | None = None) -> None:
    try:
        from flask_login import current_user

        uid = user_id if user_id is not None else (current_user.id if current_user.is_authenticated else None)
        entry = AuditLog(
            user_id=uid,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            details=details,
            ip_address=request.headers.get("X-Forwarded-For", request.remote_addr or "")[:45],
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()


def notify_user(user_id: int, title: str, message: str, level: str = "info", category: str = "system", link_url: str | None = None) -> None:
    try:
        n = Notification(
            user_id=user_id,
            title=title[:160],
            message=message,
            level=level,
            category=category,
            link_url=link_url,
        )
        db.session.add(n)
        db.session.commit()
    except Exception:
        db.session.rollback()


def allowed_image_file(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})


def save_private_image(file_storage) -> tuple[str | None, str | None]:
    """Validate and save an uploaded image privately with a UUID filename.

    Returns (saved_filename, error_message).
    """
    if not file_storage or not file_storage.filename:
        return None, "Please select an image file to upload."
    if not allowed_image_file(file_storage.filename):
        return None, "Only PNG, JPG, JPEG, and WEBP image files are permitted."

    ext = file_storage.filename.rsplit(".", 1)[1].lower()
    if ext == "jpeg":
        ext = "jpg"
    filename = f"{uuid.uuid4().hex}.{ext}"
    upload_dir = Path(current_app.config["PRIVATE_UPLOAD_DIR"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / filename

    try:
        file_storage.save(str(target))
        with Image.open(target) as img:
            img.verify()
        # Re-open to check minimum dimensions
        with Image.open(target) as img:
            w, h = img.size
            if w < 64 or h < 64:
                target.unlink(missing_ok=True)
                return None, "Image is too small. Please upload a clear photo at least 64×64 pixels."
        return filename, None
    except (UnidentifiedImageError, OSError, ValueError):
        target.unlink(missing_ok=True)
        return None, "The uploaded file is not a valid image."


def safe_redirect_url(next_url: str | None, fallback: str) -> str:
    if next_url and next_url.startswith("/") and not next_url.startswith("//") and "\\" not in next_url:
        return next_url
    return fallback


def format_inr(value) -> str:
    try:
        num = float(value or 0)
    except (TypeError, ValueError):
        return "₹0"
    neg = num < 0
    num = abs(num)
    s = f"{num:,.2f}"
    if s.endswith(".00"):
        s = s[:-3]
    return f"-₹{s}" if neg else f"₹{s}"
