from flask import Blueprint, jsonify
from flask_login import current_user, login_required
from sqlalchemy import func, text

from app.extensions import db
from app.models import CalendarEvent, Crop, Expense, Farm, Harvest, Notification, Task

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def health():
    db_ok = False
    try:
        db.session.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return jsonify({"status": "ok" if db_ok else "degraded", "database": "connected" if db_ok else "unavailable"}), 200 if db_ok else 503


@api_bp.route("/dashboard/summary")
@login_required
def dashboard_summary():
    uid = current_user.id
    return jsonify(
        {
            "farms": Farm.query.filter_by(user_id=uid).count(),
            "active_crops": Crop.query.filter_by(user_id=uid, status="growing").count(),
            "pending_tasks": Task.query.filter_by(user_id=uid).filter(Task.status.in_(["pending", "in_progress"])).count(),
            "unread_notifications": Notification.query.filter_by(user_id=uid, is_read=False).count(),
            "total_expenses": float(db.session.query(func.coalesce(func.sum(Expense.amount), 0)).filter_by(user_id=uid).scalar() or 0),
            "total_revenue": float(db.session.query(func.coalesce(func.sum(Harvest.total_revenue), 0)).filter_by(user_id=uid).scalar() or 0),
        }
    )


@api_bp.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id: int):
    tk = Task.query.filter_by(id=task_id, user_id=current_user.id).first_or_404()
    tk.status = "pending" if tk.status == "completed" else "completed"
    db.session.commit()
    return jsonify({"status": "ok", "task": tk.to_dict()})


@api_bp.route("/notifications/unread")
@login_required
def unread_notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id, is_read=False)
        .order_by(Notification.created_at.desc())
        .limit(10)
        .all()
    )
    return jsonify({"count": len(items), "items": [n.to_dict() for n in items]})


@api_bp.route("/notifications/<int:nid>/read", methods=["POST"])
@login_required
def mark_notification_read(nid: int):
    n = Notification.query.filter_by(id=nid, user_id=current_user.id).first_or_404()
    n.is_read = True
    db.session.commit()
    return jsonify({"status": "ok"})


@api_bp.route("/calendar/events")
@login_required
def calendar_events():
    events = CalendarEvent.query.filter_by(user_id=current_user.id).order_by(CalendarEvent.start_date.asc()).all()
    return jsonify({"events": [e.to_dict() for e in events]})
