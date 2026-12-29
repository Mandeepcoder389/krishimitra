"""Multilingual AI Farming Assistant & TTS Service.

Supports English (en), Bengali (bn), and Hindi (hi) via Google Gemini.
Never simulates fake AI replies when GEMINI_API_KEY is missing or rejected.
"""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path

from flask import current_app

LANG_LABELS = {
    "en": "English",
    "bn": "Bengali (বাংলা)",
    "hi": "Hindi (हिन्दी)",
}

EDGE_VOICES = {
    "en": "en-IN-NeerjaNeural",
    "bn": "bn-IN-TanishaaNeural",
    "hi": "hi-IN-SwaraNeural",
}


def get_assistant_status() -> dict:
    key = current_app.config.get("GEMINI_API_KEY", "").strip()
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
    return {
        "available": bool(key),
        "model": model,
        "provider": "Google Gemini API",
        "languages": LANG_LABELS,
    }


def ask_assistant(question: str, language: str = "en", farm_context: str = "", history: list[dict] | None = None) -> dict:
    api_key = current_app.config.get("GEMINI_API_KEY", "").strip()
    model_name = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
    lang_label = LANG_LABELS.get(language, "English")

    if not api_key:
        return {
            "status": "api_unavailable",
            "reply": None,
            "provider": None,
            "message": "GEMINI_API_KEY is not configured in your .env file. Add your Google Gemini API key to enable live multilingual agronomy replies.",
        }

    lang_rule = {
        "en": "English (clear, concise, practical farming advice).",
        "bn": "Bengali script (বাংলা) ONLY. Even if the farmer writes in English or Banglish, always reply strictly in natural, respectful Bengali (বাংলা).",
        "hi": "Hindi Devanagari script (हिन्दी) ONLY. Even if the farmer writes in English or Hinglish, always reply strictly in natural, respectful Hindi (हिन्दी).",
    }.get(language, "English.")

    system_prompt = (
        f"You are KrishiMitra, a calm, practical, scientifically grounded Indian agricultural advisor. "
        f"LANGUAGE RULE: Always reply strictly in {lang_rule} "
        f"Keep guidance actionable, well-structured, concise, and respectful of farmer safety. "
        f"Never invent live weather or mandi prices; remind users to check the Weather or Market section for real-time rates. "
        f"For severe plant disease or chemical spraying, recommend verifying the product label and consulting a local KVK officer.\n"
        f"Farmer context: {farm_context or 'No specific farm profile provided yet.'}"
    )

    try:
        from app.services.http_client import gemini_generate

        transcript = []
        for msg in (history or [])[-6:]:
            role_lbl = "Farmer" if msg.get("role") == "user" else "Assistant"
            transcript.append(f"{role_lbl}: {msg.get('content', '')}")
        transcript.append(f"Farmer: {question}")
        prompt = "\n".join(transcript)

        text = gemini_generate(
            api_key=api_key,
            parts=[{"text": prompt}],
            model=model_name,
            system_text=system_prompt,
            temperature=0.4,
            max_output_tokens=700,
            timeout=18,
        )
        return {"status": "ok", "reply": text, "provider": "KrishiMitra Assistant", "message": None}
    except Exception as exc:
        current_app.logger.warning("Assistant upstream request failed: %s", exc)
        return {
            "status": "api_error",
            "reply": None,
            "provider": "KrishiMitra Assistant",
            "message": "I am having trouble responding right now. Please try sending your question again in a moment.",
        }


def synthesize_speech(text: str, language: str = "en") -> dict:
    """Generate an MP3 audio file using edge-tts when installed."""
    clean = (text or "").strip()[:1200]
    if not clean:
        return {"status": "error", "message": "No text provided for speech synthesis."}

    voice = EDGE_VOICES.get(language, EDGE_VOICES["en"])
    digest = hashlib.sha256(f"{voice}:{clean}".encode("utf-8")).hexdigest()[:16]
    cache_dir = Path(current_app.static_folder) / "audio_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_file = cache_dir / f"{digest}.mp3"

    if out_file.exists():
        return {"status": "ok", "url": f"/static/audio_cache/{out_file.name}", "voice": voice}

    try:
        import edge_tts

        async def _run():
            comm = edge_tts.Communicate(clean, voice)
            await comm.save(str(out_file))

        asyncio.run(_run())
        return {"status": "ok", "url": f"/static/audio_cache/{out_file.name}", "voice": voice}
    except Exception as exc:
        return {"status": "unavailable", "message": f"Server TTS unavailable ({exc}). Browser speech synthesis will be used instead."}
