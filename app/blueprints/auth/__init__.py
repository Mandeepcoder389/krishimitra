from datetime import timedelta
import email.message
import secrets
import smtplib
import socket
import threading

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db, limiter
from app.forms import ForgotPasswordForm, LoginForm, RegisterForm, ResetPasswordForm, VerifyOTPForm
from app.models import EmailOTP, PasswordResetToken, Role, SystemSetting, User
from app.models.user import utcnow
from app.utils.security import log_audit, notify_user, safe_redirect_url

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _send_email_ipv4_sync(server: str, port: int, username: str, password: str, sender: str, recipient: str, subject: str, body: str, use_tls: bool = True) -> bool:
    """Send email quickly over IPv4 (avoids Windows IPv6 SMTP timeout lag)."""
    try:
        ipv4 = socket.gethostbyname(server)
        msg = email.message.EmailMessage()
        msg["Subject"] = subject
        msg["From"] = sender or username
        msg["To"] = recipient
        msg.set_content(body)

        with smtplib.SMTP(ipv4, port, timeout=10) as smtp:
            smtp.ehlo(server)
            if use_tls:
                smtp.starttls()
                smtp.ehlo(server)
            smtp.login(username, password)
            smtp.send_message(msg)
        return True
    except Exception:
        # Fallback to hostname directly if needed
        try:
            msg = email.message.EmailMessage()
            msg["Subject"] = subject
            msg["From"] = sender or username
            msg["To"] = recipient
            msg.set_content(body)
            with smtplib.SMTP(server, port, timeout=10) as smtp:
                if use_tls:
                    smtp.starttls()
                smtp.login(username, password)
                smtp.send_message(msg)
            return True
        except Exception:
            return False


def _send_email_async(subject: str, recipient: str, body: str) -> bool:
    """Dispatch SMTP email immediately in a background daemon thread so HTTP requests stay instant."""
    username = (current_app.config.get("MAIL_USERNAME") or "").strip()
    password = (current_app.config.get("MAIL_PASSWORD") or "").strip()
    server = (current_app.config.get("MAIL_SERVER") or "smtp.gmail.com").strip()
    port = int(current_app.config.get("MAIL_PORT") or 587)
    sender = (current_app.config.get("MAIL_DEFAULT_SENDER") or username).strip()
    use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
    if not username or not password:
        return False

    t = threading.Thread(
        target=_send_email_ipv4_sync,
        args=(server, port, username, password, sender, recipient, subject, body, use_tls),
        daemon=True,
    )
    t.start()
    return True


def _send_registration_otp(user: User) -> tuple[bool, str | None]:
    """Invalidate previous unused OTPs for this user, issue a fresh 6-digit code, and send via async IPv4 SMTP."""
    EmailOTP.query.filter_by(user_id=user.id, purpose="register", used_at=None).update({"used_at": utcnow()})
    expires = utcnow() + timedelta(minutes=10)
    record, raw_otp = EmailOTP.issue(user.id, user.email, expires_at=expires, purpose="register")
    db.session.add(record)
    db.session.commit()

    body = (
        f"Hello {user.full_name},\n\n"
        f"Your 6-digit KrishiMitra verification code is:\n\n"
        f"    {raw_otp}\n\n"
        f"This code expires in 10 minutes. Do not share it with anyone.\n\n"
        f"Warm regards,\nKrishiMitra Team"
    )
    dispatched = _send_email_async("KrishiMitra — Verify Your Email Address", user.email, body)
    dev_otp = raw_otp if (not dispatched and current_app.config.get("DEBUG")) else None
    if dev_otp:
        current_app.logger.info("[LOCAL DEV ONLY] Email verification OTP for %s: %s", user.email, raw_otp)
    return dispatched, dev_otp


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("20 per minute", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard" if current_user.is_admin else "farmer.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        ident = form.identifier.data.strip()
        user = User.query.filter(
            (db.func.lower(User.email) == ident.lower()) | (User.mobile == ident)
        ).first()

        if not user or not user.check_password(form.password.data):
            log_audit("auth.login_failed", "user", ident[:60], "Invalid credentials")
            flash("Invalid email/mobile number or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            log_audit("auth.login_blocked_inactive", "user", user.id, "Deactivated account attempt", user_id=user.id)
            flash("Your account is currently deactivated. Please contact the administrator.", "danger")
            return render_template("auth/login.html", form=form), 403

        if not user.is_verified:
            session["pending_otp_email"] = user.email
            email_sent, dev_otp = _send_registration_otp(user)
            if dev_otp:
                session["dev_otp_preview"] = dev_otp
            else:
                session.pop("dev_otp_preview", None)
            flash(
                "Please verify your email address first. A fresh 6-digit code has been sent."
                if email_sent
                else "Please verify your email address using the 6-digit code below.",
                "warning",
            )
            return redirect(url_for("auth.verify_otp"))

        login_user(user, remember=bool(form.remember_me.data))
        session.permanent = True
        session["lang"] = user.preferred_language
        user.last_login_at = utcnow()
        db.session.commit()
        log_audit("auth.login_success", "user", user.id, "Signed in", user_id=user.id)

        default_dest = url_for("admin.dashboard" if user.is_admin else "farmer.dashboard")
        next_page = safe_redirect_url(request.args.get("next"), default_dest)
        flash(f"Welcome back, {user.full_name}.", "success")
        return redirect(next_page)

    return render_template("auth/login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("12 per hour", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("farmer.dashboard"))

    if SystemSetting.get_value("allow_registration", "1") == "0":
        flash("New farmer registration is temporarily paused by the administrator.", "warning")
        return render_template("auth/register.html", form=RegisterForm(), registration_closed=True)

    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        mobile = (form.mobile.data or "").strip() or None

        existing_email = User.query.filter(db.func.lower(User.email) == email).first()
        if existing_email:
            if not existing_email.is_verified:
                session["pending_otp_email"] = existing_email.email
                email_sent, dev_otp = _send_registration_otp(existing_email)
                if dev_otp:
                    session["dev_otp_preview"] = dev_otp
                else:
                    session.pop("dev_otp_preview", None)
                flash("This email is already awaiting verification. We sent a new 6-digit code.", "info")
                return redirect(url_for("auth.verify_otp"))
            form.email.errors.append("An account with this email address already exists.")
            return render_template("auth/register.html", form=form), 400
        if mobile and User.query.filter_by(mobile=mobile).first():
            form.mobile.errors.append("This mobile number is already registered.")
            return render_template("auth/register.html", form=form), 400

        farmer_role = Role.query.filter_by(name="farmer").first()
        if not farmer_role:
            farmer_role = Role(name="farmer", description="Standard farmer account")
            db.session.add(farmer_role)
            db.session.flush()

        user = User(
            role_id=farmer_role.id,
            full_name=form.full_name.data.strip(),
            email=email,
            mobile=mobile,
            state=(form.state.data or "").strip() or None,
            district=(form.district.data or "").strip() or None,
            preferred_language=form.preferred_language.data or "en",
            is_active=True,
            is_verified=False,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        email_sent, dev_otp = _send_registration_otp(user)
        session["pending_otp_email"] = user.email
        if dev_otp:
            session["dev_otp_preview"] = dev_otp
        else:
            session.pop("dev_otp_preview", None)

        log_audit("auth.register_pending_otp", "user", user.id, f"OTP issued for {email}", user_id=user.id)
        if email_sent:
            flash(f"We sent a 6-digit verification code to {email}. Enter it below to activate your account.", "success")
        else:
            flash(f"Verification code generated for {email}. Enter the 6-digit code below to complete registration.", "info")
        return redirect(url_for("auth.verify_otp"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/verify-otp", methods=["GET", "POST"])
@limiter.limit("20 per 10 minutes", methods=["POST"])
def verify_otp():
    if current_user.is_authenticated:
        return redirect(url_for("farmer.dashboard"))

    pending_email = (session.get("pending_otp_email") or "").strip().lower()
    if not pending_email:
        flash("No pending verification session found. Please register or sign in.", "warning")
        return redirect(url_for("auth.register"))

    user = User.query.filter(db.func.lower(User.email) == pending_email).first()
    if not user:
        session.pop("pending_otp_email", None)
        session.pop("dev_otp_preview", None)
        return redirect(url_for("auth.register"))

    form = VerifyOTPForm()
    dev_otp_preview = session.get("dev_otp_preview") if current_app.config.get("DEBUG") else None

    if form.validate_on_submit():
        code = form.otp_code.data.strip()
        otp_record = (
            EmailOTP.query.filter_by(user_id=user.id, purpose="register", used_at=None)
            .order_by(EmailOTP.created_at.desc())
            .first()
        )
        if not otp_record or not otp_record.is_usable:
            flash("Your verification code has expired or reached the attempt limit. Please request a new code.", "danger")
            return render_template("auth/verify_otp.html", form=form, email=pending_email, dev_otp_preview=dev_otp_preview), 400

        if otp_record.otp_hash != EmailOTP.hash_otp(code, pending_email):
            otp_record.attempts += 1
            db.session.commit()
            remaining = max(0, 5 - otp_record.attempts)
            flash(f"Incorrect code. {remaining} attempt(s) remaining.", "danger")
            return render_template("auth/verify_otp.html", form=form, email=pending_email, dev_otp_preview=dev_otp_preview), 400

        otp_record.used_at = utcnow()
        user.is_verified = True
        user.last_login_at = utcnow()
        db.session.commit()

        session.pop("pending_otp_email", None)
        session.pop("dev_otp_preview", None)

        notify_user(
            user.id,
            "Welcome to KrishiMitra",
            "Your email is verified. Start by registering your first farm plot to organize crops, weather, and expenses.",
            level="success",
            category="welcome",
            link_url=url_for("farmer.farms"),
        )
        log_audit("auth.otp_verified", "user", user.id, f"Email verified: {user.email}", user_id=user.id)
        login_user(user)
        session["lang"] = user.preferred_language
        flash("Email verified successfully. Welcome to your KrishiMitra workspace.", "success")
        return redirect(url_for("farmer.dashboard"))

    return render_template("auth/verify_otp.html", form=form, email=pending_email, dev_otp_preview=dev_otp_preview)


@auth_bp.route("/resend-otp", methods=["POST"])
@limiter.limit("4 per 10 minutes")
def resend_otp():
    pending_email = (session.get("pending_otp_email") or "").strip().lower()
    if not pending_email:
        return redirect(url_for("auth.register"))
    user = User.query.filter(db.func.lower(User.email) == pending_email).first()
    if not user:
        return redirect(url_for("auth.register"))

    email_sent, dev_otp = _send_registration_otp(user)
    if dev_otp:
        session["dev_otp_preview"] = dev_otp
    else:
        session.pop("dev_otp_preview", None)

    flash(
        f"A new 6-digit verification code has been sent to {pending_email}."
        if email_sent
        else "A fresh verification code has been generated below.",
        "info",
    )
    return redirect(url_for("auth.verify_otp"))


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    uid = current_user.id
    log_audit("auth.logout", "user", uid, "Signed out", user_id=uid)
    logout_user()
    session.pop("lang", None)
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@limiter.limit("6 per hour", methods=["POST"])
def forgot_password():
    form = ForgotPasswordForm()
    dev_reset_link = None

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter(db.func.lower(User.email) == email).first()
        if user and user.is_active:
            raw_token = secrets.token_urlsafe(32)
            expires = utcnow() + timedelta(minutes=current_app.config.get("RESET_TOKEN_EXPIRY_MINUTES", 45))
            record, _ = PasswordResetToken.issue(user.id, raw_token=raw_token, expires_at=expires)
            db.session.add(record)
            db.session.commit()

            reset_url = url_for("auth.reset_password", token=raw_token, _external=True)
            body = (
                f"Hello {user.full_name},\n\n"
                f"Use the secure link below to reset your KrishiMitra password. "
                f"This link expires in {current_app.config.get('RESET_TOKEN_EXPIRY_MINUTES', 45)} minutes.\n\n"
                f"{reset_url}\n\n"
                f"If you did not request this, you can safely ignore this email."
            )
            dispatched = _send_email_async("KrishiMitra — Password Reset Request", user.email, body)
            if not dispatched and current_app.config.get("DEBUG"):
                dev_reset_link = reset_url

            log_audit("auth.reset_requested", "user", user.id, "Password reset token issued", user_id=user.id)

        flash(
            "If an active account matches that email address, a secure password reset link has been sent.",
            "info",
        )
        return render_template("auth/forgot_password.html", form=form, dev_reset_link=dev_reset_link)

    return render_template("auth/forgot_password.html", form=form, dev_reset_link=dev_reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    token_hash = PasswordResetToken.hash_token(token)
    record = PasswordResetToken.query.filter_by(token_hash=token_hash).first()

    if not record or not record.is_valid:
        flash("This password reset link is invalid or has expired. Please request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user = db.session.get(User, record.user_id)
        if not user:
            flash("Account not found.", "danger")
            return redirect(url_for("auth.login"))
        user.set_password(form.password.data)
        record.used_at = utcnow()
        db.session.commit()
        log_audit("auth.password_reset_completed", "user", user.id, "Password reset via token", user_id=user.id)
        flash("Your password has been updated. You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", form=form, token=token)


# ---------------- GOOGLE OAUTH 2.0 SIGN-IN ----------------
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


@auth_bp.route("/google")
def google_login():
    client_id = current_app.config.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = current_app.config.get("GOOGLE_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        flash(
            "Google Sign-In is ready to activate — please add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to your .env file first.",
            "info",
        )
        return redirect(url_for("auth.login"))

    from urllib.parse import urlencode

    redirect_uri = current_app.config.get("GOOGLE_REDIRECT_URI", "").strip() or url_for("auth.google_callback", _external=True)
    state = secrets.token_urlsafe(32)
    session["google_oauth_state"] = state
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    return redirect(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@auth_bp.route("/google/callback")
def google_callback():
    expected_state = session.pop("google_oauth_state", None)
    received_state = request.args.get("state", "")
    if not expected_state or not secrets.compare_digest(expected_state, received_state):
        flash("Google Sign-In session expired or could not be verified. Please try again.", "warning")
        return redirect(url_for("auth.login"))

    if request.args.get("error"):
        flash("Google Sign-In was cancelled.", "info")
        return redirect(url_for("auth.login"))

    code = request.args.get("code", "").strip()
    client_id = current_app.config.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = current_app.config.get("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = current_app.config.get("GOOGLE_REDIRECT_URI", "").strip() or url_for("auth.google_callback", _external=True)
    if not code or not client_id or not client_secret:
        flash("Google Sign-In could not be completed. Please try again.", "danger")
        return redirect(url_for("auth.login"))

    try:
        from app.services.http_client import _SESSION as http_session

        tok_resp = http_session.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=12,
        )
        if tok_resp.status_code != 200:
            current_app.logger.warning("Google token exchange failed: HTTP %s", tok_resp.status_code)
            flash("Google verification failed. Please check your OAuth credentials and redirect URI.", "danger")
            return redirect(url_for("auth.login"))
        access_token = tok_resp.json().get("access_token")
        if not access_token:
            flash("Google did not return a valid sign-in token.", "danger")
            return redirect(url_for("auth.login"))

        info_resp = http_session.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        info_resp.raise_for_status()
        profile = info_resp.json()
    except Exception as exc:
        current_app.logger.warning("Google OAuth error: %s", exc)
        flash("Could not reach Google Sign-In right now. Please try again shortly.", "danger")
        return redirect(url_for("auth.login"))

    email = (profile.get("email") or "").strip().lower()
    if not email or not profile.get("email_verified", False):
        flash("Your Google account must have a verified email address to sign in.", "warning")
        return redirect(url_for("auth.login"))

    full_name = (profile.get("name") or email.split("@")[0]).strip()[:120]
    avatar_url = (profile.get("picture") or "").strip()[:255] or None

    user = User.query.filter(db.func.lower(User.email) == email).first()
    is_new = False
    if not user:
        if SystemSetting.get_value("allow_registration", "1") == "0":
            flash("New account registration is currently paused by the administrator.", "warning")
            return redirect(url_for("auth.login"))
        farmer_role = Role.query.filter_by(name="farmer").first()
        if not farmer_role:
            farmer_role = Role(name="farmer", description="Standard farmer account")
            db.session.add(farmer_role)
            db.session.flush()
        user = User(
            role_id=farmer_role.id,
            full_name=full_name,
            email=email,
            avatar_url=avatar_url,
            preferred_language=session.get("lang") or "en",
            is_active=True,
            is_verified=True,
        )
        user.set_password(secrets.token_urlsafe(32))
        db.session.add(user)
        db.session.commit()
        is_new = True
        notify_user(
            user.id,
            "Welcome to KrishiMitra",
            "Signed in with Google. Start by uploading a crop/soil photo or registering your first farm plot.",
            level="success",
            category="welcome",
            link_url=url_for("farmer.farms"),
        )
        log_audit("auth.google_register", "user", user.id, f"Created via Google: {email}", user_id=user.id)
    else:
        if not user.is_active:
            log_audit("auth.google_blocked_inactive", "user", user.id, "Inactive Google attempt", user_id=user.id)
            flash("Your account is currently deactivated. Please contact the administrator.", "danger")
            return redirect(url_for("auth.login"))
        if not user.is_verified:
            user.is_verified = True
        if avatar_url and not user.avatar_url:
            user.avatar_url = avatar_url

    user.last_login_at = utcnow()
    db.session.commit()
    login_user(user, remember=True)
    session.permanent = True
    session["lang"] = user.preferred_language
    log_audit("auth.google_login", "user", user.id, f"Signed in via Google: {email}", user_id=user.id)

    dest = url_for("admin.dashboard" if user.is_admin else "farmer.dashboard")
    flash(f"Welcome{' to KrishiMitra' if is_new else ' back'}, {user.full_name}.", "success")
    return redirect(dest)
