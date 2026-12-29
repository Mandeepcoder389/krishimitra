"""Fast IPv4-first HTTP helper for external AI, weather, and market APIs.

Prevents Windows IPv6 blackhole fallback delays (~95s per connection) by
preferring IPv4 on outbound API connections and reusing keep-alive sessions.
"""
from __future__ import annotations

import socket
import requests
import urllib3.util.connection as urllib3_cn

# Force IPv4 for urllib3/requests so external APIs connect in <200ms instead of hanging on IPv6 fallback
urllib3_cn.allowed_gai_family = lambda: socket.AF_INET

_SESSION = requests.Session()


def gemini_generate(api_key: str, parts: list[dict], model: str = "gemini-3.1-flash-lite", system_text: str | None = None, temperature: float = 0.2, max_output_tokens: int = 800, timeout: int = 20) -> str:
    """Call Gemini REST generateContent over fast IPv4 keep-alive with automatic model fallback."""
    candidates = []
    for m in (model, "gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-lite-latest", "gemini-3.5-flash-lite"):
        if m and m not in candidates:
            candidates.append(m)

    payload: dict = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_output_tokens,
        },
    }
    if system_text:
        payload["systemInstruction"] = {"parts": [{"text": system_text}]}

    last_err = None
    for m in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
        try:
            resp = _SESSION.post(url, json=payload, timeout=timeout)
            if resp.status_code == 200:
                data = resp.json()
                cands = data.get("candidates") or []
                if cands:
                    out_parts = cands[0].get("content", {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in out_parts).strip()
                    if text:
                        return text
                last_err = RuntimeError(f"Empty response from {m}")
                continue
            last_err = RuntimeError(f"HTTP {resp.status_code} from {m}")
        except Exception as exc:
            last_err = exc
            continue
    raise last_err or RuntimeError("No AI model responded.")
