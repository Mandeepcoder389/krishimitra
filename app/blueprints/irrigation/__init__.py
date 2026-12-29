from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.forms import IrrigationLogForm
from app.models import Crop, Farm, IrrigationLog
from app.services.weather_service import fetch_current_weather
from app.utils.decorators import active_required

irrigation_bp = Blueprint("irrigation", __name__, url_prefix="/irrigation")


@irrigation_bp.route("/", methods=["GET", "POST"])
@login_required
@active_required
def index():
    farms = Farm.query.filter_by(user_id=current_user.id).order_by(Farm.name).all()
    crops = Crop.query.filter_by(user_id=current_user.id).order_by(Crop.crop_name).all()

    form = IrrigationLogForm()
    form.farm_id.choices = [(f.id, f.name) for f in farms]
    form.crop_id.choices = [(0, "— Optional —")] + [(c.id, f"{c.crop_name} ({c.farm.name})") for c in crops]

    loc_q = current_user.district or current_user.state or "Kolkata, IN"
    weather_res = fetch_current_weather(loc_q, user_id=current_user.id)
    hint = weather_res.get("data", {}).get("irrigation_hint") if weather_res.get("status") == "ok" else None

    if form.validate_on_submit():
        farm = Farm.query.filter_by(id=form.farm_id.data, user_id=current_user.id).first()
        if not farm:
            abort(403)
        cid = form.crop_id.data if form.crop_id.data else None
        if cid and not Crop.query.filter_by(id=cid, user_id=current_user.id).first():
            abort(403)

        advisory_status = hint["action"] if hint else "Logged (No live weather)"
        weather_note = hint["reason"] if hint else "Configure WEATHER_API_KEY for weather-aware irrigation advice."

        log = IrrigationLog(
            user_id=current_user.id,
            farm_id=farm.id,
            crop_id=cid,
            irrigation_date=form.irrigation_date.data,
            duration_minutes=form.duration_minutes.data,
            water_volume_liters=form.water_volume_liters.data,
            method=form.method.data,
            soil_moisture_pct=form.soil_moisture_pct.data,
            advisory_status=advisory_status,
            weather_note=weather_note[:255],
            notes=(form.notes.data or "").strip() or None,
        )
        db.session.add(log)
        db.session.commit()
        flash("Irrigation session logged.", "success")
        return redirect(url_for("irrigation.index"))

    logs = IrrigationLog.query.filter_by(user_id=current_user.id).order_by(IrrigationLog.irrigation_date.desc(), IrrigationLog.id.desc()).limit(30).all()
    total_liters = sum(float(l.water_volume_liters or 0) for l in logs)
    total_minutes = sum(int(l.duration_minutes or 0) for l in logs)
    return render_template(
        "farmer/irrigation.html",
        form=form,
        logs=logs,
        has_farms=bool(farms),
        weather_res=weather_res,
        hint=hint,
        total_liters=total_liters,
        total_minutes=total_minutes,
    )


@irrigation_bp.route("/<int:log_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_log(log_id: int):
    log = IrrigationLog.query.filter_by(id=log_id, user_id=current_user.id).first_or_404()
    db.session.delete(log)
    db.session.commit()
    flash("Irrigation entry deleted.", "info")
    return redirect(url_for("irrigation.index"))
