from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from app.models import WeatherSnapshot
from app.services.weather_service import fetch_current_weather, fetch_forecast
from app.utils.decorators import active_required

weather_bp = Blueprint("weather", __name__, url_prefix="/weather")


@weather_bp.route("/")
@login_required
@active_required
def index():
    default_loc = current_user.district or current_user.state or "Kolkata, IN"
    query = request.args.get("location", default_loc).strip() or default_loc
    current_res = fetch_current_weather(query, user_id=current_user.id)
    forecast_query = current_res["data"]["city"] + (f", {current_res['data']['country']}" if current_res["data"].get("country") else "") if current_res["status"] == "ok" else query
    forecast_res = fetch_forecast(forecast_query) if current_res["status"] == "ok" else {"status": current_res["status"], "days": []}
    recent = (
        WeatherSnapshot.query.filter_by(user_id=current_user.id)
        .order_by(WeatherSnapshot.fetched_at.desc())
        .limit(8)
        .all()
    )
    return render_template(
        "farmer/weather.html",
        location_query=query,
        current_res=current_res,
        forecast_res=forecast_res,
        recent_snapshots=recent,
    )


@weather_bp.route("/api/current")
@login_required
def api_current():
    query = request.args.get("location", current_user.district or "Kolkata, IN").strip()
    return jsonify(fetch_current_weather(query, user_id=current_user.id))


@weather_bp.route("/api/forecast")
@login_required
def api_forecast():
    query = request.args.get("location", current_user.district or "Kolkata, IN").strip()
    return jsonify(fetch_forecast(query))
