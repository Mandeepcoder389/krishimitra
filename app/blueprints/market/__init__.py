from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from app.extensions import db
from app.models import MarketPrice
from app.services.market_service import sync_live_market_prices
from app.utils.decorators import active_required

market_bp = Blueprint("market", __name__, url_prefix="/market")


@market_bp.route("/")
@login_required
@active_required
def index():
    commodity = request.args.get("commodity", "").strip()
    state = request.args.get("state", "").strip()
    page = request.args.get("page", 1, type=int)

    query = MarketPrice.query
    if commodity:
        query = query.filter(MarketPrice.commodity.ilike(f"%{commodity}%"))
    if state:
        query = query.filter(MarketPrice.state.ilike(f"%{state}%"))

    pagination = query.order_by(MarketPrice.is_demo.asc(), MarketPrice.price_date.desc(), MarketPrice.id.desc()).paginate(
        page=page, per_page=15, error_out=False
    )
    commodities = [r[0] for r in db.session.query(MarketPrice.commodity).distinct().order_by(MarketPrice.commodity).all()]
    states = [r[0] for r in db.session.query(MarketPrice.state).distinct().order_by(MarketPrice.state).all()]

    chart_items = pagination.items[:10]
    chart_labels = [f"{m.commodity} ({m.market_name.split()[0]})" for m in chart_items]
    chart_modal = [float(m.modal_price or 0) for m in chart_items]
    chart_min = [float(m.min_price or 0) for m in chart_items]
    chart_max = [float(m.max_price or 0) for m in chart_items]

    return render_template(
        "farmer/market.html",
        pagination=pagination,
        prices=pagination.items,
        commodities=commodities,
        states=states,
        active_commodity=commodity,
        active_state=state,
        has_demo=any(p.is_demo for p in pagination.items),
        chart_labels=chart_labels,
        chart_modal=chart_modal,
        chart_min=chart_min,
        chart_max=chart_max,
    )


@market_bp.route("/sync", methods=["POST"])
@login_required
@active_required
def sync():
    state = request.form.get("state", "").strip()
    commodity = request.form.get("commodity", "").strip()
    result = sync_live_market_prices(state=state, commodity=commodity, limit=50)
    if result["status"] == "ok":
        flash(result["message"], "success")
    elif result["status"] == "api_unavailable":
        flash(result["message"], "info")
    else:
        flash(result["message"], "warning")
    return redirect(url_for("market.index"))


@market_bp.route("/api/prices")
@login_required
def api_prices():
    commodity = request.args.get("commodity", "").strip()
    state = request.args.get("state", "").strip()
    query = MarketPrice.query
    if commodity:
        query = query.filter(MarketPrice.commodity.ilike(f"%{commodity}%"))
    if state:
        query = query.filter(MarketPrice.state.ilike(f"%{state}%"))
    rows = query.order_by(MarketPrice.price_date.desc()).limit(30).all()
    return jsonify({"prices": [r.to_dict() for r in rows]})
