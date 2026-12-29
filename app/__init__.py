import getpass
import os
from datetime import datetime
from pathlib import Path

import click
from flask import Flask, render_template, session
from flask_login import current_user

from app.config import CONFIG_MAP
from app.extensions import csrf, db, limiter, login_manager, mail, migrate
from app.utils.i18n import get_current_language, translate
from app.utils.security import format_inr


def create_app(config_name: str | None = None) -> Flask:
    env = config_name or os.getenv("APP_ENV", "development").lower()
    cfg_class = CONFIG_MAP.get(env, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(cfg_class)
    if hasattr(cfg_class, "validate"):
        cfg_class.validate()

    Path(app.config["PRIVATE_UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)
    (Path(app.static_folder) / "audio_cache").mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)
    limiter.init_app(app)

    # Import models so SQLAlchemy & Flask-Migrate discover all tables
    from app import models  # noqa: F401
    from app.models import Notification, Role, SystemSetting, User

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register blueprints
    from app.blueprints.admin import admin_bp
    from app.blueprints.api import api_bp
    from app.blueprints.assistant import assistant_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.disease import disease_bp
    from app.blueprints.farmer import farmer_bp
    from app.blueprints.irrigation import irrigation_bp
    from app.blueprints.main import main_bp
    from app.blueprints.market import market_bp
    from app.blueprints.recommendation import recommendation_bp
    from app.blueprints.soil import soil_bp
    from app.blueprints.weather import weather_bp

    for bp in (
        main_bp,
        auth_bp,
        farmer_bp,
        disease_bp,
        soil_bp,
        recommendation_bp,
        weather_bp,
        market_bp,
        irrigation_bp,
        assistant_bp,
        admin_bp,
        api_bp,
    ):
        app.register_blueprint(bp)

    # Template helpers & globals (available in macros too)
    app.jinja_env.filters["inr"] = format_inr
    app.jinja_env.globals["t"] = translate

    @app.context_processor
    def inject_globals():
        unread_count = 0
        maintenance_note = ""
        if current_user.is_authenticated:
            try:
                unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
                maintenance_note = SystemSetting.get_value("maintenance_note", "")
            except Exception:
                unread_count = 0
        return {
            "t": translate,
            "current_lang": get_current_language(),
            "unread_notifications_count": unread_count,
            "maintenance_note": maintenance_note,
            "current_year": datetime.now().year,
            "app_name": app.config.get("APP_NAME", "KrishiMitra"),
        }

    # Security headers
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Custom error handlers
    @app.errorhandler(400)
    def bad_request(err):
        return render_template("errors/400.html"), 400

    @app.errorhandler(403)
    def forbidden(err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(429)
    def rate_limited(err):
        return render_template("errors/429.html"), 429

    @app.errorhandler(500)
    def server_error(err):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # CLI commands
    @app.cli.command("init-db")
    def init_db_cmd():
        """Create missing tables and default roles/settings without overwriting existing data."""
        db.create_all()
        for rname, desc in (
            ("farmer", "Standard farmer account with private farm workspace"),
            ("admin", "Platform administrator with oversight and settings access"),
        ):
            if not Role.query.filter_by(name=rname).first():
                db.session.add(Role(name=rname, description=desc))
        defaults = [
            ("site_name", "KrishiMitra", "general", "Public brand title", False),
            ("support_email", "support@krishimitra.local", "general", "Public contact email", False),
            ("default_language", "en", "localization", "Default UI language (en, bn, hi)", False),
            ("default_weather_city", "Kolkata, IN", "integrations", "Default weather query location", False),
            ("allow_registration", "1", "security", "Allow farmer self-registration (1/0)", False),
            ("maintenance_note", "", "general", "Optional logged-in banner message", False),
        ]
        for k, v, g, d, s in defaults:
            if not SystemSetting.query.filter_by(setting_key=k).first():
                db.session.add(SystemSetting(setting_key=k, setting_value=v, setting_group=g, description=d, is_secret=s))
        db.session.commit()
        click.echo("[OK] Database tables, roles, and default settings verified.")

    @app.cli.command("create-admin")
    @click.option("--name", default=None, help="Administrator full name")
    @click.option("--email", default=None, help="Administrator email address")
    @click.option("--mobile", default=None, help="Optional mobile number")
    def create_admin_cmd(name, email, mobile):
        """Securely create or promote an administrator account (no hardcoded passwords)."""
        db.create_all()
        admin_role = Role.query.filter_by(name="admin").first()
        if not admin_role:
            admin_role = Role(name="admin", description="Platform administrator")
            db.session.add(admin_role)
            db.session.commit()

        full_name = name or click.prompt("Administrator full name")
        email_val = (email or click.prompt("Administrator email")).strip().lower()
        existing = User.query.filter(db.func.lower(User.email) == email_val).first()
        password = os.getenv("ADMIN_BOOTSTRAP_PASSWORD") or getpass.getpass("Password (min 8 chars): ")
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")

        if existing:
            existing.role_id = admin_role.id
            existing.full_name = full_name
            existing.is_active = True
            existing.set_password(password)
            db.session.commit()
            click.echo(f"[OK] Updated existing account {email_val} as administrator.")
        else:
            user = User(
                role_id=admin_role.id,
                full_name=full_name,
                email=email_val,
                mobile=(mobile or "").strip() or None,
                is_active=True,
                is_verified=True,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            click.echo(f"[OK] Created administrator account: {email_val}")

    @app.cli.command("seed-demo")
    def seed_demo_cmd():
        """Load optional local-development demo accounts and records (disabled in production)."""
        if app.config.get("APP_ENV") == "production":
            raise click.ClickException("seed-demo is disabled in production environments.")
        import sys
        from pathlib import Path
        root = str(Path(__file__).resolve().parent.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from database.seed_demo import (
            DEMO_ADMIN_EMAIL,
            DEMO_ADMIN_PASS,
            DEMO_FARMER_EMAIL,
            DEMO_FARMER_PASS,
            seed_all,
        )
        res = seed_all()
        click.echo(f"[OK] Demo records ready: {res}")
        click.echo(f"  Farmer : {DEMO_FARMER_EMAIL} / {DEMO_FARMER_PASS}")
        click.echo(f"  Admin  : {DEMO_ADMIN_EMAIL} / {DEMO_ADMIN_PASS}")

    return app
