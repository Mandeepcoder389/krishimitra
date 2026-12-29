from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db, limiter
from app.models import AssistantMessage, Crop, Farm
from app.services.assistant_service import ask_assistant, get_assistant_status, synthesize_speech
from app.utils.decorators import active_required

assistant_bp = Blueprint("assistant", __name__, url_prefix="/assistant")


def _build_farmer_context() -> str:
    farms = Farm.query.filter_by(user_id=current_user.id).all()
    crops = Crop.query.filter_by(user_id=current_user.id, status="growing").all()
    farm_str = ", ".join(f"{f.name} ({float(f.area_acres):.1f} ac, {f.soil_type or 'soil unset'})" for f in farms[:4])
    crop_str = ", ".join(f"{c.crop_name} ({c.growth_stage})" for c in crops[:6])
    return f"Farmer: {current_user.full_name}, Location: {current_user.location_label}. Farms: {farm_str or 'None'}. Active crops: {crop_str or 'None'}."


@assistant_bp.route("/")
@login_required
@active_required
def index():
    status = get_assistant_status()
    messages = (
        AssistantMessage.query.filter_by(user_id=current_user.id)
        .order_by(AssistantMessage.created_at.asc())
        .limit(60)
        .all()
    )
    return render_template("farmer/assistant.html", status=status, messages=messages)


@assistant_bp.route("/chat", methods=["POST"])
@login_required
@active_required
@limiter.limit("30 per hour")
def chat():
    from app.utils.i18n import get_current_language
    payload = request.get_json(silent=True) or {}
    text = (payload.get("message") or "").strip()
    language = (payload.get("language") or get_current_language() or "en").strip()
    input_mode = "voice" if payload.get("input_mode") == "voice" else "text"

    if not text:
        return jsonify({"status": "error", "message": "Please type or speak a question first."}), 400
    if language not in ("en", "bn", "hi"):
        language = "en"

    history_rows = (
        AssistantMessage.query.filter_by(user_id=current_user.id)
        .order_by(AssistantMessage.created_at.desc())
        .limit(6)
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in reversed(history_rows)]

    user_msg = AssistantMessage(
        user_id=current_user.id,
        role="user",
        language=language,
        content=text,
        input_mode=input_mode,
        provider="user",
    )
    db.session.add(user_msg)
    db.session.commit()

    result = ask_assistant(text, language=language, farm_context=_build_farmer_context(), history=history)
    if result["status"] != "ok":
        return jsonify(result), 503 if result["status"] == "api_unavailable" else 502

    bot_msg = AssistantMessage(
        user_id=current_user.id,
        role="assistant",
        language=language,
        content=result["reply"],
        input_mode="text",
        provider=result["provider"],
    )
    db.session.add(bot_msg)
    db.session.commit()

    return jsonify({"status": "ok", "reply": result["reply"], "message_id": bot_msg.id})


@assistant_bp.route("/tts", methods=["POST"])
@login_required
@active_required
@limiter.limit("20 per hour")
def tts():
    payload = request.get_json(silent=True) or {}
    text = (payload.get("text") or "").strip()
    language = (payload.get("language") or current_user.preferred_language or "en").strip()
    return jsonify(synthesize_speech(text, language=language))


@assistant_bp.route("/clear", methods=["POST"])
@login_required
@active_required
def clear_history():
    AssistantMessage.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash("Conversation history cleared.", "info")
    return redirect(url_for("assistant.index"))
