import json

from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.forms import CropRecommendationForm
from app.models import CropRecommendation, Farm
from app.services.crop_service import get_crop_model_status, recommend_crop
from app.utils.decorators import active_required

recommendation_bp = Blueprint("recommendation", __name__, url_prefix="/recommendation")


@recommendation_bp.route("/", methods=["GET", "POST"])
@login_required
@active_required
def index():
    model_status = get_crop_model_status()
    farms = Farm.query.filter_by(user_id=current_user.id).order_by(Farm.name).all()
    form = CropRecommendationForm()
    form.farm_id.choices = [(0, "— Enter values manually —")] + [(f.id, f.name) for f in farms]

    latest_result = None
    if form.validate_on_submit():
        fid = form.farm_id.data if form.farm_id.data else None
        if fid and not Farm.query.filter_by(id=fid, user_id=current_user.id).first():
            fid = None

        from app.utils.i18n import get_current_language
        result = recommend_crop(
            float(form.nitrogen.data),
            float(form.phosphorus.data),
            float(form.potassium.data),
            float(form.temperature.data),
            float(form.humidity.data),
            float(form.ph.data),
            float(form.rainfall.data),
            season=form.season.data,
            language=get_current_language(),
        )
        latest_result = result

        rec = CropRecommendation(
            user_id=current_user.id,
            farm_id=fid,
            nitrogen=form.nitrogen.data,
            phosphorus=form.phosphorus.data,
            potassium=form.potassium.data,
            temperature=form.temperature.data,
            humidity=form.humidity.data,
            ph=form.ph.data,
            rainfall=form.rainfall.data,
            season=form.season.data,
            status=result["status"],
            recommended_crop=result.get("recommended_crop"),
            confidence=result.get("confidence"),
            alternatives_json=json.dumps(result.get("alternatives") or []),
            model_name=result.get("model_name"),
        )
        db.session.add(rec)
        db.session.commit()

        if result["status"] == "completed":
            suffix = f" ({result['confidence']}%)" if result.get("confidence") is not None else ""
            flash(f"Recommended crop: {result['recommended_crop']}{suffix}.", "success")
        else:
            flash("Soil inputs saved. Automated crop advisory is temporarily unavailable right now.", "info")

    history = (
        CropRecommendation.query.filter_by(user_id=current_user.id)
        .order_by(CropRecommendation.created_at.desc())
        .limit(15)
        .all()
    )
    farms_json = [
        {
            "id": f.id,
            "nitrogen": float(f.nitrogen) if f.nitrogen is not None else None,
            "phosphorus": float(f.phosphorus) if f.phosphorus is not None else None,
            "potassium": float(f.potassium) if f.potassium is not None else None,
            "soil_ph": float(f.soil_ph) if f.soil_ph is not None else None,
        }
        for f in farms
    ]
    return render_template(
        "farmer/recommendation.html",
        form=form,
        model_status=model_status,
        latest_result=latest_result,
        history=history,
        farms_json=farms_json,
    )
