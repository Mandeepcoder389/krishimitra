from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            flash("Please sign in with an administrator account.", "warning")
            return redirect(url_for("auth.login"))
        if not current_user.is_active:
            flash("Your account has been deactivated.", "danger")
            return redirect(url_for("auth.login"))
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapper


def active_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_active:
            flash("Your account is currently deactivated. Contact the administrator.", "danger")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapper
