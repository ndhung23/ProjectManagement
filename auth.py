from __future__ import annotations

from functools import wraps

from flask import abort, redirect, request, session, url_for

from extensions import db
from models import Task, User


def current_user() -> User | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if current_user() is None:
            return redirect(url_for("main.login", next=request.path))
        return view(**kwargs)

    return wrapped_view


def role_required(*roles: str):
    def decorator(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            user = current_user()
            if user is None:
                return redirect(url_for("main.login", next=request.path))
            if user.role not in roles:
                abort(403)
            return view(**kwargs)

        return wrapped_view

    return decorator


def can_manage_projects(user: User | None) -> bool:
    return bool(user and user.role in {"admin", "manager"})


def can_manage_users(user: User | None) -> bool:
    return bool(user and user.role in {"admin", "manager"})


def can_cancel_or_upload(user: User | None, project=None) -> bool:
    if not user:
        return False
    if user.role in {"admin", "manager"}:
        return True
    return bool(project and user.role == "leader" and project.leader_id == user.id)


def can_remind_task(user: User | None, task: Task) -> bool:
    if not user:
        return False
    return user.role in {"admin", "manager"} or task.project.project_pic_id == user.id
