"""Plant Disease Detection Service (Fast IPv4 Vision + Medicine Recommendations).

Priority order:
1. Locally trained Keras CNN model (if installed in trained_models/).
2. Fast IPv4 Gemini Vision (~2–4s) returning disease diagnosis + recommended medicines.
3. Objective image quality & colour telemetry only (if neither is available).
"""
from __future__ import annotations

import base64
import json
import re
import threading
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from flask import current_app

from app.services.http_client import gemini_generate

try:
    import cv2
except ImportError:
    cv2 = None

_LOCK = threading.Lock()
_MODEL = None
_LABELS: list[str] = []
_MODEL_LOADED_FROM: str | None = None
_MODEL_ERROR: str | None = None


def get_disease_model_status() -> dict:
    model_path = Path(current_app.config["DISEASE_MODEL_PATH"])
    labels_path = Path(current_app.config["DISEASE_LABELS_PATH"])
    local_ready = model_path.exists() and labels_path.exists() and _MODEL_ERROR is None
    vision_ready = bool(current_app.config.get("GEMINI_API_KEY", "").strip())
    return {
        "available": local_ready or vision_ready,
        "local_ready": local_ready,
        "vision_ready": vision_ready,
        "active_engine": "local_cnn" if local_ready else ("cloud_vision" if vision_ready else "unavailable"),
        "model_exists": model_path.exists(),
        "labels_exist": labels_path.exists(),
        "model_path": str(model_path),
        "labels_path": str(labels_path),
        "loaded_in_memory": _MODEL is not None,
        "error": _MODEL_ERROR,
        "setup_command": "python ml/disease_detection/train.py --data datasets/plant_disease",
    }


def _load_model_once():
    global _MODEL, _LABELS, _MODEL_LOADED_FROM, _MODEL_ERROR
    model_path = Path(current_app.config["DISEASE_MODEL_PATH"])
    labels_path = Path(current_app.config["DISEASE_LABELS_PATH"])

    if not model_path.exists() or not labels_path.exists():
        return None, [], "Local plant disease model not installed."

    with _LOCK:
        if _MODEL is not None and _MODEL_LOADED_FROM == str(model_path):
            return _MODEL, _LABELS, None
        try:
            import keras

            _MODEL = keras.models.load_model(str(model_path))
            _LABELS = json.loads(labels_path.read_text(encoding="utf-8"))
            if isinstance(_LABELS, dict):
                _LABELS = [_LABELS[str(i)] for i in range(len(_LABELS))]
            _MODEL_LOADED_FROM = str(model_path)
            _MODEL_ERROR = None
            return _MODEL, _LABELS, None
        except Exception as exc:
            _MODEL_ERROR = str(exc)
            return None, [], f"Failed to load local model: {exc}"


def _extract_image_stats(image_path: Path) -> dict:
    with Image.open(image_path) as pil_img:
        rgb = pil_img.convert("RGB")
        width, height = rgb.size
        arr = np.asarray(rgb, dtype=np.uint8)

    stats = {
        "width": width,
        "height": height,
        "aspect_ratio": round(width / max(height, 1), 2),
        "brightness_mean": round(float(arr.mean()), 1),
    }

    if cv2 is not None:
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        total = max(hsv.shape[0] * hsv.shape[1], 1)

        green_mask = cv2.inRange(hsv, (32, 35, 30), (88, 255, 255))
        yellow_mask = cv2.inRange(hsv, (18, 45, 45), (34, 255, 255))
        brown_mask = cv2.inRange(hsv, (5, 45, 20), (19, 255, 190))

        stats["sharpness_score"] = round(sharpness, 1)
        stats["sharpness_label"] = "Sharp" if sharpness >= 120 else ("Moderate" if sharpness >= 45 else "Blurry — retake closer in daylight")
        stats["green_pixel_pct"] = round(100.0 * float(np.count_nonzero(green_mask)) / total, 1)
        stats["yellow_pixel_pct"] = round(100.0 * float(np.count_nonzero(yellow_mask)) / total, 1)
        stats["brown_pixel_pct"] = round(100.0 * float(np.count_nonzero(brown_mask)) / total, 1)

    return stats


def _advisory_for_label(label: str) -> tuple[str, str, str]:
    low = (label or "").lower()
    if "healthy" in low:
        return (
            "Healthy",
            "No visible disease symptoms flagged. Continue balanced irrigation and routine twice-weekly field scouting.",
            "Maintain crop rotation, balanced nutrition, and clean field margins.",
        )
    return (
        "Needs Attention",
        f"Possible visual match for '{label}'. Confirm field symptoms with a local agronomist or KVK officer before applying targeted sprays.",
        "Remove severely affected leaves, improve canopy airflow, avoid evening overhead watering, and rotate non-host crops.",
    )


def _analyze_with_fast_vision(image_path: Path, plant_part: str = "Leaf", notes: str = "", language: str = "en") -> dict | None:
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    lang_rule = {
        "en": "English (clear, plain language)",
        "bn": "Bengali script (বাংলা). Write condition, symptoms, medicine names/descriptions, dosage, timing, treatment_advice, and prevention_advice strictly in Bengali (you may keep chemical active ingredients in brackets in English for shop clarity).",
        "hi": "Hindi Devanagari script (हिन्दी). Write condition, symptoms, medicine names/descriptions, dosage, timing, treatment_advice, and prevention_advice strictly in Hindi (you may keep chemical active ingredients in brackets in English for shop clarity).",
    }.get(language, "English")
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-3.1-flash-lite")

    try:
        # Compact 512px JPEG thumbnail for ultra-fast upload (~15-30 KB)
        with Image.open(image_path) as im:
            im = im.convert("RGB")
            im.thumbnail((512, 512))
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=82)
            b64_img = base64.b64encode(buf.getvalue()).decode("ascii")

        prompt = (
            f"You are an experienced Indian plant pathologist. Inspect this crop photo ({plant_part}). "
            f"Farmer notes: {notes or 'None'}. "
            f"LANGUAGE REQUIREMENT: Respond strictly in {lang_rule}\n"
            f"Respond ONLY with valid raw JSON (no markdown fences) using these exact keys:\n"
            '{"condition": "Specific crop & disease name (or Healthy in requested language)", '
            '"severity": "Healthy | Mild | Moderate | Severe | Unclear (translated into requested language)", '
            '"symptoms": "1-2 concise sentences describing visible symptoms in the photo", '
            '"medicines": ['
            '{"name": "Common Indian formulation / brand example", "active_ingredient": "Chemical or bio active", "type": "Fungicide | Bactericide | Insecticide | Organic (translated)", "dosage": "e.g. 1.5 ml/L water", "timing": "When and how often to spray"}'
            '], '
            '"treatment_advice": "Practical step-by-step care (remind to verify label & local KVK before spraying)", '
            '"prevention_advice": "Practical preventive field practices"}\n'
            "Include 2-3 safe, standard, widely available Indian agricultural medicines (include 1 organic/bio option when possible). If the plant is Healthy, return an empty medicines list []."
        )

        raw = gemini_generate(
            api_key=api_key,
            parts=[
                {"inline_data": {"mime_type": "image/jpeg", "data": b64_img}},
                {"text": prompt},
            ],
            model=model_name,
            temperature=0.2,
            max_output_tokens=750,
            timeout=20,
        )
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        # Extract JSON object even if extra text wraps it
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]
        parsed = json.loads(raw)

        meds = []
        for item in (parsed.get("medicines") or [])[:4]:
            if isinstance(item, dict) and item.get("name"):
                meds.append(
                    {
                        "name": str(item.get("name"))[:120],
                        "active_ingredient": str(item.get("active_ingredient") or "")[:120],
                        "type": str(item.get("type") or "Treatment")[:40],
                        "dosage": str(item.get("dosage") or "Check label")[:100],
                        "timing": str(item.get("timing") or "Follow label instructions")[:140],
                    }
                )

        return {
            "status": "completed",
            "predicted_label": str(parsed.get("condition") or "Inspection Complete")[:155],
            "confidence": None,
            "severity": str(parsed.get("severity") or "Review Required")[:38],
            "symptoms": str(parsed.get("symptoms") or "").strip(),
            "medicines": meds,
            "treatment_advice": str(parsed.get("treatment_advice") or "").strip(),
            "prevention_advice": str(parsed.get("prevention_advice") or "").strip(),
            "model_name": "KrishiMitra Vision",
            "message": "Plant photo analyzed successfully.",
            "setup_instructions": None,
        }
    except Exception as exc:
        current_app.logger.warning("Fast vision analysis failed: %s", exc)
        return None


def analyze_plant_image(image_path: Path, plant_part: str = "Leaf", notes: str = "", language: str = "en") -> dict:
    image_stats = _extract_image_stats(image_path)
    model, labels, _ = _load_model_once()

    if model is not None:
        input_shape = getattr(model, "input_shape", (None, 224, 224, 3))
        target_h = int(input_shape[1] or 224)
        target_w = int(input_shape[2] or 224)

        with Image.open(image_path) as pil_img:
            resized = pil_img.convert("RGB").resize((target_w, target_h))
            tensor = np.asarray(resized, dtype=np.float32) / 255.0
            batch = np.expand_dims(tensor, axis=0)

        preds = model.predict(batch, verbose=0)[0]
        idx = int(np.argmax(preds))
        conf_pct = round(float(preds[idx]) * 100.0, 2)
        label = labels[idx] if idx < len(labels) else f"class_{idx}"
        severity, treatment, prevention = _advisory_for_label(label)

        return {
            "status": "completed",
            "predicted_label": label.replace("___", " — ").replace("_", " "),
            "confidence": conf_pct,
            "severity": severity,
            "symptoms": f"Visual pattern flagged across {len(labels)} crop health classes.",
            "medicines": [],
            "treatment_advice": treatment,
            "prevention_advice": prevention,
            "model_name": "KrishiMitra Plant Health",
            "image_stats": image_stats,
            "message": "Analysis completed successfully.",
            "setup_instructions": None,
        }

    vision_res = _analyze_with_fast_vision(image_path, plant_part=plant_part, notes=notes, language=language)
    if vision_res is not None:
        meds = vision_res.pop("medicines", [])
        if meds:
            image_stats["medicines"] = meds
        vision_res["image_stats"] = image_stats
        return vision_res

    return {
        "status": "model_unavailable",
        "predicted_label": None,
        "confidence": None,
        "severity": None,
        "symptoms": None,
        "treatment_advice": None,
        "prevention_advice": None,
        "model_name": None,
        "image_stats": image_stats,
        "message": "Photo saved securely with image clarity and colour-balance summary. Automated diagnosis is temporarily unavailable right now.",
        "setup_instructions": None,
    }
