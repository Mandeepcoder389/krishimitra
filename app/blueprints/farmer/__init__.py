import csv
from collections import defaultdict
from datetime import date, datetime
from io import StringIO

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, send_file, session, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from app.extensions import db
from app.forms import (
    CalendarEventForm,
    ChangePasswordForm,
    CropForm,
    ExpenseForm,
    FarmForm,
    HarvestForm,
    ProfileForm,
    TaskForm,
)
from app.models import (
    CalendarEvent,
    Crop,
    CropRecommendation,
    DiseaseScan,
    Expense,
    Farm,
    Harvest,
    IrrigationLog,
    Notification,
    Task,
)
from app.models.user import utcnow
from app.services.weather_service import fetch_current_weather
from app.utils.decorators import active_required
from app.utils.pdf_export import build_farm_report_pdf
from app.utils.security import log_audit, notify_user

farmer_bp = Blueprint("farmer", __name__)


def _user_farm_choices():
    return [(f.id, f.name) for f in Farm.query.filter_by(user_id=current_user.id).order_by(Farm.name).all()]


def _user_crop_choices():
    return [(0, "— None —")] + [
        (c.id, f"{c.crop_name} ({c.farm.name})")
        for c in Crop.query.filter_by(user_id=current_user.id).join(Farm).order_by(Crop.crop_name).all()
    ]


@farmer_bp.route("/dashboard")
@login_required
@active_required
def dashboard():
    uid = current_user.id
    farms = Farm.query.filter_by(user_id=uid).order_by(Farm.created_at.desc()).all()
    crops = Crop.query.filter_by(user_id=uid).order_by(Crop.created_at.desc()).all()
    total_acres = sum(float(f.area_acres or 0) for f in farms)
    active_crops = [c for c in crops if c.status == "growing"]

    total_expenses = float(db.session.query(func.coalesce(func.sum(Expense.amount), 0)).filter_by(user_id=uid).scalar() or 0)
    total_revenue = float(db.session.query(func.coalesce(func.sum(Harvest.total_revenue), 0)).filter_by(user_id=uid).scalar() or 0)

    pending_tasks = (
        Task.query.filter_by(user_id=uid)
        .filter(Task.status.in_(["pending", "in_progress"]))
        .order_by(Task.due_date.is_(None).asc(), Task.due_date.asc(), Task.id.desc())
        .limit(5)
        .all()
    )
    upcoming_events = (
        CalendarEvent.query.filter_by(user_id=uid)
        .filter(CalendarEvent.start_date >= date.today())
        .order_by(CalendarEvent.start_date.asc())
        .limit(5)
        .all()
    )
    recent_scans = DiseaseScan.query.filter_by(user_id=uid).order_by(DiseaseScan.created_at.desc()).limit(4).all()
    recent_recs = CropRecommendation.query.filter_by(user_id=uid).order_by(CropRecommendation.created_at.desc()).limit(4).all()

    location_q = current_user.district or current_user.state or "Kolkata, IN"
    weather_res = fetch_current_weather(location_q, user_id=uid)

    # Monthly expense vs revenue chart series
    exp_by_month = defaultdict(float)
    rev_by_month = defaultdict(float)
    for e in Expense.query.filter_by(user_id=uid).all():
        if e.expense_date:
            exp_by_month[e.expense_date.strftime("%Y-%m")] += float(e.amount or 0)
    for h in Harvest.query.filter_by(user_id=uid).all():
        if h.harvest_date:
            rev_by_month[h.harvest_date.strftime("%Y-%m")] += float(h.total_revenue or 0)
    months = sorted(set(exp_by_month.keys()) | set(rev_by_month.keys()))[-6:]
    chart_labels = [datetime.strptime(m, "%Y-%m").strftime("%b %Y") for m in months]
    chart_expenses = [round(exp_by_month[m], 2) for m in months]
    chart_revenue = [round(rev_by_month[m], 2) for m in months]

    exp_cat_rows = (
        db.session.query(Expense.category, func.sum(Expense.amount))
        .filter_by(user_id=uid)
        .group_by(Expense.category)
        .all()
    )
    cat_labels = [r[0].replace("_", " ").title() for r in exp_cat_rows]
    cat_values = [round(float(r[1] or 0), 2) for r in exp_cat_rows]

    return render_template(
        "farmer/dashboard.html",
        farms=farms,
        crops=crops,
        active_crops_count=len(active_crops),
        total_acres=total_acres,
        total_expenses=total_expenses,
        total_revenue=total_revenue,
        net_balance=total_revenue - total_expenses,
        pending_tasks=pending_tasks,
        upcoming_events=upcoming_events,
        recent_scans=recent_scans,
        recent_recs=recent_recs,
        weather_res=weather_res,
        chart_labels=chart_labels,
        chart_expenses=chart_expenses,
        chart_revenue=chart_revenue,
        cat_labels=cat_labels,
        cat_values=cat_values,
        scans_count=DiseaseScan.query.filter_by(user_id=uid).count(),
        irrigation_count=IrrigationLog.query.filter_by(user_id=uid).count(),
    )


# ---------------- FARMS ----------------
@farmer_bp.route("/farms", methods=["GET", "POST"])
@login_required
@active_required
def farms():
    form = FarmForm()
    if form.validate_on_submit():
        farm = Farm(
            user_id=current_user.id,
            name=form.name.data.strip(),
            location=(form.location.data or "").strip() or None,
            state=(form.state.data or "").strip() or current_user.state,
            district=(form.district.data or "").strip() or current_user.district,
            area_acres=form.area_acres.data,
            soil_type=form.soil_type.data or None,
            irrigation_type=form.irrigation_type.data or None,
            water_source=(form.water_source.data or "").strip() or None,
            soil_ph=form.soil_ph.data,
            nitrogen=form.nitrogen.data,
            phosphorus=form.phosphorus.data,
            potassium=form.potassium.data,
            notes=(form.notes.data or "").strip() or None,
        )
        db.session.add(farm)
        db.session.commit()
        flash(f"Farm '{farm.name}' added successfully.", "success")
        return redirect(url_for("farmer.farms"))

    items = Farm.query.filter_by(user_id=current_user.id).order_by(Farm.created_at.desc()).all()
    return render_template("farmer/farms.html", form=form, farms=items)


@farmer_bp.route("/farms/<int:farm_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_farm(farm_id: int):
    farm = Farm.query.filter_by(id=farm_id, user_id=current_user.id).first_or_404()
    db.session.delete(farm)
    db.session.commit()
    flash(f"Farm '{farm.name}' removed.", "info")
    return redirect(url_for("farmer.farms"))


# ---------------- CROPS ----------------
@farmer_bp.route("/crops", methods=["GET", "POST"])
@login_required
@active_required
def crops():
    form = CropForm()
    farm_choices = _user_farm_choices()
    form.farm_id.choices = farm_choices

    if form.validate_on_submit():
        farm = Farm.query.filter_by(id=form.farm_id.data, user_id=current_user.id).first()
        if not farm:
            abort(403)
        crop = Crop(
            user_id=current_user.id,
            farm_id=farm.id,
            crop_name=form.crop_name.data.strip(),
            variety=(form.variety.data or "").strip() or None,
            season=form.season.data,
            area_acres=form.area_acres.data,
            sowing_date=form.sowing_date.data,
            expected_harvest_date=form.expected_harvest_date.data,
            growth_stage=form.growth_stage.data,
            status=form.status.data,
            expected_yield_kg=form.expected_yield_kg.data,
            notes=(form.notes.data or "").strip() or None,
        )
        db.session.add(crop)
        db.session.commit()
        flash(f"Crop record '{crop.crop_name}' saved.", "success")
        return redirect(url_for("farmer.crops"))

    status_filter = request.args.get("status", "").strip()
    query = Crop.query.filter_by(user_id=current_user.id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    items = query.order_by(Crop.created_at.desc()).all()
    return render_template("farmer/crops.html", form=form, crops=items, has_farms=bool(farm_choices), status_filter=status_filter)


@farmer_bp.route("/crops/<int:crop_id>/status", methods=["POST"])
@login_required
@active_required
def update_crop_status(crop_id: int):
    crop = Crop.query.filter_by(id=crop_id, user_id=current_user.id).first_or_404()
    new_status = request.form.get("status", crop.status)
    new_stage = request.form.get("growth_stage", crop.growth_stage)
    if new_status in ("growing", "planned", "harvested", "failed"):
        crop.status = new_status
    if new_stage:
        crop.growth_stage = new_stage[:50]
    db.session.commit()
    flash(f"Updated '{crop.crop_name}'.", "success")
    return redirect(url_for("farmer.crops"))


@farmer_bp.route("/crops/<int:crop_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_crop(crop_id: int):
    crop = Crop.query.filter_by(id=crop_id, user_id=current_user.id).first_or_404()
    db.session.delete(crop)
    db.session.commit()
    flash("Crop record deleted.", "info")
    return redirect(url_for("farmer.crops"))


# ---------------- CALENDAR ----------------
@farmer_bp.route("/calendar", methods=["GET", "POST"])
@login_required
@active_required
def calendar():
    form = CalendarEventForm()
    form.farm_id.choices = [(0, "— All / General —")] + _user_farm_choices()

    if form.validate_on_submit():
        fid = form.farm_id.data if form.farm_id.data else None
        if fid and not Farm.query.filter_by(id=fid, user_id=current_user.id).first():
            abort(403)
        ev = CalendarEvent(
            user_id=current_user.id,
            farm_id=fid,
            title=form.title.data.strip(),
            event_type=form.event_type.data,
            start_date=form.start_date.data,
            end_date=form.end_date.data,
            notes=(form.notes.data or "").strip() or None,
        )
        db.session.add(ev)
        db.session.commit()
        flash("Farming calendar event added.", "success")
        return redirect(url_for("farmer.calendar"))

    events = CalendarEvent.query.filter_by(user_id=current_user.id).order_by(CalendarEvent.start_date.asc()).all()
    tasks = Task.query.filter_by(user_id=current_user.id).filter(Task.due_date.isnot(None)).all()
    return render_template("farmer/calendar.html", form=form, events=events, tasks=tasks)


@farmer_bp.route("/calendar/<int:event_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_event(event_id: int):
    ev = CalendarEvent.query.filter_by(id=event_id, user_id=current_user.id).first_or_404()
    db.session.delete(ev)
    db.session.commit()
    flash("Calendar event removed.", "info")
    return redirect(url_for("farmer.calendar"))


# ---------------- TASKS ----------------
@farmer_bp.route("/tasks", methods=["GET", "POST"])
@login_required
@active_required
def tasks():
    form = TaskForm()
    form.farm_id.choices = [(0, "— None —")] + _user_farm_choices()
    form.crop_id.choices = _user_crop_choices()

    if form.validate_on_submit():
        fid = form.farm_id.data if form.farm_id.data else None
        cid = form.crop_id.data if form.crop_id.data else None
        if fid and not Farm.query.filter_by(id=fid, user_id=current_user.id).first():
            abort(403)
        if cid and not Crop.query.filter_by(id=cid, user_id=current_user.id).first():
            abort(403)

        tk = Task(
            user_id=current_user.id,
            farm_id=fid,
            crop_id=cid,
            title=form.title.data.strip(),
            category=form.category.data,
            priority=form.priority.data,
            due_date=form.due_date.data,
            status=form.status.data,
            description=(form.description.data or "").strip() or None,
            completed_at=utcnow() if form.status.data == "completed" else None,
        )
        db.session.add(tk)
        db.session.commit()
        flash("Task added to your schedule.", "success")
        return redirect(url_for("farmer.tasks"))

    status_filter = request.args.get("status", "").strip()
    query = Task.query.filter_by(user_id=current_user.id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    items = query.order_by(Task.due_date.is_(None).asc(), Task.due_date.asc(), Task.id.desc()).all()
    return render_template("farmer/tasks.html", form=form, tasks=items, status_filter=status_filter)


@farmer_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
@active_required
def toggle_task(task_id: int):
    tk = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    if tk.status == "completed":
        tk.status = "pending"
        tk.completed_at = None
    else:
        tk.status = "completed"
        tk.completed_at = utcnow()
    db.session.commit()
    return redirect(url_for("farmer.tasks"))


@farmer_bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_task(task_id: int):
    tk = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    db.session.delete(tk)
    db.session.commit()
    flash("Task deleted.", "info")
    return redirect(url_for("farmer.tasks"))


# ---------------- EXPENSES ----------------
@farmer_bp.route("/expenses", methods=["GET", "POST"])
@login_required
@active_required
def expenses():
    form = ExpenseForm()
    form.farm_id.choices = [(0, "— General —")] + _user_farm_choices()
    form.crop_id.choices = _user_crop_choices()

    if form.validate_on_submit():
        fid = form.farm_id.data if form.farm_id.data else None
        cid = form.crop_id.data if form.crop_id.data else None
        if fid and not Farm.query.filter_by(id=fid, user_id=current_user.id).first():
            abort(403)
        if cid and not Crop.query.filter_by(id=cid, user_id=current_user.id).first():
            abort(403)

        exp = Expense(
            user_id=current_user.id,
            farm_id=fid,
            crop_id=cid,
            title=form.title.data.strip(),
            category=form.category.data,
            amount=form.amount.data,
            expense_date=form.expense_date.data,
            payment_method=form.payment_method.data,
            vendor=(form.vendor.data or "").strip() or None,
            notes=(form.notes.data or "").strip() or None,
        )
        db.session.add(exp)
        db.session.commit()
        flash("Expense recorded.", "success")
        return redirect(url_for("farmer.expenses"))

    items = Expense.query.filter_by(user_id=current_user.id).order_by(Expense.expense_date.desc(), Expense.id.desc()).all()
    total = sum(float(e.amount or 0) for e in items)
    by_cat = defaultdict(float)
    for e in items:
        by_cat[e.category.replace("_", " ").title()] += float(e.amount or 0)

    return render_template(
        "farmer/expenses.html",
        form=form,
        expenses=items,
        total=total,
        cat_labels=list(by_cat.keys()),
        cat_values=[round(v, 2) for v in by_cat.values()],
    )


@farmer_bp.route("/expenses/<int:expense_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_expense(expense_id: int):
    exp = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first_or_404()
    db.session.delete(exp)
    db.session.commit()
    flash("Expense entry deleted.", "info")
    return redirect(url_for("farmer.expenses"))


# ---------------- HARVESTS ----------------
@farmer_bp.route("/harvests", methods=["GET", "POST"])
@login_required
@active_required
def harvests():
    form = HarvestForm()
    farm_choices = _user_farm_choices()
    form.farm_id.choices = farm_choices
    form.crop_id.choices = _user_crop_choices()

    if form.validate_on_submit():
        farm = Farm.query.filter_by(id=form.farm_id.data, user_id=current_user.id).first()
        if not farm:
            abort(403)
        cid = form.crop_id.data if form.crop_id.data else None
        if cid and not Crop.query.filter_by(id=cid, user_id=current_user.id).first():
            abort(403)

        qty = float(form.quantity_kg.data or 0)
        rate = float(form.market_price_per_kg.data or 0)
        harv = Harvest(
            user_id=current_user.id,
            farm_id=farm.id,
            crop_id=cid,
            crop_name=form.crop_name.data.strip(),
            harvest_date=form.harvest_date.data,
            quantity_kg=qty,
            quality_grade=form.quality_grade.data,
            market_price_per_kg=rate,
            total_revenue=round(qty * rate, 2),
            buyer_name=(form.buyer_name.data or "").strip() or None,
            storage_location=(form.storage_location.data or "").strip() or None,
            notes=(form.notes.data or "").strip() or None,
        )
        db.session.add(harv)
        db.session.commit()
        flash("Harvest record added.", "success")
        return redirect(url_for("farmer.harvests"))

    items = Harvest.query.filter_by(user_id=current_user.id).order_by(Harvest.harvest_date.desc(), Harvest.id.desc()).all()
    total_qty = sum(float(h.quantity_kg or 0) for h in items)
    total_rev = sum(float(h.total_revenue or 0) for h in items)
    return render_template(
        "farmer/harvests.html",
        form=form,
        harvests=items,
        has_farms=bool(farm_choices),
        total_qty=total_qty,
        total_rev=total_rev,
    )


@farmer_bp.route("/harvests/<int:harvest_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_harvest(harvest_id: int):
    h = Harvest.query.filter_by(id=harvest_id, user_id=current_user.id).first_or_404()
    db.session.delete(h)
    db.session.commit()
    flash("Harvest record deleted.", "info")
    return redirect(url_for("farmer.harvests"))


# ---------------- NOTIFICATIONS ----------------
@farmer_bp.route("/notifications")
@login_required
@active_required
def notifications():
    items = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(100).all()
    return render_template("farmer/notifications.html", notifications=items)


@farmer_bp.route("/notifications/mark-all-read", methods=["POST"])
@login_required
@active_required
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("farmer.notifications"))


# ---------------- PROFILE ----------------
@farmer_bp.route("/profile", methods=["GET", "POST"])
@login_required
@active_required
def profile():
    profile_form = ProfileForm(obj=current_user)
    pw_form = ChangePasswordForm()

    if request.form.get("action") == "update_profile" and profile_form.validate_on_submit():
        mobile = (profile_form.mobile.data or "").strip() or None
        if mobile and mobile != current_user.mobile:
            if User.query.filter(User.mobile == mobile, User.id != current_user.id).first():
                profile_form.mobile.errors.append("That mobile number is already linked to another account.")
                return render_template("farmer/profile.html", profile_form=profile_form, pw_form=pw_form)

        current_user.full_name = profile_form.full_name.data.strip()
        current_user.mobile = mobile
        current_user.state = (profile_form.state.data or "").strip() or None
        current_user.district = (profile_form.district.data or "").strip() or None
        current_user.village = (profile_form.village.data or "").strip() or None
        current_user.preferred_language = profile_form.preferred_language.data
        current_user.theme_preference = profile_form.theme_preference.data
        session["lang"] = current_user.preferred_language
        db.session.commit()
        flash("Profile preferences saved.", "success")
        return redirect(url_for("farmer.profile"))

    if request.form.get("action") == "change_password" and pw_form.validate_on_submit():
        if not current_user.check_password(pw_form.current_password.data):
            pw_form.current_password.errors.append("Current password is incorrect.")
        else:
            current_user.set_password(pw_form.new_password.data)
            db.session.commit()
            log_audit("auth.password_changed", "user", current_user.id, "Changed via profile")
            notify_user(current_user.id, "Password Updated", "Your account password was changed successfully.", level="info", category="security")
            flash("Password updated successfully.", "success")
            return redirect(url_for("farmer.profile"))

    return render_template("farmer/profile.html", profile_form=profile_form, pw_form=pw_form)


# ---------------- REPORTS & EXPORTS ----------------
@farmer_bp.route("/reports")
@login_required
@active_required
def reports():
    uid = current_user.id
    counts = {
        "farms": Farm.query.filter_by(user_id=uid).count(),
        "crops": Crop.query.filter_by(user_id=uid).count(),
        "expenses": Expense.query.filter_by(user_id=uid).count(),
        "harvests": Harvest.query.filter_by(user_id=uid).count(),
        "tasks": Task.query.filter_by(user_id=uid).count(),
        "irrigation": IrrigationLog.query.filter_by(user_id=uid).count(),
    }
    return render_template("farmer/reports.html", counts=counts)


@farmer_bp.route("/reports/pdf")
@login_required
@active_required
def download_pdf_report():
    uid = current_user.id
    farms_list = Farm.query.filter_by(user_id=uid).order_by(Farm.name).all()
    crops_list = Crop.query.filter_by(user_id=uid).order_by(Crop.created_at.desc()).all()
    expenses_list = Expense.query.filter_by(user_id=uid).order_by(Expense.expense_date.desc()).all()
    harvests_list = Harvest.query.filter_by(user_id=uid).order_by(Harvest.harvest_date.desc()).all()
    tasks_list = Task.query.filter_by(user_id=uid).order_by(Task.due_date.is_(None).asc(), Task.due_date.asc()).all()

    pdf_io = build_farm_report_pdf(current_user, farms_list, crops_list, expenses_list, harvests_list, tasks_list)
    filename = f"krishimitra-report-{date.today().isoformat()}.pdf"
    return send_file(pdf_io, mimetype="application/pdf", as_attachment=True, download_name=filename)


@farmer_bp.route("/reports/csv/<dataset>")
@login_required
@active_required
def download_csv(dataset: str):
    uid = current_user.id
    output = StringIO()
    writer = csv.writer(output)

    if dataset == "farms":
        writer.writerow(["ID", "Name", "State", "District", "Area (acres)", "Soil Type", "Irrigation", "Soil pH", "N", "P", "K"])
        for f in Farm.query.filter_by(user_id=uid).all():
            writer.writerow([f.id, f.name, f.state, f.district, f.area_acres, f.soil_type, f.irrigation_type, f.soil_ph, f.nitrogen, f.phosphorus, f.potassium])
    elif dataset == "crops":
        writer.writerow(["ID", "Farm", "Crop", "Variety", "Season", "Area (acres)", "Sowing Date", "Harvest Date", "Stage", "Status"])
        for c in Crop.query.filter_by(user_id=uid).all():
            writer.writerow([c.id, c.farm.name if c.farm else "", c.crop_name, c.variety, c.season, c.area_acres, c.sowing_date, c.expected_harvest_date, c.growth_stage, c.status])
    elif dataset == "expenses":
        writer.writerow(["ID", "Date", "Title", "Category", "Amount (INR)", "Payment Method", "Vendor"])
        for e in Expense.query.filter_by(user_id=uid).order_by(Expense.expense_date.desc()).all():
            writer.writerow([e.id, e.expense_date, e.title, e.category, e.amount, e.payment_method, e.vendor])
    elif dataset == "harvests":
        writer.writerow(["ID", "Date", "Crop", "Quantity (kg)", "Grade", "Rate/kg (INR)", "Total Revenue (INR)", "Buyer"])
        for h in Harvest.query.filter_by(user_id=uid).order_by(Harvest.harvest_date.desc()).all():
            writer.writerow([h.id, h.harvest_date, h.crop_name, h.quantity_kg, h.quality_grade, h.market_price_per_kg, h.total_revenue, h.buyer_name])
    elif dataset == "tasks":
        writer.writerow(["ID", "Title", "Category", "Priority", "Due Date", "Status"])
        for t in Task.query.filter_by(user_id=uid).all():
            writer.writerow([t.id, t.title, t.category, t.priority, t.due_date, t.status])
    else:
        abort(404)

    filename = f"krishimitra-{dataset}-{date.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
