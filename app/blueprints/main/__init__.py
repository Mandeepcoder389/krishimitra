from flask import Blueprint, flash, redirect, render_template, request, session, url_for, current_app
from flask_login import current_user

from app.extensions import db, limiter
from app.forms import ContactForm
from app.models import ContactMessage, MarketPrice, Resource
from app.utils.security import safe_redirect_url

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    resources = (
        Resource.query.filter_by(is_published=True)
        .order_by(Resource.created_at.desc())
        .limit(3)
        .all()
    )
    market_preview = (
        MarketPrice.query.order_by(MarketPrice.price_date.desc(), MarketPrice.id.desc())
        .limit(6)
        .all()
    )
    has_demo_market = any(m.is_demo for m in market_preview)
    return render_template(
        "public/index.html",
        resources=resources,
        market_preview=market_preview,
        has_demo_market=has_demo_market,
    )


@main_bp.route("/about")
def about():
    return render_template("public/about.html")


@main_bp.route("/features")
def features():
    return render_template("public/features.html")


@main_bp.route("/resources")
def resources():
    category = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Resource.query.filter_by(is_published=True)
    if category:
        query = query.filter_by(category=category)
    if q:
        like = f"%{q}%"
        query = query.filter((Resource.title.ilike(like)) | (Resource.summary.ilike(like)))

    pagination = query.order_by(Resource.created_at.desc()).paginate(page=page, per_page=6, error_out=False)
    categories = [r[0] for r in db.session.query(Resource.category).filter_by(is_published=True).distinct().order_by(Resource.category).all()]
    return render_template(
        "public/resources.html",
        pagination=pagination,
        resources=pagination.items,
        categories=categories,
        active_category=category,
        search_query=q,
    )


@main_bp.route("/resources/<slug>")
def resource_detail(slug: str):
    article = Resource.query.filter_by(slug=slug, is_published=True).first_or_404()
    related = (
        Resource.query.filter(Resource.is_published.is_(True), Resource.id != article.id)
        .order_by(Resource.created_at.desc())
        .limit(3)
        .all()
    )
    return render_template("public/resource_detail.html", article=article, related=related)


@main_bp.route("/contact", methods=["GET", "POST"])
@limiter.limit("12 per hour", methods=["POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        msg = ContactMessage(
            name=form.name.data.strip(),
            email=form.email.data.strip().lower(),
            phone=(form.phone.data or "").strip() or None,
            subject=form.subject.data.strip(),
            message=form.message.data.strip(),
            status="new",
        )
        db.session.add(msg)
        db.session.commit()
        flash("Thank you for reaching out. Our agricultural support desk has recorded your message.", "success")
        return redirect(url_for("main.contact"))
    return render_template("public/contact.html", form=form)


@main_bp.route("/set-language/<lang>")
def set_language(lang: str):
    supported = current_app.config.get("SUPPORTED_LANGUAGES", ("en", "bn", "hi"))
    if lang in supported:
        session["lang"] = lang
        if current_user.is_authenticated:
            current_user.preferred_language = lang
            db.session.commit()
    target = safe_redirect_url(request.args.get("next") or request.referrer, url_for("main.index"))
    # Handle full referrer URL safely
    if target.startswith("http"):
        target = url_for("main.index")
    return redirect(target)


@main_bp.route("/privacy")
def privacy():
    return render_template("public/legal.html", page_title="Privacy Policy", legal_type="privacy")


@main_bp.route("/terms")
def terms():
    return render_template("public/legal.html", page_title="Terms of Use", legal_type="terms")
