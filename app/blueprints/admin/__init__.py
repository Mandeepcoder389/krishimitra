from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func

from app.extensions import db
from app.forms import ResourceForm
from app.models import (
    AuditLog,
    ContactMessage,
    Crop,
    CropRecommendation,
    DiseaseScan,
    Expense,
    Farm,
    Harvest,
    MarketPrice,
    Resource,
    Role,
    SystemSetting,
    User,
)
from app.services.assistant_service import get_assistant_status
from app.services.crop_service import get_crop_model_status
from app.services.disease_service import get_disease_model_status
from app.utils.decorators import admin_required
from app.utils.security import log_audit, slugify

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_required
def dashboard():
    stats = {
        "total_users": User.query.count(),
        "active_users": User.query.filter_by(is_active=True).count(),
        "total_farms": Farm.query.count(),
        "total_crops": Crop.query.count(),
        "total_scans": DiseaseScan.query.count(),
        "total_recommendations": CropRecommendation.query.count(),
        "new_contacts": ContactMessage.query.filter_by(status="new").count(),
        "published_resources": Resource.query.filter_by(is_published=True).count(),
        "total_harvest_value": float(db.session.query(func.coalesce(func.sum(Harvest.total_revenue), 0)).scalar() or 0),
        "total_expenses": float(db.session.query(func.coalesce(func.sum(Expense.amount), 0)).scalar() or 0),
    }
    recent_users = User.query.order_by(User.created_at.desc()).limit(6).all()
    recent_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(10).all()
    ml_status = {
        "disease": get_disease_model_status(),
        "crop": get_crop_model_status(),
        "assistant": get_assistant_status(),
    }
    return render_template("admin/dashboard.html", stats=stats, recent_users=recent_users, recent_logs=recent_logs, ml_status=ml_status)


@admin_bp.route("/users")
@admin_required
def users():
    q = request.args.get("q", "").strip()
    role_filter = request.args.get("role", "").strip()
    page = request.args.get("page", 1, type=int)

    query = User.query.join(Role)
    if q:
        like = f"%{q}%"
        query = query.filter((User.full_name.ilike(like)) | (User.email.ilike(like)) | (User.mobile.ilike(like)))
    if role_filter in ("farmer", "admin"):
        query = query.filter(Role.name == role_filter)

    pagination = query.order_by(User.created_at.desc()).paginate(page=page, per_page=20, error_out=False)
    return render_template("admin/users.html", pagination=pagination, users=pagination.items, q=q, role_filter=role_filter)


@admin_bp.route("/users/create", methods=["POST"])
@admin_required
def create_user():
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    mobile = (request.form.get("mobile") or "").strip() or None
    password = request.form.get("password") or ""
    role_name = (request.form.get("role") or "farmer").strip()
    state = (request.form.get("state") or "").strip() or None
    district = (request.form.get("district") or "").strip() or None
    language = (request.form.get("preferred_language") or "en").strip()
    is_verified = request.form.get("is_verified") == "1"

    if len(full_name) < 2 or not email or "@" not in email:
        flash("Enter a valid full name and email address.", "danger")
        return redirect(url_for("admin.users"))
    if len(password) < 8:
        flash("Password must be at least 8 characters long.", "danger")
        return redirect(url_for("admin.users"))
    if role_name not in ("farmer", "admin"):
        flash("Invalid role selected.", "danger")
        return redirect(url_for("admin.users"))
    if language not in ("en", "bn", "hi"):
        language = "en"
    if User.query.filter(db.func.lower(User.email) == email).first():
        flash(f"An account with email '{email}' already exists.", "danger")
        return redirect(url_for("admin.users"))
    if mobile and User.query.filter_by(mobile=mobile).first():
        flash(f"Mobile number '{mobile}' is already registered.", "danger")
        return redirect(url_for("admin.users"))

    role = Role.query.filter_by(name=role_name).first()
    if not role:
        role = Role(name=role_name, description=f"{role_name.title()} role")
        db.session.add(role)
        db.session.flush()

    user = User(
        role_id=role.id,
        full_name=full_name,
        email=email,
        mobile=mobile,
        state=state,
        district=district,
        preferred_language=language,
        is_active=True,
        is_verified=is_verified,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    log_audit("admin.user_created", "user", user.id, f"Created {role_name}: {email}")
    flash(f"Account '{full_name}' ({role_name}) created successfully.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id: int):
    from pathlib import Path
    from flask import current_app

    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.users"))
    if user.id == current_user.id:
        flash("You cannot delete your own administrator account.", "warning")
        return redirect(url_for("admin.users"))

    email = user.email
    name = user.full_name
    upload_dir = Path(current_app.config["PRIVATE_UPLOAD_DIR"])
    filenames = [s.image_filename for s in user.disease_scans.all() if s.image_filename]

    db.session.delete(user)
    db.session.commit()

    for fname in filenames:
        try:
            (upload_dir / fname).unlink(missing_ok=True)
        except OSError:
            pass

    log_audit("admin.user_deleted", "user", user_id, f"Deleted account: {email}")
    flash(f"Account '{name}' ({email}) has been permanently deleted.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.users"))
    if user.id == current_user.id:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect(url_for("admin.users"))
    user.is_active = not user.is_active
    db.session.commit()
    log_audit("admin.user_status_toggled", "user", user.id, f"is_active={user.is_active}")
    flash(f"{user.full_name} is now {'active' if user.is_active else 'deactivated'}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id: int):
    user = db.session.get(User, user_id)
    role_name = request.form.get("role", "farmer")
    if not user or role_name not in ("farmer", "admin"):
        flash("Invalid role update request.", "danger")
        return redirect(url_for("admin.users"))
    if user.id == current_user.id and role_name != "admin":
        flash("You cannot remove your own admin privileges.", "warning")
        return redirect(url_for("admin.users"))
    role = Role.query.filter_by(name=role_name).first()
    if role:
        user.role_id = role.id
        db.session.commit()
        log_audit("admin.user_role_changed", "user", user.id, f"role={role_name}")
        flash(f"Updated {user.full_name}'s role to {role_name}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/resources", methods=["GET", "POST"])
@admin_required
def resources():
    form = ResourceForm()
    if form.validate_on_submit():
        base_slug = slugify(form.title.data)
        slug = base_slug
        n = 1
        while Resource.query.filter_by(slug=slug).first():
            slug = f"{base_slug}-{n}"
            n += 1
        article = Resource(
            title=form.title.data.strip(),
            slug=slug,
            category=form.category.data,
            language=form.language.data,
            summary=form.summary.data.strip(),
            content=form.content.data.strip(),
            author=(form.author.data or "KrishiMitra Editorial Desk").strip(),
            image_url=(form.image_url.data or "/static/images/soil-care.jpg").strip(),
            is_published=bool(form.is_published.data),
            created_by=current_user.id,
        )
        db.session.add(article)
        db.session.commit()
        log_audit("admin.resource_created", "resource", article.id, article.title)
        flash("Agricultural resource published.", "success")
        return redirect(url_for("admin.resources"))

    items = Resource.query.order_by(Resource.created_at.desc()).all()
    return render_template("admin/resources.html", form=form, resources=items)


@admin_bp.route("/resources/<int:rid>/toggle", methods=["POST"])
@admin_required
def toggle_resource(rid: int):
    r = db.session.get(Resource, rid)
    if r:
        r.is_published = not r.is_published
        db.session.commit()
        flash("Resource visibility updated.", "success")
    return redirect(url_for("admin.resources"))


@admin_bp.route("/resources/<int:rid>/delete", methods=["POST"])
@admin_required
def delete_resource(rid: int):
    r = db.session.get(Resource, rid)
    if r:
        db.session.delete(r)
        db.session.commit()
        log_audit("admin.resource_deleted", "resource", rid, r.title)
        flash("Resource removed.", "info")
    return redirect(url_for("admin.resources"))


@admin_bp.route("/contacts")
@admin_required
def contacts():
    status_filter = request.args.get("status", "").strip()
    query = ContactMessage.query
    if status_filter in ("new", "in_review", "resolved"):
        query = query.filter_by(status=status_filter)
    items = query.order_by(ContactMessage.created_at.desc()).all()
    return render_template("admin/contacts.html", contacts=items, status_filter=status_filter)


@admin_bp.route("/contacts/<int:cid>/update", methods=["POST"])
@admin_required
def update_contact(cid: int):
    msg = db.session.get(ContactMessage, cid)
    if msg:
        new_status = request.form.get("status", msg.status)
        if new_status in ("new", "in_review", "resolved"):
            msg.status = new_status
        msg.admin_notes = (request.form.get("admin_notes") or "").strip() or None
        db.session.commit()
        log_audit("admin.contact_updated", "contact_message", cid, f"status={msg.status}")
        flash("Inquiry status updated.", "success")
    return redirect(url_for("admin.contacts"))


@admin_bp.route("/market", methods=["GET", "POST"])
@admin_required
def market():
    if request.method == "POST":
        commodity = (request.form.get("commodity") or "").strip()
        market_name = (request.form.get("market_name") or "").strip()
        state = (request.form.get("state") or "").strip()
        try:
            min_p = float(request.form.get("min_price") or 0)
            max_p = float(request.form.get("max_price") or 0)
            mod_p = float(request.form.get("modal_price") or 0)
        except ValueError:
            flash("Invalid numeric price values.", "danger")
            return redirect(url_for("admin.market"))

        if commodity and market_name and state and mod_p > 0:
            db.session.add(
                MarketPrice(
                    commodity=commodity,
                    variety=(request.form.get("variety") or "").strip() or None,
                    market_name=market_name,
                    district=(request.form.get("district") or "").strip() or None,
                    state=state,
                    min_price=min_p or mod_p,
                    max_price=max_p or mod_p,
                    modal_price=mod_p,
                    unit="₹/Quintal",
                    price_date=date.today(),
                    source="admin_manual",
                    is_demo=False,
                )
            )
            db.session.commit()
            log_audit("admin.market_price_added", "market_price", commodity, f"{market_name}: {mod_p}")
            flash("Mandi price entry added.", "success")
            return redirect(url_for("admin.market"))

    prices = MarketPrice.query.order_by(MarketPrice.price_date.desc(), MarketPrice.id.desc()).limit(50).all()
    return render_template("admin/market.html", prices=prices)


@admin_bp.route("/market/<int:pid>/delete", methods=["POST"])
@admin_required
def delete_market(pid: int):
    row = db.session.get(MarketPrice, pid)
    if row:
        db.session.delete(row)
        db.session.commit()
        flash("Market price row deleted.", "info")
    return redirect(url_for("admin.market"))


@admin_bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    if request.method == "POST":
        for key, value in request.form.items():
            if not key.startswith("setting_"):
                continue
            s_key = key[len("setting_") :]
            row = SystemSetting.query.filter_by(setting_key=s_key).first()
            if row:
                row.setting_value = value.strip()
                row.updated_by = current_user.id
        db.session.commit()
        log_audit("admin.settings_updated", "system_settings", "bulk", "Updated configuration keys")
        flash("System settings saved.", "success")
        return redirect(url_for("admin.settings"))

    rows = SystemSetting.query.order_by(SystemSetting.setting_group, SystemSetting.setting_key).all()
    return render_template("admin/settings.html", settings=rows)


@admin_bp.route("/audit-logs")
@admin_required
def audit_logs():
    page = request.args.get("page", 1, type=int)
    pagination = AuditLog.query.order_by(AuditLog.created_at.desc()).paginate(page=page, per_page=30, error_out=False)
    return render_template("admin/audit_logs.html", pagination=pagination, logs=pagination.items)


@admin_bp.route("/ml-status")
@admin_required
def ml_status():
    from flask import current_app

    return render_template(
        "admin/ml_status.html",
        disease=get_disease_model_status(),
        crop=get_crop_model_status(),
        assistant=get_assistant_status(),
        weather_key_set=bool(current_app.config.get("WEATHER_API_KEY")),
        market_key_set=bool(current_app.config.get("MARKET_API_KEY")),
        smtp_set=bool(current_app.config.get("MAIL_USERNAME") and current_app.config.get("MAIL_PASSWORD")),
    )
