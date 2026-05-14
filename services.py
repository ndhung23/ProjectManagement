from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from io import BytesIO

from openpyxl import load_workbook
from sqlalchemy import or_
from werkzeug.utils import secure_filename

from config import BASE_DIR
from constants import ALLOWED_FILE_EXTENSIONS
from extensions import db
from models import Project, ProjectFile, ScheduleImport, ScheduleImportItem, Task, User


def parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def scoped_projects_query(user: User):
    query = Project.query
    if user.role in {"admin", "manager"}:
        return query
    if user.role == "leader":
        staff_ids = [row.id for row in User.query.filter_by(leader_id=user.id).all()]
        return query.outerjoin(Task).filter(
            or_(
                Project.leader_id == user.id,
                Project.project_pic_id == user.id,
                Task.task_pic_id.in_(staff_ids + [user.id]),
            )
        ).distinct()
    return query.join(Task).filter(
        Task.task_pic_id == user.id,
        Project.leader_id == user.leader_id,
    ).distinct()


def scoped_tasks_query(user: User):
    query = Task.query.join(Project)
    if user.role in {"admin", "manager"}:
        return query
    if user.role == "leader":
        staff_ids = [row.id for row in User.query.filter_by(leader_id=user.id).all()]
        return query.filter(or_(Project.leader_id == user.id, Task.task_pic_id.in_(staff_ids + [user.id])))
    return query.filter(Task.task_pic_id == user.id, Project.leader_id == user.leader_id)


def project_visual_status(project: Project) -> str:
    if project.status in {"Cancel", "Done"}:
        return project.status
    today = date.today()
    if project.end_date < today:
        return "Overdue"
    if project.end_date <= today + timedelta(days=3):
        return "Due soon"
    return "On going"


def task_visual_status(task: Task) -> str:
    if task.project.status == "Cancel":
        return "Cancel"
    if task.status == "Done":
        return "Done"
    today = date.today()
    if task.due_date < today:
        return "Overdue"
    if task.due_date <= today + timedelta(days=3):
        return "Due soon"
    return "On going" if task.status in {"Open", "On going"} else task.status


def staff_can_mark_done(user: User | None, task: Task) -> bool:
    if not user or user.role != "staff" or task.task_pic_id != user.id:
        return False
    return task_visual_status(task) in {"On going", "Due soon"}


def status_badge_class(status: str) -> str:
    return {
        "Overdue": "danger",
        "Due soon": "warning text-dark",
        "On going": "light text-dark border",
        "Open": "light text-dark border",
        "Cancel": "secondary",
        "Done": "success",
        "Blocked": "dark",
    }.get(status, "secondary")


def reply_badge(task: Task) -> tuple[str, str]:
    if task.project_pic_action_required:
        return "Project P.I.C action required", "purple"
    if task.replied_at:
        return "Replied", "success"
    return "Not replied", "secondary"


def staff_alert_tasks(user: User | None) -> list[Task]:
    if not user or user.role != "staff":
        return []
    tasks = scoped_tasks_query(user).filter(Task.status != "Done").all()
    return [task for task in tasks if task_visual_status(task) in {"Due soon", "Overdue"}]


def allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].lower() in ALLOWED_FILE_EXTENSIONS


def save_upload(file_storage, upload_folder: str, subdir: str) -> tuple[str, str, bytes, str]:
    if not file_storage or not file_storage.filename:
        raise ValueError("File is required.")
    if not allowed_file(file_storage.filename):
        raise ValueError("Unsupported file type.")
    target_dir = os.path.join(upload_folder, subdir)
    os.makedirs(target_dir, exist_ok=True)
    filename = secure_filename(file_storage.filename)
    file_data = file_storage.read()
    file_storage.seek(0)
    unique_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_{filename}"
    path = os.path.join(target_dir, unique_name)
    file_storage.save(path)
    return filename, os.path.relpath(path, BASE_DIR), file_data, file_storage.mimetype or "application/octet-stream"


def as_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def excel_status_to_task_status(value) -> str:
    text = str(value or "").strip().lower()
    if "hoàn thành" in text and "chưa" not in text:
        return "Done"
    return "On going"


def find_default_leader(user: User) -> User:
    if user.role == "leader":
        return user
    if user.role == "manager":
        leader = User.query.filter_by(role="leader", manager_id=user.id, status="Active").order_by(User.id).first()
        if leader:
            return leader
    return User.query.filter_by(role="leader", status="Active").order_by(User.id).first() or user


def find_default_staff(user: User, leader: User) -> User:
    if user.role == "staff":
        return user
    return User.query.filter_by(role="staff", leader_id=leader.id, status="Active").order_by(User.id).first() or leader


def resolve_task_pic(pic_text: str | None, default_user: User) -> User:
    text = str(pic_text or "").strip()
    if not text:
        return default_user
    matched = User.query.filter(
        User.status == "Active",
        or_(User.name.ilike(f"%{text}%"), User.code.ilike(f"%{text}%"), User.outlook.ilike(f"%{text}%")),
    ).first()
    return matched or default_user


def import_schedule_workbook(project_file: ProjectFile, user: User) -> ScheduleImport:
    workbook = load_workbook(BytesIO(project_file.file_data), data_only=True)
    sheet = workbook.worksheets[0]
    leader = find_default_leader(user)
    default_staff = find_default_staff(user, leader)

    schedule_import = ScheduleImport(
        file_id=project_file.id,
        sheet_name=sheet.title,
        imported_by=user.id,
    )
    db.session.add(schedule_import)
    db.session.flush()

    current_project = None
    current_project_item = None
    project_count = 0
    task_count = 0

    for row_index in range(8, sheet.max_row + 1):
        item_no = sheet.cell(row_index, 1).value
        item_name = sheet.cell(row_index, 2).value
        if item_no is None or not item_name:
            continue

        item_name = str(item_name).strip()
        is_project = bool(sheet.cell(row_index, 2).font and sheet.cell(row_index, 2).font.bold)
        note = sheet.cell(row_index, 3).value
        pic_text = sheet.cell(row_index, 4).value
        duration = sheet.cell(row_index, 5).value
        plan_start = as_date(sheet.cell(row_index, 6).value)
        plan_end = as_date(sheet.cell(row_index, 7).value)
        actual_start = as_date(sheet.cell(row_index, 8).value)
        actual_end = as_date(sheet.cell(row_index, 9).value)
        progress = sheet.cell(row_index, 10).value
        source_status = sheet.cell(row_index, 11).value

        if is_project:
            project_count += 1
            project_code = f"IMP-{project_file.id:04d}-{row_index:04d}"
            current_project = Project(
                project_code=project_code,
                criteria="NP" if project_count == 1 else "ECI",
                project_name=item_name[:160],
                project_pic_id=default_staff.id,
                leader_id=leader.id,
                assy_pn=project_file.file_name,
                one_qa="",
                two_qa="",
                sop="",
                start_date=plan_start or date.today(),
                end_date=plan_end or plan_start or date.today(),
                status="On going",
                created_by=user.id,
            )
            db.session.add(current_project)
            db.session.flush()
            current_project_item = ScheduleImportItem(
                import_id=schedule_import.id,
                project_id=current_project.id,
                source_row=row_index,
                item_type="project",
                item_no=str(item_no),
                name=item_name,
                note=str(note or ""),
                department_pic=str(pic_text or ""),
                duration_days=int(duration) if isinstance(duration, (int, float)) else None,
                plan_start=plan_start,
                plan_end=plan_end,
                actual_start=actual_start,
                actual_end=actual_end,
                progress=str(progress or ""),
                source_status=str(source_status or ""),
                is_bold=True,
            )
            db.session.add(current_project_item)
            db.session.flush()
            continue

        if current_project is None:
            continue

        task_count += 1
        task_pic = resolve_task_pic(str(pic_text or ""), default_staff)
        task = Task(
            task_code=f"IMP-{project_file.id:04d}-T{row_index:04d}",
            project_id=current_project.id,
            task_name=item_name[:180],
            task_pic_id=task_pic.id,
            status=excel_status_to_task_status(source_status),
            due_date=plan_end or plan_start or current_project.end_date,
        )
        db.session.add(task)
        db.session.flush()
        db.session.add(
            ScheduleImportItem(
                import_id=schedule_import.id,
                parent_item_id=current_project_item.id if current_project_item else None,
                project_id=current_project.id,
                task_id=task.id,
                source_row=row_index,
                item_type="task",
                item_no=str(item_no),
                name=item_name,
                note=str(note or ""),
                department_pic=str(pic_text or ""),
                duration_days=int(duration) if isinstance(duration, (int, float)) else None,
                plan_start=plan_start,
                plan_end=plan_end,
                actual_start=actual_start,
                actual_end=actual_end,
                progress=str(progress or ""),
                source_status=str(source_status or ""),
                is_bold=False,
            )
        )

        if plan_start and (not current_project.start_date or plan_start < current_project.start_date):
            current_project.start_date = plan_start
        if plan_end and (not current_project.end_date or plan_end > current_project.end_date):
            current_project.end_date = plan_end

    schedule_import.project_count = project_count
    schedule_import.task_count = task_count
    db.session.commit()
    return schedule_import
