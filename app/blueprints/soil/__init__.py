import json
from pathlib import Path

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models import DiseaseScan
from app.services.soil_service import analyze_soil_image
from app.utils.decorators import active_required
from app.utils.i18n import get_current_language
from app.utils.security import save_private_image

soil_bp = Blueprint("soil", __name__, url_prefix="/soil")


@soil_bp.route("/")
@login_required
@active_required
def index():
    scans = (
        DiseaseScan.query.filter_by(user_id=current_user.id, plant_part="Soil")
        .order_by(DiseaseScan.created_at.desc())
        .limit(15)
        .all()
    )
    parsed = []
    for s in scans:
        data = None
        if s.image_stats_json:
            try:
                data = json.loads(s.image_stats_json)
            except ValueError:
                data = None
        parsed.append((s, data))
    ready = bool(current_app.config.get("GEMINI_API_KEY", "").strip())
    return render_template("farmer/soil.html", scans=parsed, ready=ready)


@soil_bp.route("/analyze", methods=["POST"])
@login_required
@active_required
@limiter.limit("25 per hour")
def analyze():
    file = request.files.get("soil_image")
    saved_name, err = save_private_image(file)
    if err:
        flash(err, "danger")
        return redirect(url_for("soil.index"))

    plot_name = (request.form.get("plot_name") or "").strip()[:120]
    notes = (request.form.get("notes") or "").strip()[:800]
    combined_notes = f"Plot: {plot_name}. {notes}".strip() if plot_name else (notes or None)

    image_path = Path(current_app.config["PRIVATE_UPLOAD_DIR"]) / saved_name
    result = analyze_soil_image(
        image_path,
        plot_name=plot_name,
        notes=notes,
        language=get_current_language(),
    )

    row = DiseaseScan(
        user_id=current_user.id,
        image_filename=saved_name,
        plant_part="Soil",
        status=result["status"],
        predicted_label=result.get("soil_type"),
        severity=result.get("moisture_level"),
        symptoms=result.get("nutrient_cues"),
        treatment_advice=result.get("summary"),
        prevention_advice=result.get("texture"),
        image_stats_json=json.dumps(result, ensure_ascii=False),
        model_name="KrishiMitra Soil Analyzer" if result["status"] == "completed" else None,
        notes=combined_notes,
    )
    db.session.add(row)
    db.session.commit()

    if result["status"] == "completed":
        flash(f"Soil inspection complete: {result['soil_type']}.", "success")
    else:
        flash(result.get("message") or "Soil photo saved.", "warning")
    return redirect(url_for("soil.index"))


@soil_bp.route("/<int:scan_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_scan(scan_id: int):
    row = DiseaseScan.query.filter_by(id=scan_id, user_id=current_user.id, plant_part="Soil").first_or_404()
    fp = Path(current_app.config["PRIVATE_UPLOAD_DIR"]) / row.image_filename
    db.session.delete(row)
    db.session.commit()
    fp.unlink(missing_ok=True)
    flash("Soil inspection removed.", "info")
    return redirect(url_for("soil.index"))
