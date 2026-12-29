"""Fast AI Soil Photo Analyzer Service.

Uses forced IPv4 REST call (~3-5s) to visually assess soil type, estimated pH range,
moisture status, texture, organic matter indicator, nutrient cues, suitable crops,
and practical soil amendments strictly in the active language (en / bn / hi).

Reuses the existing DiseaseScan table with plant_part='Soil' (zero breaking migrations).
"""
from __future__ import annotations

import base64
import json
import re
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from flask import current_app

from app.services.http_client import gemini_generate


def _extract_soil_color_stats(image_path: Path) -> dict:
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        arr = np.asarray(rgb, dtype=np.float32)

    r_mean, g_mean, b_mean = arr[:, :, 0].mean(), arr[:, :, 1].mean(), arr[:, :, 2].mean()
    brightness = float((r_mean + g_mean + b_mean) / 3.0)
    redness = float(r_mean - (g_mean + b_mean) / 2.0)

    if brightness < 85:
        tone = "Dark / Humus-Rich or Moist"
    elif redness > 28:
        tone = "Reddish / Iron-Rich"
    elif brightness > 155:
        tone = "Light / Sandy or Dry"
    else:
        tone = "Medium Brown / Loamy"

    return {
        "width": w,
        "height": h,
        "brightness_mean": round(brightness, 1),
        "soil_tone": tone,
        "rgb_mean": [round(float(r_mean), 0), round(float(g_mean), 0), round(float(b_mean), 0)],
    }


def analyze_soil_image(image_path: Path, plot_name: str = "", notes: str = "", language: str = "en") -> dict:
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
    color_stats = _extract_soil_color_stats(image_path)

    if not api_key:
        return {
            "status": "model_unavailable",
            "soil_type": None,
            "color_stats": color_stats,
            "message": "Soil photo saved with colour summary. Live soil analysis is temporarily unavailable.",
        }

    lang_rule = {
        "en": "English (clear, practical farmer-friendly wording).",
        "bn": "Bengali script (বাংলা) strictly for EVERY text field and array item.",
        "hi": "Hindi Devanagari script (हिन्दी) strictly for EVERY text field and array item.",
    }.get(language, "English.")

    try:
        with Image.open(image_path) as im:
            im = im.convert("RGB")
            im.thumbnail((512, 512))
            buf = BytesIO()
            im.save(buf, format="JPEG", quality=82)
            b64_img = base64.b64encode(buf.getvalue()).decode("ascii")

        prompt = (
            f"You are an experienced Indian soil scientist. Visually analyze this field soil photograph. "
            f"Plot: {plot_name or 'Unspecified'}. Farmer notes: {notes or 'None'}. "
            f"LANGUAGE REQUIREMENT: Respond strictly in {lang_rule} "
            f"Be honest that visual inspection gives estimates (exact NPK/pH requires a KVK lab Soil Health Card). "
            f"Respond ONLY with valid raw JSON (no markdown fences) using these exact keys:\n"
            '{"soil_type": "e.g. Alluvial / Black Regur / Red & Yellow / Sandy Loam / Clay Loam", '
            '"estimated_ph": "e.g. 6.2 – 7.0 (Slightly Acidic to Neutral)", '
            '"moisture_level": "Dry | Moderately Moist | Wet / Waterlogged", '
            '"texture": "e.g. Fine loamy, grainy sandy, or sticky clay", '
            '"organic_matter": "Low | Medium | High (with brief cue)", '
            '"nutrient_cues": "Concise visual estimate for Nitrogen, Phosphorus, Potassium, and iron/lime signs", '
            '"suitable_crops": ["Crop 1", "Crop 2", "Crop 3", "Crop 4"], '
            '"amendments": ['
            '{"name": "e.g. Vermicompost / Agricultural Lime / Gypsum / Neem Cake", "purpose": "Short benefit", "dosage": "e.g. 2 tonnes/acre"}'
            '], '
            '"summary": "2 concise sentences with practical next steps and a reminder to verify exact NPK/pH at a local KVK lab"}'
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
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end != -1:
            raw = raw[start : end + 1]
        parsed = json.loads(raw)

        amendments = []
        for a in (parsed.get("amendments") or [])[:4]:
            if isinstance(a, dict) and a.get("name"):
                amendments.append(
                    {
                        "name": str(a.get("name"))[:100],
                        "purpose": str(a.get("purpose") or "")[:160],
                        "dosage": str(a.get("dosage") or "Check label / KVK")[:100],
                    }
                )

        return {
            "status": "completed",
            "soil_type": str(parsed.get("soil_type") or "Soil Analysis")[:150],
            "estimated_ph": str(parsed.get("estimated_ph") or "Estimate unavailable")[:80],
            "moisture_level": str(parsed.get("moisture_level") or "")[:50],
            "texture": str(parsed.get("texture") or "")[:140],
            "organic_matter": str(parsed.get("organic_matter") or "")[:80],
            "nutrient_cues": str(parsed.get("nutrient_cues") or "").strip(),
            "suitable_crops": [str(c)[:60] for c in (parsed.get("suitable_crops") or [])[:5]],
            "amendments": amendments,
            "summary": str(parsed.get("summary") or "").strip(),
            "color_stats": color_stats,
        }
    except Exception as exc:
        current_app.logger.warning("Soil photo analysis failed: %s", exc)
        return {
            "status": "model_unavailable",
            "soil_type": None,
            "color_stats": color_stats,
            "message": "Photo saved safely, but live soil analysis could not finish right now. Please try again.",
        }
