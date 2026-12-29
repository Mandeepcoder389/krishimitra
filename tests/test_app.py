from datetime import date
from io import BytesIO

from PIL import Image

from app.extensions import db
from app.models import EmailOTP, Farm, PasswordResetToken, Role, User


def _make_png_bytes(size=(120, 120), color=(45, 130, 60)):
    buf = BytesIO()
    img = Image.new("RGB", size, color)
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _register_and_login(client, app, email, mobile=None, role_name="farmer"):
    r = client.post(
        "/auth/register",
        data={
            "full_name": "Test Farmer",
            "email": email,
            "mobile": mobile or "",
            "state": "West Bengal",
            "district": "Hooghly",
            "preferred_language": "en",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
        },
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert "/auth/verify-otp" in r.location
    with app.app_context():
        from datetime import datetime, timedelta, timezone

        u = User.query.filter_by(email=email).first()
        assert u is not None
        assert u.is_verified is False
        # Issue known OTP to verify complete OTP activation flow
        EmailOTP.query.filter_by(user_id=u.id).delete()
        rec = EmailOTP(
            user_id=u.id,
            email=email,
            otp_hash=EmailOTP.hash_otp("482913", email),
            purpose="register",
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10),
        )
        db.session.add(rec)
        if role_name == "admin":
            u.role_id = Role.query.filter_by(name="admin").first().id
        db.session.commit()
        uid = u.id

    # Wrong OTP fails
    bad_otp = client.post("/auth/verify-otp", data={"otp_code": "000000"}, follow_redirects=False)
    assert bad_otp.status_code == 400

    # Correct OTP verifies account & logs user in
    ok_otp = client.post("/auth/verify-otp", data={"otp_code": "482913"}, follow_redirects=False)
    assert ok_otp.status_code == 302
    with app.app_context():
        assert db.session.get(User, uid).is_verified is True
    return uid


def test_public_pages_and_health(client):
    for path in ("/", "/about", "/features", "/resources", "/contact", "/privacy", "/terms", "/api/health"):
        res = client.get(path)
        assert res.status_code == 200, f"Expected 200 for {path}, got {res.status_code}"
    assert b"KrishiMitra" in client.get("/").data
    assert b"KrishiMitra AI" not in client.get("/").data


def test_404_custom_page(client):
    res = client.get("/this-page-does-not-exist-xyz")
    assert res.status_code == 404
    assert b"Error 404" in res.data


def test_language_switch(client):
    res = client.get("/set-language/bn?next=/", follow_redirects=True)
    assert res.status_code == 200
    assert "কৃষিমিত্র".encode("utf-8") in res.data
    client.get("/set-language/en?next=/")


def test_auth_lifecycle_email_mobile_and_reset(client, app, unique_email, cleanup_users):
    mobile = "98" + unique_email[5:13].replace("a", "1").replace("b", "2").replace("c", "3").replace("d", "4").replace("e", "5").replace("f", "6")
    uid = _register_and_login(client, app, unique_email, mobile=mobile)
    cleanup_users.append(uid)

    # Logout
    res = client.post("/auth/logout", follow_redirects=False)
    assert res.status_code == 302

    # Wrong password rejected
    res = client.post("/auth/login", data={"identifier": unique_email, "password": "wrong"})
    assert res.status_code == 401

    # Login by mobile number works
    res = client.post("/auth/login", data={"identifier": mobile, "password": "StrongPassword123!"}, follow_redirects=False)
    assert res.status_code == 302

    # Password reset token flow
    with app.app_context():
        from datetime import datetime, timedelta, timezone

        tok_row, raw_tok = PasswordResetToken.issue(
            uid,
            expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30),
        )
        db.session.add(tok_row)
        db.session.commit()

    res = client.post(
        f"/auth/reset-password/{raw_tok}",
        data={"password": "NewStrongPassword456!", "confirm_password": "NewStrongPassword456!"},
        follow_redirects=False,
    )
    assert res.status_code == 302

    # Token cannot be reused
    res = client.get(f"/auth/reset-password/{raw_tok}", follow_redirects=False)
    assert res.status_code == 302

    # Login with new password
    client.post("/auth/logout")
    res = client.post("/auth/login", data={"identifier": unique_email, "password": "NewStrongPassword456!"}, follow_redirects=False)
    assert res.status_code == 302


def test_farmer_crud_exports_and_data_isolation(client, app, cleanup_users):
    c1 = app.test_client()
    c2 = app.test_client()
    e1 = "iso_a_" + str(abs(hash(c1)))[:8] + "@example.com"
    e2 = "iso_b_" + str(abs(hash(c2)))[:8] + "@example.com"

    u1 = _register_and_login(c1, app, e1)
    u2 = _register_and_login(c2, app, e2)
    cleanup_users.extend([u1, u2])

    # Farmer 1 adds a farm
    res = c1.post(
        "/farms",
        data={
            "name": "East Paddy Block",
            "state": "West Bengal",
            "district": "Hooghly",
            "area_acres": "2.50",
            "soil_type": "Alluvial",
            "irrigation_type": "Drip",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"East Paddy Block" in res.data

    with app.app_context():
        farm = Farm.query.filter_by(user_id=u1, name="East Paddy Block").first()
        assert farm is not None
        farm_id = farm.id

    # Farmer 2 CANNOT see Farmer 1's farm or delete it
    assert b"East Paddy Block" not in c2.get("/farms").data
    res = c2.post(f"/farms/{farm_id}/delete")
    assert res.status_code == 404

    # Farmer 1 cannot access admin routes
    assert c1.get("/admin/").status_code == 403

    # Farmer 1 PDF & CSV exports succeed
    pdf_res = c1.get("/reports/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.mimetype == "application/pdf"
    csv_res = c1.get("/reports/csv/farms")
    assert csv_res.status_code == 200
    assert b"East Paddy Block" in csv_res.data

    # Farmer 1 image upload saves privately with honest model_unavailable status
    up_res = c1.post(
        "/disease/scan",
        data={"leaf_image": (_make_png_bytes(), "leaf.png"), "plant_part": "Leaf"},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert up_res.status_code == 200
    assert b"Photo Summary Only" in up_res.data

    # Farmer 1 AI recommendation logs honestly when model missing
    rec_res = c1.post(
        "/recommendation/",
        data={
            "nitrogen": "90",
            "phosphorus": "42",
            "potassium": "43",
            "temperature": "25",
            "humidity": "80",
            "ph": "6.5",
            "rainfall": "200",
            "season": "Kharif",
        },
        follow_redirects=True,
    )
    assert rec_res.status_code == 200
    assert b"Inputs Logged" in rec_res.data

    # Protected farmer routes load cleanly
    for path in ("/dashboard", "/farms", "/crops", "/calendar", "/tasks", "/expenses", "/harvests", "/notifications", "/profile", "/reports", "/weather/", "/market/", "/irrigation/", "/assistant/"):
        assert c1.get(path).status_code == 200, f"Farmer route failed: {path}"


def test_admin_access_and_oversight(client, app, unique_email, cleanup_users):
    uid = _register_and_login(client, app, unique_email, role_name="admin")
    cleanup_users.append(uid)

    for path in ("/admin/", "/admin/users", "/admin/resources", "/admin/contacts", "/admin/market", "/admin/settings", "/admin/audit-logs", "/admin/ml-status"):
        res = client.get(path)
        assert res.status_code == 200, f"Admin route failed: {path}"


def test_contact_form_and_api_unavailable_honesty(client, app, unique_email, cleanup_users):
    res = client.post(
        "/contact",
        data={
            "name": "Ananya Roy",
            "email": "ananya@example.com",
            "subject": "Soil test integration question",
            "message": "How can I import my district soil health card values?",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"recorded your message" in res.data

    uid = _register_and_login(client, app, unique_email)
    cleanup_users.append(uid)
    chat_res = client.post("/assistant/chat", json={"message": "Hello", "language": "en"})
    assert chat_res.status_code == 503
    assert chat_res.get_json()["status"] == "api_unavailable"
