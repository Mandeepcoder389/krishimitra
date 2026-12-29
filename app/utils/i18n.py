import json
from pathlib import Path
from flask import current_app, session
from flask_login import current_user

_CACHE: dict[str, tuple[float, dict]] = {}


def load_translations(lang: str) -> dict:
    tdir: Path = current_app.config["TRANSLATIONS_DIR"]
    path = tdir / lang / "messages.json"
    if not path.exists():
        path = tdir / "en" / "messages.json"
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    cached = _CACHE.get(lang)
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    _CACHE[lang] = (mtime, data)
    return data


def get_current_language() -> str:
    supported = current_app.config.get("SUPPORTED_LANGUAGES", ("en", "bn", "hi"))
    lang = session.get("lang")
    if lang in supported:
        return lang
    if current_user.is_authenticated and getattr(current_user, "preferred_language", None) in supported:
        return current_user.preferred_language
    return current_app.config.get("DEFAULT_LANGUAGE", "en")


def translate(key: str, default: str | None = None) -> str:
    lang = get_current_language()
    catalog = load_translations(lang)
    if key in catalog:
        return catalog[key]
    en_catalog = load_translations("en")
    if key in en_catalog:
        return en_catalog[key]
    return default if default is not None else key


def clear_translation_cache() -> None:
    _CACHE.clear()
