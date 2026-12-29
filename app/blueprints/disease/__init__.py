import json
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models import Crop, DiseaseScan, Farm
from app.services.disease_service import analyze_plant_image, get_disease_model_status
from app.utils.decorators import active_required
from app.utils.security import save_private_image

disease_bp = Blueprint("disease", __name__, url_prefix="/disease")


@disease_bp.route("/")
@login_required
@active_required
def index():
    model_status = get_disease_model_status()
    farms = Farm.query.filter_by(user_id=current_user.id).order_by(Farm.name).all()
    crops = Crop.query.filter_by(user_id=current_user.id).order_by(Crop.crop_name).all()
    scans = (
        DiseaseScan.query.filter(DiseaseScan.user_id == current_user.id, DiseaseScan.plant_part != "Soil")
        .order_by(DiseaseScan.created_at.desc())
        .limit(20)
        .all()
    )

    parsed_scans = []
    for s in scans:
        stats = None
        if s.image_stats_json:
            try:
                stats = json.loads(s.image_stats_json)
            except ValueError:
                stats = None
        parsed_scans.append((s, stats))

    return render_template(
        "farmer/disease.html",
        model_status=model_status,
        farms=farms,
        crops=crops,
        scans=parsed_scans,
    )


@disease_bp.route("/scan", methods=["POST"])
@login_required
@active_required
@limiter.limit("20 per hour")
def scan():
    file = request.files.get("leaf_image")
    saved_name, err = save_private_image(file)
    if err:
        flash(err, "danger")
        return redirect(url_for("disease.index"))

    farm_id = request.form.get("farm_id", type=int) or None
    crop_id = request.form.get("crop_id", type=int) or None
    if farm_id and not Farm.query.filter_by(id=farm_id, user_id=current_user.id).first():
        farm_id = None
    if crop_id and not Crop.query.filter_by(id=crop_id, user_id=current_user.id).first():
        crop_id = None

    plant_part = (request.form.get("plant_part") or "Leaf").strip()[:50]
    farm_txt = (request.form.get("farm_name_text") or "").strip()[:80]
    crop_txt = (request.form.get("crop_name_text") or "").strip()[:80]
    raw_notes = (request.form.get("notes") or "").strip()[:850]
    prefix_parts = []
    if farm_txt:
        prefix_parts.append(f"Plot: {farm_txt}")
    if crop_txt:
        prefix_parts.append(f"Crop: {crop_txt}")
    notes = (". ".join(prefix_parts) + (". " if prefix_parts and raw_notes else "") + raw_notes) or None

    from app.utils.i18n import get_current_language
    image_path = Path(current_app.config["PRIVATE_UPLOAD_DIR"]) / saved_name
    result = analyze_plant_image(
        image_path,
        plant_part=plant_part,
        notes=notes or "",
        language=get_current_language(),
    )

    scan_row = DiseaseScan(
        user_id=current_user.id,
        farm_id=farm_id,
        crop_id=crop_id,
        image_filename=saved_name,
        plant_part=plant_part,
        status=result["status"],
        predicted_label=result.get("predicted_label"),
        confidence=result.get("confidence"),
        severity=result.get("severity"),
        symptoms=result.get("symptoms"),
        treatment_advice=result.get("treatment_advice"),
        prevention_advice=result.get("prevention_advice"),
        image_stats_json=json.dumps(result.get("image_stats")) if result.get("image_stats") else None,
        model_name=result.get("model_name"),
        notes=notes,
    )
    db.session.add(scan_row)
    db.session.commit()

    if result["status"] == "completed":
        suffix = f" ({result['confidence']}%)" if result.get("confidence") is not None else ""
        flash(f"Inspection complete: {result['predicted_label']}{suffix}.", "success")
    else:
        flash(
            "Photo saved securely with image clarity and colour balance summary.",
            "info",
        )
    return redirect(url_for("disease.index"))


@disease_bp.route("/uploads/<path:filename>")
@login_required
@active_required
def serve_upload(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        abort(400)
    scan_row = DiseaseScan.query.filter_by(image_filename=filename).first_or_404()
    if scan_row.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return send_from_directory(current_app.config["PRIVATE_UPLOAD_DIR"], filename)


@disease_bp.route("/<int:scan_id>/delete", methods=["POST"])
@login_required
@active_required
def delete_scan(scan_id: int):
    scan_row = DiseaseScan.query.filter_by(id=scan_id, user_id=current_user.id).first_or_404()
    file_path = Path(current_app.config["PRIVATE_UPLOAD_DIR"]) / scan_row.image_filename
    db.session.delete(scan_row)
    db.session.commit()
    file_path.unlink(missing_ok=True)
    flash("Scan record deleted.", "info")
    return redirect(url_for("disease.index"))
