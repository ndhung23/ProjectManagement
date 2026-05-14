from __future__ import annotations

import os
from datetime import datetime

from flask import Flask
from sqlalchemy import inspect

from auth import can_manage_projects, can_manage_users, current_user
from config import Config, INSTANCE_DIR, UPLOAD_DIR
from constants import PROJECT_STATUSES, REPLY_STATUSES, TASK_STATUSES
from extensions import db
from models import Project
from routes import bp
from seed import seed_demo_data


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    app.register_blueprint(bp)

    @app.context_processor
    def inject_globals() -> dict:
        user = current_user()
        return {
            "current_user": user,
            "show_sidebar": bool(user and user.role in {"admin", "manager", "leader"}),
            "project_statuses": PROJECT_STATUSES,
            "task_statuses": TASK_STATUSES,
            "reply_statuses": REPLY_STATUSES,
            "can_manage_projects": can_manage_projects(user),
            "can_manage_users": can_manage_users(user),
            "cancel_count": Project.query.filter_by(status="Cancel").count() if user else 0,
        }

    @app.template_filter("date_fmt")
    def date_fmt(value) -> str:
        if not value:
            return "-"
        if isinstance(value, datetime):
            return value.strftime("%d-%m-%Y %H:%M")
        return value.strftime("%d-%m-%Y")

    return app


def init_app_database(app: Flask) -> None:
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with app.app_context():
        inspector = inspect(db.engine)
        if inspector.has_table("projects"):
            columns = {column["name"] for column in inspector.get_columns("projects")}
            if "project_code" not in columns:
                db.drop_all()
        inspector = inspect(db.engine)
        if inspector.has_table("project_files"):
            file_columns = {column["name"] for column in inspector.get_columns("project_files")}
            if "file_data" not in file_columns:
                db.drop_all()
        inspector = inspect(db.engine)
        if inspector.has_table("project_files") and not inspector.has_table("schedule_imports"):
            db.drop_all()
        db.create_all()
        seed_demo_data()


app = create_app()
init_app_database(app)


if __name__ == "__main__":
    app.run(host=app.config["APP_HOST"], port=app.config["APP_PORT"], debug=app.config["APP_DEBUG"])
