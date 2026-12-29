"""Crop Recommendation Service (Fast IPv4 Advisory)."""
from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import joblib
import numpy as np
from flask import current_app

from app.services.http_client import gemini_generate

_LOCK = threading.Lock()
_MODEL = None
_META: dict = {}
_LOADED_FROM: str | None = None
_MODEL_ERROR: str | None = None


def get_crop_model_status() -> dict:
    model_path = Path(current_app.config["CROP_MODEL_PATH"])
    meta_path = Path(current_app.config["CROP_META_PATH"])
    local_ready = model_path.exists() and _MODEL_ERROR is None
    ai_ready = bool(current_app.config.get("GEMINI_API_KEY", "").strip())
    return {
        "available": local_ready or ai_ready,
        "local_ready": local_ready,
        "ai_ready": ai_ready,
        "model_exists": model_path.exists(),
        "meta_exists": meta_path.exists(),
        "model_path": str(model_path),
        "loaded_in_memory": _MODEL is not None,
        "metrics": _META.get("metrics") if _META else None,
        "error": _MODEL_ERROR,
        "setup_command": "python ml/crop_recommendation/train.py --data datasets/Crop_recommendation.csv",
    }


def _load_model_once():
    global _MODEL, _META, _LOADED_FROM, _MODEL_ERROR
    model_path = Path(current_app.config["CROP_MODEL_PATH"])
    meta_path = Path(current_app.config["CROP_META_PATH"])

    if not model_path.exists():
        return None, {}, "Local crop recommender not installed."

    with _LOCK:
        if _MODEL is not None and _LOADED_FROM == str(model_path):
            return _MODEL, _META, None
        try:
            _MODEL = joblib.load(str(model_path))
            _META = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
            _LOADED_FROM = str(model_path)
            _MODEL_ERROR = None
            return _MODEL, _META, None
        except Exception as exc:
            _MODEL_ERROR = str(exc)
            return None, {}, f"Failed to load crop recommender: {exc}"


def _recommend_with_fast_ai(nitrogen, phosphorus, potassium, temperature, humidity, ph, rainfall, season="Kharif", language="en") -> dict | None:
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
    lang_rule = {
        "en": "English (clear, concise language)",
        "bn": "Bengali script (বাংলা) strictly for recommended_crop, reason, and alternatives",
        "hi": "Hindi Devanagari script (हिन्दी) strictly for recommended_crop, reason, and alternatives",
    }.get(language, "English")

    try:
        prompt = (
            f"As an experienced Indian agronomy advisor, recommend the most suitable crop for these soil and weather readings: "
            f"N={nitrogen}, P={phosphorus}, K={potassium}, Temperature={temperature}C, Humidity={humidity}%, "
            f"Soil pH={ph}, Rainfall={rainfall}mm, Season={season}. "
            f"LANGUAGE REQUIREMENT: Respond strictly in {lang_rule}. "
            f"Respond ONLY with valid raw JSON (no markdown fences):\n"
            '{"recommended_crop": "Primary crop name", '
            '"reason": "Concise 1-2 sentence agronomic rationale", '
            '"alternatives": ["Alt Crop 1", "Alt Crop 2", "Alt Crop 3"]}'
        )
        raw = gemini_generate(
            api_key=api_key,
            parts=[{"text": prompt}],
            model=model_name,
            temperature=0.25,
            max_output_tokens=350,
            timeout=15,
        )
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]
        parsed = json.loads(raw)
        alts = [{"crop": str(a), "confidence": None} for a in (parsed.get("alternatives") or [])[:3]]
        return {
            "status": "completed",
            "recommended_crop": str(parsed.get("recommended_crop") or "").title()[:95],
            "confidence": None,
            "alternatives": alts,
            "rationale": str(parsed.get("reason") or "").strip(),
            "model_name": "KrishiMitra Agronomy",
            "message": "Recommendation generated from your soil and climate readings.",
            "setup_instructions": None,
        }
    except Exception as exc:
        current_app.logger.warning("Fast crop advisory failed: %s", exc)
        return None


def recommend_crop(nitrogen: float, phosphorus: float, potassium: float, temperature: float, humidity: float, ph: float, rainfall: float, season: str = "Kharif", language: str = "en") -> dict:
    model, meta, _ = _load_model_once()
    if model is not None:
        features = np.array([[nitrogen, phosphorus, potassium, temperature, humidity, ph, rainfall]], dtype=float)
        pred_crop = str(model.predict(features)[0])
        alternatives = []
        confidence = None

        if hasattr(model, "predict_proba"):
            probs = model.predict_proba(features)[0]
            classes = [str(c) for c in model.classes_]
            order = np.argsort(probs)[::-1]
            confidence = round(float(probs[order[0]]) * 100.0, 2)
            for idx in order[1:4]:
                pct = round(float(probs[idx]) * 100.0, 2)
                if pct >= 1.0:
                    alternatives.append({"crop": classes[idx].title(), "confidence": pct})

        return {
            "status": "completed",
            "recommended_crop": pred_crop.title(),
            "confidence": confidence,
            "alternatives": alternatives,
            "rationale": None,
            "model_name": "KrishiMitra Advisory",
            "message": "Crop match calculated from your soil and climate readings.",
            "setup_instructions": None,
        }

    ai_res = _recommend_with_fast_ai(nitrogen, phosphorus, potassium, temperature, humidity, ph, rainfall, season=season, language=language)
    if ai_res is not None:
        return ai_res

    return {
        "status": "model_unavailable",
        "recommended_crop": None,
        "confidence": None,
        "alternatives": [],
        "rationale": None,
        "model_name": None,
        "message": "Soil inputs saved. Automated crop advisory is temporarily unavailable right now.",
        "setup_instructions": None,
    }
