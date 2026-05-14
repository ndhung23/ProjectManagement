from __future__ import annotations

from datetime import datetime

from extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(40), nullable=False, unique=True)
    role = db.Column(db.String(20), nullable=False)
    outlook = db.Column(db.String(180), nullable=False, unique=True)
    manager_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    leader_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    gender = db.Column(db.String(20))
    password = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Active")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    manager = db.relationship("User", remote_side=[id], foreign_keys=[manager_id], post_update=True)
    leader = db.relationship("User", remote_side=[id], foreign_keys=[leader_id], post_update=True)


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    project_code = db.Column(db.String(40), nullable=False, unique=True)
    criteria = db.Column(db.String(20), nullable=False)
    project_name = db.Column(db.String(160), nullable=False)
    project_pic_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    leader_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    assy_pn = db.Column(db.String(120))
    one_qa = db.Column(db.String(80))
    two_qa = db.Column(db.String(80))
    sop = db.Column(db.String(80))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(30), nullable=False, default="On going")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    project_pic = db.relationship("User", foreign_keys=[project_pic_id])
    leader = db.relationship("User", foreign_keys=[leader_id])
    creator = db.relationship("User", foreign_keys=[created_by])
    tasks = db.relationship("Task", backref="project", cascade="all, delete-orphan")
    files = db.relationship("ProjectFile", backref="project", cascade="all, delete-orphan")


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    task_code = db.Column(db.String(40), nullable=False, unique=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    task_name = db.Column(db.String(180), nullable=False)
    task_pic_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="Open")
    due_date = db.Column(db.Date, nullable=False)
    reply_text = db.Column(db.Text)
    replied_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    replied_at = db.Column(db.DateTime)
    project_pic_action_required = db.Column(db.Boolean, nullable=False, default=False)
    remind_status = db.Column(db.String(30), nullable=False, default="Not reminded")
    reminded_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reminded_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    task_pic = db.relationship("User", foreign_keys=[task_pic_id])
    reply_user = db.relationship("User", foreign_keys=[replied_by])
    remind_user = db.relationship("User", foreign_keys=[reminded_by])


class ProjectFile(db.Model):
    __tablename__ = "project_files"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    content = db.Column(db.String(160), nullable=False)
    department_pic = db.Column(db.String(120), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_data = db.Column(db.LargeBinary, nullable=False)
    mime_type = db.Column(db.String(160))
    note = db.Column(db.Text)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    uploaded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    uploader = db.relationship("User", foreign_keys=[uploaded_by])


class ScheduleImport(db.Model):
    __tablename__ = "schedule_imports"

    id = db.Column(db.Integer, primary_key=True)
    file_id = db.Column(db.Integer, db.ForeignKey("project_files.id"), nullable=False)
    sheet_name = db.Column(db.String(160), nullable=False)
    project_count = db.Column(db.Integer, nullable=False, default=0)
    task_count = db.Column(db.Integer, nullable=False, default=0)
    imported_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    imported_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    file = db.relationship("ProjectFile", backref="schedule_imports")
    importer = db.relationship("User", foreign_keys=[imported_by])


class ScheduleImportItem(db.Model):
    __tablename__ = "schedule_import_items"

    id = db.Column(db.Integer, primary_key=True)
    import_id = db.Column(db.Integer, db.ForeignKey("schedule_imports.id"), nullable=False)
    parent_item_id = db.Column(db.Integer, db.ForeignKey("schedule_import_items.id"))
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"))
    source_row = db.Column(db.Integer, nullable=False)
    item_type = db.Column(db.String(20), nullable=False)
    item_no = db.Column(db.String(40))
    name = db.Column(db.String(300), nullable=False)
    note = db.Column(db.Text)
    department_pic = db.Column(db.String(120))
    duration_days = db.Column(db.Integer)
    plan_start = db.Column(db.Date)
    plan_end = db.Column(db.Date)
    actual_start = db.Column(db.Date)
    actual_end = db.Column(db.Date)
    progress = db.Column(db.String(120))
    source_status = db.Column(db.String(120))
    is_bold = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    schedule_import = db.relationship("ScheduleImport", backref="items")
    parent = db.relationship("ScheduleImportItem", remote_side=[id], backref="children")
    project = db.relationship("Project", foreign_keys=[project_id])
    task = db.relationship("Task", foreign_keys=[task_id])


class CancelRequest(db.Model):
    __tablename__ = "cancel_requests"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    pic_input = db.Column(db.String(160), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    evidence_file = db.Column(db.String(500), nullable=False)
    canceled_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    canceled_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    project = db.relationship("Project", backref="cancel_requests")
    cancel_user = db.relationship("User", foreign_keys=[canceled_by])
