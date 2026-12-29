"""Agricultural Market Price Service.

Connects to Data.gov.in Agmarknet API when MARKET_API_KEY is configured.
Transparently distinguishes live API records from clearly labelled
demonstration rows stored in MySQL (`is_demo=True`).
"""
from __future__ import annotations

from datetime import datetime

import requests
from flask import current_app

from app.extensions import db
from app.models import MarketPrice

AGMARKNET_RESOURCE_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"


def sync_live_market_prices(state: str = "", commodity: str = "", limit: int = 40) -> dict:
    api_key = current_app.config.get("MARKET_API_KEY", "").strip()
    if not api_key:
        return {
            "status": "api_unavailable",
            "inserted": 0,
            "message": "MARKET_API_KEY is not configured in .env. Showing stored reference rows where available.",
        }

    params = {"api-key": api_key, "format": "json", "limit": min(max(limit, 5), 100)}
    if state:
        params["filters[state]"] = state
    if commodity:
        params["filters[commodity]"] = commodity

    try:
        resp = requests.get(AGMARKNET_RESOURCE_URL, params=params, timeout=22)
        if resp.status_code in (401, 403):
            return {"status": "api_error", "inserted": 0, "message": "Unable to authenticate live market rate feed right now. Showing stored rates below."}
        if resp.status_code >= 500:
            return {"status": "api_error", "inserted": 0, "message": "The live market service is temporarily busy. Your stored rates remain available below."}
        resp.raise_for_status()
        payload = resp.json()
        records = payload.get("records", [])
        inserted = 0

        for rec in records:
            c_name = (rec.get("commodity") or "").strip()
            m_name = (rec.get("market") or "").strip()
            s_name = (rec.get("state") or "").strip()
            if not c_name or not m_name or not s_name:
                continue

            raw_date = rec.get("arrival_date") or ""
            try:
                p_date = datetime.strptime(raw_date, "%d/%m/%Y").date()
            except ValueError:
                p_date = datetime.utcnow().date()

            try:
                min_p = float(rec.get("min_price") or 0)
                max_p = float(rec.get("max_price") or 0)
                mod_p = float(rec.get("modal_price") or 0)
            except ValueError:
                continue

            existing = MarketPrice.query.filter_by(
                commodity=c_name,
                market_name=m_name,
                state=s_name,
                price_date=p_date,
                is_demo=False,
            ).first()
            if existing:
                existing.min_price = min_p
                existing.max_price = max_p
                existing.modal_price = mod_p
                continue

            db.session.add(
                MarketPrice(
                    commodity=c_name,
                    variety=(rec.get("variety") or "").strip() or None,
                    market_name=m_name,
                    district=(rec.get("district") or "").strip() or None,
                    state=s_name,
                    min_price=min_p,
                    max_price=max_p,
                    modal_price=mod_p,
                    unit="₹/Quintal",
                    price_date=p_date,
                    source="data.gov.in/agmarknet",
                    is_demo=False,
                )
            )
            inserted += 1

        db.session.commit()
        if inserted == 0:
            return {"status": "ok", "inserted": 0, "total_fetched": len(records), "message": "Market prices are already up to date."}
        return {"status": "ok", "inserted": inserted, "total_fetched": len(records), "message": f"Updated {inserted} live mandi price records."}
    except requests.Timeout:
        db.session.rollback()
        return {"status": "api_error", "inserted": 0, "message": "The live market feed took too long to respond. Showing your stored market rates — please try again shortly."}
    except requests.RequestException:
        db.session.rollback()
        return {"status": "api_error", "inserted": 0, "message": "Could not reach the live market feed right now. Showing stored rates below."}
