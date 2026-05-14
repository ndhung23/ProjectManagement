from __future__ import annotations

import os
from datetime import date, datetime
from io import BytesIO

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, session, url_for
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import or_

from auth import can_cancel_or_upload, can_remind_task, current_user, login_required, role_required
from constants import TASK_STATUSES
from extensions import db
from models import CancelRequest, Project, ProjectFile, Task, User
from services import (
    parse_date,
    project_visual_status,
    import_schedule_workbook,
    reply_badge,
    save_upload,
    scoped_projects_query,
    scoped_tasks_query,
    staff_can_mark_done,
    staff_alert_tasks,
    status_badge_class,
    task_visual_status,
)


bp = Blueprint("main", __name__)
STATUS_ORDER = {"Overdue": 0, "Due soon": 1, "On going": 2, "Done": 3, "Cancel": 4}


def can_access_project_file(user: User, project_file: ProjectFile) -> bool:
    if project_file.project_id is None:
        return user.role in {"admin", "manager", "leader"}
    return project_file.project in scoped_projects_query(user).all()


@bp.route("/")
def index():
    user = current_user()
    if user:
        return redirect(url_for("main.overall_projects"))
    return redirect(url_for("main.overall_projects"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter(
            or_(User.code == identity, User.outlook == identity),
            User.status == "Active",
        ).first()
        if user and user.password == password:
            session.clear()
            session["user_id"] = user.id
            return redirect(url_for("main.overall_projects"))
        flash("Invalid code/outlook or password.", "danger")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@bp.route("/dashboard")
@login_required
@role_required("admin", "manager", "leader")
def dashboard():
    user = current_user()
    projects = scoped_projects_query(user).all()
    tasks = scoped_tasks_query(user).all()
    return render_template(
        "dashboard.html",
        total_projects=len(projects),
        total_tasks=len(tasks),
        overdue_projects=sum(1 for p in projects if project_visual_status(p) == "Overdue"),
        alert_tasks=sum(1 for t in tasks if task_visual_status(t) in {"Overdue", "Due soon"}),
    )


@bp.route("/overall-projects")
@login_required
def overall_projects():
    user = current_user()
    query = scoped_projects_query(user)
    criteria = request.args.get("criteria", "")
    project_id = request.args.get("project_id", "")
    leader_id = request.args.get("leader_id", "")
    pic_id = request.args.get("pic_id", "")
    status = request.args.get("status", "")
    selected_date = request.args.get("date", "")

    if criteria:
        query = query.filter(Project.criteria == criteria)
    if project_id:
        query = query.filter(Project.id == int(project_id))
    if leader_id:
        query = query.filter(Project.leader_id == int(leader_id))
    if pic_id:
        query = query.filter(Project.project_pic_id == int(pic_id))
    if selected_date:
        selected = parse_date(selected_date)
        query = query.filter(Project.start_date <= selected, Project.end_date >= selected)

    projects = query.all()
    all_scoped_projects = scoped_projects_query(user).order_by(Project.project_name).all()
    if status:
        projects = [project for project in projects if project_visual_status(project) == status]
    projects.sort(key=lambda project: (STATUS_ORDER.get(project_visual_status(project), 99), project.end_date, project.project_name))

    project_options = all_scoped_projects
    if criteria:
        project_options = [project for project in project_options if project.criteria == criteria]
    if leader_id:
        project_options = [project for project in project_options if project.leader_id == int(leader_id)]

    if project_id:
        selected_project = db.session.get(Project, int(project_id))
        pic_ids = {selected_project.project_pic_id} if selected_project else set()
    else:
        pic_source = project_options if (criteria or leader_id) else all_scoped_projects
        pic_ids = {project.project_pic_id for project in pic_source}
    pic_users = User.query.filter(User.id.in_(pic_ids), User.status == "Active").order_by(User.name).all() if pic_ids else []

    if user.role == "manager":
        leaders = User.query.filter_by(role="leader", manager_id=user.id, status="Active").order_by(User.name).all()
    elif user.role == "leader":
        leaders = [user]
    else:
        leaders = User.query.filter(User.role == "leader", User.status == "Active").order_by(User.name).all()

    counts = {"Overdue": 0, "Due soon": 0, "On going": 0, "Cancel": 0, "Done": 0}
    for project in all_scoped_projects:
        counts[project_visual_status(project)] += 1

    return render_template(
        "overall_projects.html",
        projects=projects,
        project_options=project_options,
        pic_users=pic_users,
        leaders=leaders,
        counts=counts,
        status_class=status_badge_class,
        visual_status=project_visual_status,
        staff_alerts=staff_alert_tasks(user),
    )


@bp.route("/menu")
@login_required
@role_required("admin", "manager", "leader")
def menu():
    user = current_user()
    return render_template("menu.html", can_upload=user.role in {"admin", "manager", "leader"})


@bp.route("/upload-file", methods=["GET", "POST"])
@login_required
@role_required("admin", "manager", "leader")
def upload_file_global():
    user = current_user()
    if request.method == "POST":
        content = request.form.get("content", "Schedule import").strip() or "Schedule import"
        department_pic = request.form.get("department_pic", "").strip() or user.name
        note = request.form.get("note", "").strip()
        document = request.files.get("document")
        try:
            original_name, file_path, file_data, mime_type = save_upload(document, current_app.config["UPLOAD_FOLDER"], "schedule_imports")
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("main.upload_file_global"))

        project_file = ProjectFile(
            project_id=None,
            content=content,
            department_pic=department_pic,
            file_name=original_name,
            file_path=file_path,
            file_data=file_data,
            mime_type=mime_type,
            note=note,
            uploaded_by=user.id,
        )
        db.session.add(project_file)
        db.session.flush()

        if original_name.lower().endswith((".xlsx", ".xlsm")):
            schedule_import = import_schedule_workbook(project_file, user)
            flash(
                f"File uploaded and converted: {schedule_import.project_count} project(s), {schedule_import.task_count} task(s).",
                "success",
            )
        else:
            db.session.commit()
            flash("File uploaded. Only Excel .xlsx/.xlsm files are converted to schedule data.", "success")
        return redirect(url_for("main.upload_file_global"))

    files = ProjectFile.query.filter(ProjectFile.project_id.is_(None)).order_by(ProjectFile.uploaded_at.desc()).all()
    return render_template("upload_file.html", project=None, files=files)


@bp.route("/task-alert-list")
@login_required
def task_alert_list():
    user = current_user()
    query = scoped_tasks_query(user).filter(Task.status != "Done")
    status = request.args.get("status", "")
    if status:
        query = query.filter(Task.status == status)
    tasks = query.order_by(Task.due_date.asc()).all()
    alert_tasks = [task for task in tasks if task_visual_status(task) in {"Overdue", "Due soon"} or task.replied_at]
    return render_template(
        "task_alert_list.html",
        tasks=alert_tasks,
        task_status=task_visual_status,
        status_class=status_badge_class,
        reply_badge=reply_badge,
        can_mark_done=staff_can_mark_done,
        overdue_count=sum(1 for task in alert_tasks if task_visual_status(task) == "Overdue"),
        due_soon_count=sum(1 for task in alert_tasks if task_visual_status(task) == "Due soon"),
    )


@bp.route("/task/<int:id>/reply", methods=["POST"])
@login_required
def task_reply(id: int):
    user = current_user()
    task = db.session.get(Task, id) or abort(404)
    if task.task_pic_id != user.id:
        abort(403)
    reply_text = request.form.get("reply_text", "").strip()
    if not reply_text:
        flash("Reply text is required.", "danger")
        return redirect(url_for("main.task_alert_list"))
    task.reply_text = reply_text
    task.replied_by = user.id
    task.replied_at = datetime.utcnow()
    task.project_pic_action_required = True
    if task.status != "Done":
        task.status = "On going"
    db.session.commit()
    flash("Task P.I.C reply was submitted. Project P.I.C action is now required.", "success")
    return redirect(url_for("main.task_alert_list"))


@bp.route("/task/<int:id>/remind", methods=["POST"])
@login_required
def task_remind(id: int):
    user = current_user()
    task = db.session.get(Task, id) or abort(404)
    if not can_remind_task(user, task):
        abort(403)
    if task.remind_status == "Reminded":
        task.remind_status = "Not reminded"
        task.reminded_by = None
        task.reminded_at = None
        flash("Team remind was cleared.", "success")
    else:
        task.remind_status = "Reminded"
        task.reminded_by = user.id
        task.reminded_at = datetime.utcnow()
        flash("Team remind was saved. Existing Task P.I.C reply data was preserved.", "success")
    db.session.commit()
    return redirect(url_for("main.task_alert_list"))


@bp.route("/task/<int:id>/done", methods=["POST"])
@login_required
def task_done(id: int):
    user = current_user()
    task = db.session.get(Task, id) or abort(404)
    if not staff_can_mark_done(user, task):
        abort(403)
    task.status = "Done"
    db.session.commit()
    flash("Task status was changed to Done.", "success")
    return redirect(request.referrer or url_for("main.task_alert_list"))


@bp.route("/projects/add", methods=["GET", "POST"])
@login_required
@role_required("admin", "manager")
def add_project():
    if request.method == "POST":
        required = ["criteria", "project_name", "project_pic_id", "leader_id", "start_date", "end_date", "status"]
        if any(not request.form.get(field, "").strip() for field in required):
            flash("Please complete all required fields.", "danger")
            return redirect(url_for("main.add_project"))
        start_date = parse_date(request.form["start_date"])
        end_date = parse_date(request.form["end_date"])
        if end_date < start_date:
            flash("End date must be greater than or equal to start date.", "danger")
            return redirect(url_for("main.add_project"))

        next_id = (db.session.query(db.func.max(Project.id)).scalar() or 0) + 1
        project = Project(
            project_code=f"{request.form['criteria']}-{next_id:04d}",
            criteria=request.form["criteria"],
            project_name=request.form["project_name"].strip(),
            project_pic_id=int(request.form["project_pic_id"]),
            leader_id=int(request.form["leader_id"]),
            assy_pn=request.form.get("assy_pn", "").strip(),
            one_qa=request.form.get("one_qa", "").strip(),
            two_qa=request.form.get("two_qa", "").strip(),
            sop=request.form.get("sop", "").strip(),
            start_date=start_date,
            end_date=end_date,
            status=request.form["status"],
            created_by=current_user().id,
        )
        db.session.add(project)
        db.session.commit()
        flash("Project was added.", "success")
        return redirect(url_for("main.overall_projects"))

    users = User.query.filter(User.status == "Active").order_by(User.name).all()
    leaders = User.query.filter(User.role.in_(["leader", "manager"]), User.status == "Active").order_by(User.name).all()
    return render_template("add_project.html", users=users, leaders=leaders)


@bp.route("/projects/<int:id>")
@login_required
def project_detail(id: int):
    user = current_user()
    project = db.session.get(Project, id) or abort(404)
    if project not in scoped_projects_query(user).all():
        abort(403)
    return render_template(
        "project_detail.html",
        project=project,
        status_class=status_badge_class,
        task_status=task_visual_status,
        can_mark_done=staff_can_mark_done,
        can_upload=can_cancel_or_upload(user, project),
    )


@bp.route("/projects/<int:id>/cancel", methods=["GET", "POST"])
@login_required
def cancel_project(id: int):
    user = current_user()
    project = db.session.get(Project, id) or abort(404)
    if not can_cancel_or_upload(user, project):
        abort(403)
    if request.method == "POST":
        pic_input = request.form.get("pic_input", "").strip()
        reason = request.form.get("reason", "").strip()
        evidence = request.files.get("evidence_file")
        if not pic_input or not reason:
            flash("P.I.C input and reason are required.", "danger")
            return redirect(url_for("main.cancel_project", id=id))
        if not evidence or not evidence.filename:
            flash("Evidence file is required before canceling a project.", "warning")
            return redirect(url_for("main.cancel_project", id=id))
        try:
            _, evidence_path, _, _ = save_upload(evidence, current_app.config["UPLOAD_FOLDER"], f"project_{project.id}_cancel")
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("main.cancel_project", id=id))
        project.status = "Cancel"
        db.session.add(
            CancelRequest(
                project_id=project.id,
                pic_input=pic_input,
                reason=reason,
                evidence_file=evidence_path,
                canceled_by=user.id,
            )
        )
        db.session.commit()
        flash("Project was canceled.", "success")
        return redirect(url_for("main.overall_projects"))
    return render_template("cancel_project.html", project=project)


@bp.route("/projects/<int:id>/upload-file", methods=["GET", "POST"])
@login_required
def upload_file(id: int):
    user = current_user()
    project = db.session.get(Project, id) or abort(404)
    if not can_cancel_or_upload(user, project):
        abort(403)
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        department_pic = request.form.get("department_pic", "").strip()
        note = request.form.get("note", "").strip()
        document = request.files.get("document")
        if not content or not department_pic:
            flash("Content and Department PIC are required.", "danger")
            return redirect(url_for("main.upload_file", id=id))
        try:
            original_name, file_path, file_data, mime_type = save_upload(document, current_app.config["UPLOAD_FOLDER"], f"project_{project.id}")
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("main.upload_file", id=id))
        db.session.add(
            ProjectFile(
                project_id=project.id,
                content=content,
                department_pic=department_pic,
                file_name=original_name,
                file_path=file_path,
                file_data=file_data,
                mime_type=mime_type,
                note=note,
                uploaded_by=user.id,
            )
        )
        db.session.commit()
        flash("File was uploaded.", "success")
        return redirect(url_for("main.upload_file", id=id))
    return render_template("upload_file.html", project=project)


@bp.route("/project-files/<int:id>/download")
@login_required
def download_project_file(id: int):
    user = current_user()
    project_file = db.session.get(ProjectFile, id) or abort(404)
    if not can_access_project_file(user, project_file):
        abort(403)
    return send_file(
        BytesIO(project_file.file_data),
        as_attachment=True,
        download_name=project_file.file_name,
        mimetype=project_file.mime_type or "application/octet-stream",
    )


@bp.route("/project-files/<int:id>/edit", methods=["POST"])
@login_required
def edit_project_file(id: int):
    user = current_user()
    project_file = db.session.get(ProjectFile, id) or abort(404)
    if not can_access_project_file(user, project_file):
        abort(403)
    project_file.content = request.form.get("content", "").strip() or project_file.content
    project_file.department_pic = request.form.get("department_pic", "").strip() or project_file.department_pic
    project_file.note = request.form.get("note", "").strip()
    db.session.commit()
    flash("File metadata was updated.", "success")
    if project_file.project_id:
        return redirect(url_for("main.upload_file", id=project_file.project_id))
    return redirect(url_for("main.upload_file_global"))


@bp.route("/project-files/<int:id>/delete", methods=["POST"])
@login_required
def delete_project_file(id: int):
    user = current_user()
    project_file = db.session.get(ProjectFile, id) or abort(404)
    if not can_access_project_file(user, project_file):
        abort(403)

    redirect_target = url_for("main.upload_file", id=project_file.project_id) if project_file.project_id else url_for("main.upload_file_global")
    generated_project_ids = {
        item.project_id
        for schedule_import in project_file.schedule_imports
        for item in schedule_import.items
        if item.item_type == "project" and item.project_id
    }

    for schedule_import in list(project_file.schedule_imports):
        for item in list(schedule_import.items):
            db.session.delete(item)
        db.session.delete(schedule_import)

    for project_id in generated_project_ids:
        project = db.session.get(Project, project_id)
        if project:
            db.session.delete(project)

    file_path = os.path.join(current_app.root_path, project_file.file_path)
    db.session.delete(project_file)
    db.session.commit()

    if os.path.exists(file_path):
        os.remove(file_path)

    flash("File was deleted.", "success")
    return redirect(redirect_target)


@bp.route("/export-report")
@login_required
def export_report():
    user = current_user()
    query = scoped_tasks_query(user)
    criteria = request.args.get("criteria", "")
    project_name = request.args.get("project_name", "")
    project_pic_id = request.args.get("project_pic_id", "")
    status = request.args.get("status", "")
    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")

    if criteria:
        query = query.filter(Project.criteria == criteria)
    if project_name:
        query = query.filter(Project.project_name.ilike(f"%{project_name}%"))
    if project_pic_id:
        query = query.filter(Project.project_pic_id == int(project_pic_id))
    if status:
        query = query.filter(Project.status == status)
    if date_from:
        query = query.filter(Project.start_date >= parse_date(date_from))
    if date_to:
        query = query.filter(Project.end_date <= parse_date(date_to))

    if not request.args:
        pic_users = User.query.filter(User.status == "Active").order_by(User.name).all()
        return render_template("export_report.html", pic_users=pic_users)

    wb = Workbook()
    ws = wb.active
    ws.title = "NP ECI Report"
    headers = [
        "Project ID",
        "Project Name",
        "Criteria",
        "Project P.I.C",
        "Start Date",
        "End Date",
        "Project Status",
        "Task ID",
        "Task Name",
        "Task P.I.C",
        "Task Status",
        "Task P.I.C Reply",
        "Reply Date",
        "Remind Status",
        "Remind Date",
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="156782")

    for task in query.order_by(Project.id, Task.id).all():
        project = task.project
        reply_label, _ = reply_badge(task)
        ws.append(
            [
                project.project_code,
                project.project_name,
                project.criteria,
                project.project_pic.name,
                project.start_date.strftime("%d-%m-%Y"),
                project.end_date.strftime("%d-%m-%Y"),
                project_visual_status(project),
                task.task_code,
                task.task_name,
                task.task_pic.name,
                task_visual_status(task),
                reply_label,
                task.replied_at.strftime("%d-%m-%Y %H:%M") if task.replied_at else "",
                task.remind_status,
                task.reminded_at.strftime("%d-%m-%Y %H:%M") if task.reminded_at else "",
            ]
        )
    for column_cells in ws.columns:
        width = max(len(str(cell.value or "")) for cell in column_cells) + 2
        ws.column_dimensions[column_cells[0].column_letter].width = min(width, 35)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(
        output,
        as_attachment=True,
        download_name=f"np_eci_report_{date.today().isoformat()}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@bp.route("/waiting-screen-1")
@login_required
def waiting_screen_1():
    projects = scoped_projects_query(current_user()).order_by(Project.end_date.asc()).limit(4).all()
    return render_template("waiting_screen_1.html", projects=projects)


@bp.route("/waiting-screen-2")
@login_required
def waiting_screen_2():
    projects = [
        project
        for project in scoped_projects_query(current_user()).order_by(Project.end_date.asc()).all()
        if project_visual_status(project) in {"Overdue", "Due soon"}
    ]
    return render_template("waiting_screen_2.html", projects=projects, visual_status=project_visual_status, status_class=status_badge_class)


@bp.route("/users")
@login_required
@role_required("admin", "manager")
def users():
    user = current_user()
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = 10
    name = request.args.get("name", "").strip()
    gender = request.args.get("gender", "").strip()
    role = request.args.get("role", "").strip()

    query = User.query
    if user.role == "manager":
        query = query.filter(User.role == "leader", User.manager_id == user.id)
    if name:
        query = query.filter(User.name.ilike(f"%{name}%"))
    if gender:
        query = query.filter(User.gender == gender)
    if role and user.role == "admin":
        query = query.filter(User.role == role)

    total = query.count()
    user_rows = query.order_by(User.id).offset((page - 1) * per_page).limit(per_page).all()
    total_pages = max((total + per_page - 1) // per_page, 1)
    return render_template(
        "users.html",
        users=user_rows,
        page=page,
        total_pages=total_pages,
        total=total,
        filters={"name": name, "gender": gender, "role": role},
    )


@bp.route("/users/add", methods=["GET", "POST"])
@login_required
@role_required("admin")
def add_user():
    if request.method == "POST":
        user = User(
            name=request.form["name"].strip(),
            code=request.form["code"].strip(),
            role=request.form["role"],
            outlook=request.form["outlook"].strip(),
            manager_id=request.form.get("manager_id") or None,
            leader_id=request.form.get("leader_id") or None,
            gender=request.form.get("gender", ""),
            password=request.form["password"],
            status=request.form.get("status", "Active"),
        )
        db.session.add(user)
        db.session.commit()
        flash("User was added.", "success")
        return redirect(url_for("main.users"))
    return render_template("user_form.html", user=None, users=User.query.order_by(User.name).all())


@bp.route("/users/edit/<int:id>", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_user(id: int):
    user = db.session.get(User, id) or abort(404)
    if request.method == "POST":
        user.name = request.form["name"].strip()
        user.code = request.form["code"].strip()
        user.role = request.form["role"]
        user.outlook = request.form["outlook"].strip()
        user.manager_id = request.form.get("manager_id") or None
        user.leader_id = request.form.get("leader_id") or None
        user.gender = request.form.get("gender", "")
        user.password = request.form["password"]
        user.status = request.form.get("status", "Active")
        db.session.commit()
        flash("User was updated.", "success")
        return redirect(url_for("main.users"))
    return render_template("user_form.html", user=user, users=User.query.order_by(User.name).all())


@bp.route("/users/delete/<int:id>", methods=["POST"])
@login_required
@role_required("admin")
def delete_user(id: int):
    user = db.session.get(User, id) or abort(404)
    user.status = "Inactive"
    db.session.commit()
    flash("User was disabled.", "success")
    return redirect(url_for("main.users"))
