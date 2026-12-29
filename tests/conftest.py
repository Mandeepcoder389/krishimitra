import os
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.models import Role, User


@pytest.fixture(scope="module")
def app():
    os.environ["APP_ENV"] = "testing"
    application = create_app("testing")
    application.config.update(
        TESTING=True,
        WTF_CSRF_ENABLED=False,
        RATELIMIT_ENABLED=False,
        WEATHER_API_KEY="",
        MARKET_API_KEY="",
        GEMINI_API_KEY="",
    )
    with application.app_context():
        db.create_all()
        for name, desc in (("farmer", "Farmer role"), ("admin", "Admin role")):
            if not Role.query.filter_by(name=name).first():
                db.session.add(Role(name=name, description=desc))
        db.session.commit()
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def unique_email():
    return f"test_{uuid.uuid4().hex[:10]}@example.com"


@pytest.fixture()
def cleanup_users(app):
    created_ids = []
    yield created_ids
    with app.app_context():
        for uid in created_ids:
            u = db.session.get(User, uid)
            if u:
                db.session.delete(u)
        db.session.commit()
