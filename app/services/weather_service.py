"""Real Weather Service via OpenWeatherMap API.

Never fabricates live weather values. Clearly surfaces setup instructions
or upstream API errors when WEATHER_API_KEY is missing or rejected.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone

import requests
from flask import current_app

from app.extensions import db
from app.models import WeatherSnapshot

OWM_BASE = "https://api.openweathermap.org/data/2.5"


def fetch_current_weather(location: str, user_id: int | None = None, fallback_location: str | None = "Kolkata, IN") -> dict:
    api_key = current_app.config.get("WEATHER_API_KEY", "").strip()
    query = (location or "Kolkata, IN").strip()

    if not api_key:
        return {
            "status": "api_unavailable",
            "message": "Live weather is temporarily unavailable right now.",
            "setup_instructions": None,
            "data": None,
        }

    candidates = [query]
    if "," not in query:
        candidates.append(f"{query}, IN")
    if fallback_location and fallback_location not in candidates:
        candidates.append(fallback_location)

    try:
        resp = None
        resolved_query = query
        for cand in candidates:
            resp = requests.get(
                f"{OWM_BASE}/weather",
                params={"q": cand, "appid": api_key, "units": "metric"},
                timeout=10,
            )
            if resp.status_code == 404:
                continue
            resolved_query = cand
            break
        query = resolved_query
        if resp.status_code == 401:
            return {
                "status": "api_error",
                "message": "Unable to authenticate live weather service.",
                "data": None,
            }
        if resp.status_code == 404:
            return {
                "status": "not_found",
                "message": f"Location '{location}' was not found. Try a nearby city like 'Kolkata, IN'.",
                "data": None,
            }
        resp.raise_for_status()
        payload = resp.json()

        main = payload.get("main", {})
        weather = (payload.get("weather") or [{}])[0]
        wind = payload.get("wind", {})
        rain = payload.get("rain", {})
        rain_1h = float(rain.get("1h") or rain.get("3h") or 0.0)

        data = {
            "city": payload.get("name") or query,
            "country": payload.get("sys", {}).get("country", ""),
            "temperature_c": round(float(main.get("temp", 0)), 1),
            "feels_like_c": round(float(main.get("feels_like", 0)), 1),
            "humidity": int(main.get("humidity", 0)),
            "pressure": int(main.get("pressure", 0)),
            "wind_speed": round(float(wind.get("speed", 0)) * 3.6, 1),  # m/s -> km/h
            "rainfall_mm": round(rain_1h, 1),
            "clouds": int(payload.get("clouds", {}).get("all", 0)),
            "condition_main": weather.get("main", ""),
            "condition_desc": (weather.get("description") or "").title(),
            "icon_code": weather.get("icon", "01d"),
            "fetched_at": datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC"),
        }
        data["irrigation_hint"] = _derive_irrigation_hint(data)

        try:
            snap = WeatherSnapshot(
                user_id=user_id,
                location_query=query,
                city=data["city"],
                country=data["country"],
                temperature_c=data["temperature_c"],
                feels_like_c=data["feels_like_c"],
                humidity=data["humidity"],
                wind_speed=data["wind_speed"],
                rainfall_mm=data["rainfall_mm"],
                condition_main=data["condition_main"],
                condition_desc=data["condition_desc"],
                icon_code=data["icon_code"],
                raw_json=json.dumps(payload),
            )
            db.session.add(snap)
            db.session.commit()
        except Exception:
            db.session.rollback()

        return {"status": "ok", "data": data, "message": None}
    except requests.Timeout:
        return {
            "status": "api_error",
            "message": "Weather service took too long to respond. Please try refreshing in a moment.",
            "data": None,
        }
    except requests.RequestException:
        return {
            "status": "api_error",
            "message": "Live weather is temporarily unreachable. Please check your connection and retry.",
            "data": None,
        }


def fetch_forecast(location: str) -> dict:
    api_key = current_app.config.get("WEATHER_API_KEY", "").strip()
    query = (location or "Kolkata, IN").strip()
    if not api_key:
        return {"status": "api_unavailable", "days": [], "message": "WEATHER_API_KEY is not configured."}

    try:
        resp = requests.get(
            f"{OWM_BASE}/forecast",
            params={"q": query, "appid": api_key, "units": "metric"},
            timeout=10,
        )
        if resp.status_code != 200:
            return {"status": "api_error", "days": [], "message": f"Forecast request returned HTTP {resp.status_code}."}

        payload = resp.json()
        grouped = defaultdict(list)
        for item in payload.get("list", []):
            dt_txt = item.get("dt_txt", "")
            day = dt_txt.split(" ")[0] if dt_txt else ""
            if day:
                grouped[day].append(item)

        days = []
        for day, entries in sorted(grouped.items())[:5]:
            temps = [float(e["main"]["temp"]) for e in entries if "main" in e]
            hums = [int(e["main"]["humidity"]) for e in entries if "main" in e]
            rain = sum(float((e.get("rain") or {}).get("3h", 0.0)) for e in entries)
            mid = entries[len(entries) // 2]
            w = (mid.get("weather") or [{}])[0]
            days.append(
                {
                    "date": day,
                    "label": datetime.strptime(day, "%Y-%m-%d").strftime("%a, %d %b"),
                    "temp_min": round(min(temps), 1) if temps else 0,
                    "temp_max": round(max(temps), 1) if temps else 0,
                    "humidity": round(sum(hums) / max(len(hums), 1)),
                    "rainfall_mm": round(rain, 1),
                    "condition": (w.get("description") or "").title(),
                    "icon_code": w.get("icon", "02d"),
                }
            )
        return {"status": "ok", "days": days, "message": None}
    except requests.RequestException as exc:
        return {"status": "api_error", "days": [], "message": str(exc)}


def _derive_irrigation_hint(data: dict) -> dict:
    rain = float(data.get("rainfall_mm") or 0)
    temp = float(data.get("temperature_c") or 0)
    hum = int(data.get("humidity") or 0)
    if rain >= 5.0:
        return {"action": "Pause", "level": "info", "reason": f"Active rainfall ({rain} mm) detected. Hold irrigation to prevent waterlogging."}
    if temp >= 35 and hum < 45:
        return {"action": "Irrigate Early", "level": "warning", "reason": "High heat and low humidity increase evapotranspiration. Prefer early-morning drip cycles."}
    if hum >= 82:
        return {"action": "Light / Monitor", "level": "info", "reason": "High humidity slows evaporation and raises fungal risk. Avoid evening overhead watering."}
    return {"action": "Normal Schedule", "level": "success", "reason": "Conditions are moderate. Follow crop-stage root-zone moisture checks."}
