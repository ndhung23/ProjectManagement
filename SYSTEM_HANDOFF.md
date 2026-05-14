# NP/ECI Project Schedule Visualization - System Handoff Report

This document is a detailed technical handoff for the Flask project in this workspace. It is intended for another AI agent or developer to continue development without needing the previous chat history.

## 1. Project Goal

The system is a Python Flask web application for NP/ECI project schedule visualization and task follow-up.

Main business capabilities:

- Role-based access for `admin`, `manager`, `leader`, and `staff`.
- Overall Projects screen with status-based visualization.
- Task Alert List for overdue and due soon tasks.
- Task P.I.C reply flow.
- Team remind flow.
- Add/cancel project.
- Upload schedule files and convert Excel rows into database records.
- Store uploaded files both on disk and in SQLite as BLOB.
- Export Excel report.
- Waiting screens that auto-rotate after inactivity.

The UI is English. Some uploaded Excel source data can contain Vietnamese/Japanese text, and that source text is preserved in the database.

## 2. Tech Stack

- Backend: Flask
- ORM: Flask-SQLAlchemy
- Database: SQLite
- Templates: Jinja2
- UI: Bootstrap 5, stored locally in `static/vendor/bootstrap`
- Excel parsing/export: openpyxl
- Icons: SVG files stored locally in `static/icons`
- JavaScript: plain JavaScript in `static/js/app.js`

## 3. Runtime Entry Points

### `app.py`

Purpose:

- Creates the Flask application.
- Loads config from `Config`.
- Initializes SQLAlchemy extension.
- Registers the main Blueprint from `routes.py`.
- Adds global template context variables.
- Adds `date_fmt` Jinja filter.
- Initializes database tables and seed data.

Important functions:

- `create_app() -> Flask`
  - Creates Flask instance.
  - Calls `db.init_app(app)`.
  - Registers `bp` from `routes.py`.
  - Adds context variables:
    - `current_user`
    - `show_sidebar`
    - `project_statuses`
    - `task_statuses`
    - `reply_statuses`
    - `can_manage_projects`
    - `can_manage_users`
    - `cancel_count`
  - Adds `date_fmt` filter.

- `init_app_database(app)`
  - Creates `instance/` and upload directories.
  - Checks existing schema compatibility.
  - Drops old incompatible tables when required.
  - Calls `db.create_all()`.
  - Calls `seed_demo_data()`.

Important behavior:

- The app currently auto-initializes DB at import/runtime via:
  - `app = create_app()`
  - `init_app_database(app)`
- If schema is incompatible, `db.drop_all()` can run. This is acceptable for demo/dev but should be replaced with migrations later.

### `init_db.py`

Purpose:

- Explicitly resets the database.

What it does:

- Imports app and db.
- Drops all tables.
- Creates all tables.
- Seeds demo data.

Command:

```powershell
py init_db.py
```

Use this when you want a clean demo DB.

## 4. Configuration

### `config.py`

Purpose:

- Centralizes project paths and Flask config.

Important constants:

- `BASE_DIR`
  - Root directory of this project.
- `INSTANCE_DIR`
  - `instance/`
- `UPLOAD_DIR`
  - `uploads/project_files/`
- `DATABASE_PATH`
  - `instance/np_eci.db`

Important class:

- `Config`
  - `SECRET_KEY`
  - `SQLALCHEMY_DATABASE_URI`
  - `SQLALCHEMY_TRACK_MODIFICATIONS`
  - `UPLOAD_FOLDER`
  - `MAX_CONTENT_LENGTH`

Database note:

- The application is intended to use one SQLite file only:
  - `instance/np_eci.db`

## 5. Extensions

### `extensions.py`

Purpose:

- Holds extension instances that are shared across modules.

Contents:

- `db = SQLAlchemy()`

Why:

- Avoids circular imports between models, routes, and app factory.

## 6. Constants

### `constants.py`

Purpose:

- Stores static lists and allowed file extensions.

Contents:

- `PROJECT_STATUSES`
  - `On going`
  - `Due soon`
  - `Overdue`
  - `Done`
  - `Cancel`

- `TASK_STATUSES`
  - `Open`
  - `On going`
  - `Due soon`
  - `Overdue`
  - `Done`
  - `Blocked`

- `REPLY_STATUSES`
  - `not_replied`
  - `replied`
  - `project_pic_action_required`

- `ALLOWED_FILE_EXTENSIONS`
  - Includes Excel, PDF, image, PowerPoint, Word, text, CSV.
  - `.xlsx` and `.xlsm` are parsed as schedule import files.

## 7. Database Models

All models are in `models.py`.

### `User`

Table: `users`

Fields:

- `id`
- `name`
- `code`
- `role`
  - `admin`
  - `manager`
  - `leader`
  - `staff`
- `outlook`
- `manager_id`
- `leader_id`
- `gender`
- `password`
  - Stored as readable text for demo.
  - UI masks it visually.
- `status`
- `created_at`

Relationships:

- `manager`
  - Self-reference to `User`.
- `leader`
  - Self-reference to `User`.

Business meaning:

- `manager_id` identifies the manager over a leader/staff.
- `leader_id` identifies the leader over a staff member.

### `Project`

Table: `projects`

Fields:

- `id`
- `project_code`
- `criteria`
- `project_name`
- `project_pic_id`
- `leader_id`
- `assy_pn`
- `one_qa`
- `two_qa`
- `sop`
- `start_date`
- `end_date`
- `status`
- `created_by`
- `created_at`

Relationships:

- `project_pic`
- `leader`
- `creator`
- `tasks`
- `files`

Important behavior:

- Visual project status is not always equal to stored `status`.
- Visual status is computed in `services.project_visual_status()`.

### `Task`

Table: `tasks`

Fields:

- `id`
- `task_code`
- `project_id`
- `task_name`
- `task_pic_id`
- `status`
- `due_date`
- `reply_text`
- `replied_by`
- `replied_at`
- `project_pic_action_required`
- `remind_status`
- `reminded_by`
- `reminded_at`
- `created_at`

Relationships:

- `project`
- `task_pic`
- `reply_user`
- `remind_user`

Important business rules:

- One task has one staff/P.I.C.
- One project can have many tasks.
- Staff can mark task as `Done` only when visual status is `On going` or `Due soon`.
- Staff cannot mark task done if task is `Overdue`, `Cancel`, or `Done`.

### `ProjectFile`

Table: `project_files`

Fields:

- `id`
- `project_id`
  - Nullable.
  - `NULL` means global upload/import file.
  - Non-null means file belongs to a specific project.
- `content`
- `department_pic`
- `file_name`
- `file_path`
  - Physical file path relative to project root.
- `file_data`
  - BLOB copy of uploaded file.
- `mime_type`
- `note`
- `uploaded_by`
- `uploaded_at`

Relationships:

- `project`
- `uploader`
- `schedule_imports`

Important behavior:

- Every upload is saved both physically and in the database as BLOB.
- Download uses BLOB from DB, not disk.

### `ScheduleImport`

Table: `schedule_imports`

Purpose:

- Represents one Excel schedule import event.

Fields:

- `id`
- `file_id`
- `sheet_name`
- `project_count`
- `task_count`
- `imported_by`
- `imported_at`

Relationships:

- `file`
- `importer`
- `items`

### `ScheduleImportItem`

Table: `schedule_import_items`

Purpose:

- Stores normalized rows parsed from Excel.
- Supports future charts/dashboards because it preserves imported schedule row data.

Fields:

- `id`
- `import_id`
- `parent_item_id`
- `project_id`
- `task_id`
- `source_row`
- `item_type`
  - `project`
  - `task`
- `item_no`
- `name`
- `note`
- `department_pic`
- `duration_days`
- `plan_start`
- `plan_end`
- `actual_start`
- `actual_end`
- `progress`
- `source_status`
- `is_bold`
- `created_at`

Relationships:

- `schedule_import`
- `parent`
- `children`
- `project`
- `task`

Excel mapping:

- Bold row in Excel column `Mục` becomes `item_type = project`.
- Normal row below the latest bold row becomes `item_type = task`.
- Task rows are linked to the nearest parent project row.

### `CancelRequest`

Table: `cancel_requests`

Fields:

- `id`
- `project_id`
- `pic_input`
- `reason`
- `evidence_file`
- `canceled_by`
- `canceled_at`

Purpose:

- Stores project cancellation metadata and evidence file path.

## 8. Authentication and Permissions

Defined in `auth.py`.

### `current_user()`

- Reads `session["user_id"]`.
- Returns a `User` instance or `None`.

### `login_required`

- Redirects unauthenticated users to `/login`.

### `role_required(*roles)`

- Allows only users with specified roles.
- Otherwise returns 403.

### Permission helpers

- `can_manage_projects(user)`
  - `admin`, `manager`

- `can_manage_users(user)`
  - `admin`, `manager`
  - Note: manager can open User List, but CRUD user routes are admin-only in `routes.py`.

- `can_cancel_or_upload(user, project)`
  - `admin`, `manager`
  - `leader` only for own project.

- `can_remind_task(user, task)`
  - `admin`, `manager`
  - Project P.I.C of the task's project.

## 9. Business Services

Defined in `services.py`.

### Scope helpers

#### `scoped_projects_query(user)`

Returns a SQLAlchemy query limited by role:

- Admin/Manager:
  - Can see all projects.
- Leader:
  - Can see projects where:
    - they are leader,
    - they are project P.I.C,
    - or tasks are assigned to staff under them.
- Staff:
  - Can see only projects where:
    - a task is assigned to the staff,
    - and the project leader equals staff's leader.

#### `scoped_tasks_query(user)`

Returns tasks visible to a user:

- Admin/Manager:
  - all tasks.
- Leader:
  - tasks under their team or projects they lead.
- Staff:
  - only tasks assigned to them and under their leader.

### Status helpers

#### `project_visual_status(project)`

Returns visual status:

- `Cancel` if stored project status is `Cancel`.
- `Done` if stored project status is `Done`.
- `Overdue` if end date is before today.
- `Due soon` if end date is within 3 days.
- Otherwise `On going`.

#### `task_visual_status(task)`

Returns visual status:

- `Cancel` if project is canceled.
- `Done` if task status is done.
- `Overdue` if due date is before today.
- `Due soon` if due date is within 3 days.
- Otherwise `On going` for open/in-progress tasks.

#### `staff_can_mark_done(user, task)`

Returns true only when:

- user is staff,
- task is assigned to user,
- visual task status is `On going` or `Due soon`.

### File helpers

#### `allowed_file(filename)`

Checks file extension against `ALLOWED_FILE_EXTENSIONS`.

#### `save_upload(file_storage, upload_folder, subdir)`

Saves upload in two forms:

- Physical file under `uploads/project_files/...`
- Bytes returned as `file_data` for database BLOB storage.

Returns:

- original secure filename,
- relative file path,
- file bytes,
- mime type.

### Excel import helpers

#### `import_schedule_workbook(project_file, user)`

Main converter for uploaded Excel schedules.

Current assumptions:

- Uses first worksheet.
- Starts parsing at row 8.
- Column mapping:
  - A: STT / item number
  - B: Mục / item name
  - C: Ghi chú / note
  - D: P.I.C / department pic
  - E: Kéo dài / duration
  - F: plan start
  - G: plan end
  - H: actual start
  - I: actual end
  - J: progress
  - K: source status
- If column B is bold:
  - Create `Project`.
  - Create `ScheduleImportItem` with `item_type = project`.
- If column B is not bold:
  - Create `Task` under the latest created project.
  - Create `ScheduleImportItem` with `item_type = task`.

Important:

- The sample file `Follow.thay.d.i.QCDG.OCV5.xlsx` has only one bold row in column B, so it imports as:
  - 1 project
  - 16 tasks

Current fallback behavior:

- If task P.I.C text cannot match a user, task is assigned to default staff under the detected leader.
- Default leader:
  - current user if leader,
  - first leader under manager if manager,
  - first active leader otherwise.

## 10. Routes

All routes are defined in `routes.py` inside Blueprint `main`.

### `/`

- Redirects logged-in users to `/overall-projects`.
- Redirects anonymous users to `/overall-projects`, which then triggers login requirement.

### `/login`

Methods:

- GET
- POST

Behavior:

- Login by `code` or `outlook`.
- Password is compared as readable text.
- Successful login redirects all roles to `/overall-projects`.

### `/logout`

- Clears session.
- Redirects to `/login`.

### `/dashboard`

Roles:

- admin
- manager
- leader

Behavior:

- Shows summary cards.
- Dashboard sidebar remains available, but login no longer lands here.

### `/overall-projects`

Roles:

- all logged-in users.

Behavior:

- Main project list.
- Filters:
  - Criteria
  - Leader for admin/manager
  - Project
  - P.I.C
  - Date
  - Project status
- Sorting:
  - Overdue
  - Due soon
  - On going
  - Done
  - Cancel
- Project Name hover popover:
  - planned start date
  - planned end date
- Staff sees task alert banner if they have Due soon or Overdue tasks.

Manager filter behavior:

- Criteria limits project dropdown.
- Leader limits project dropdown.
- Project or leader selection limits P.I.C dropdown.

### `/menu`

Roles:

- admin
- manager
- leader

Shows:

- Add Project
- Cancel Project
- Upload File
- Export Report

### `/upload-file`

Roles:

- admin
- manager
- leader

Purpose:

- Global schedule file upload screen.
- Used from Menu item `3 Upload File`.

POST behavior:

- Saves file physically and in DB.
- Creates a `ProjectFile` row with `project_id = NULL`.
- If file extension is `.xlsx` or `.xlsm`, calls `import_schedule_workbook()`.
- Excel import creates:
  - `ScheduleImport`
  - `ScheduleImportItem`
  - generated `Project`
  - generated `Task`

### `/task-alert-list`

Roles:

- all logged-in users, scoped by role.

Behavior:

- Shows tasks that are Overdue/Due soon or have reply.
- Allows:
  - Task P.I.C reply.
  - Team remind by admin/manager/project P.I.C.
  - Staff mark Done when allowed.

### `/task/<id>/reply`

Methods:

- POST

Role logic:

- Only assigned task P.I.C can reply.

Behavior:

- Saves reply text.
- Saves replied_by/replied_at.
- Sets `project_pic_action_required = True`.
- Keeps task as `On going` unless already Done.

### `/task/<id>/remind`

Methods:

- POST

Role logic:

- Admin/manager/project P.I.C.

Behavior:

- Toggle behavior:
  - If current status is `Not reminded`, set to `Reminded`.
  - If current status is `Reminded`, clears remind back to `Not reminded`.
- Does not remove reply data.

### `/task/<id>/done`

Methods:

- POST

Role logic:

- Staff assigned to task.
- Only allowed when visual status is `On going` or `Due soon`.

Behavior:

- Sets task status to `Done`.

### `/projects/add`

Roles:

- admin
- manager

Behavior:

- Add manual project.
- Required fields:
  - Criteria
  - Project name
  - Project P.I.C
  - Leader
  - Start date
  - End date
  - Status

### `/projects/<id>`

Roles:

- all logged-in users with scoped access.

Behavior:

- Project detail screen.
- Shows tasks under project.
- Shows cancel/upload buttons where permitted.
- Staff may mark task Done if allowed.

### `/projects/<id>/cancel`

Roles:

- admin
- manager
- leader for own project

Behavior:

- Cancel project with:
  - P.I.C input
  - reason
  - evidence file
- Evidence required.
- Sets project status to `Cancel`.
- Creates `CancelRequest`.

### `/projects/<id>/upload-file`

Roles:

- admin
- manager
- leader for own project

Purpose:

- Project-specific file upload.
- Similar to global upload but `project_id` is set.
- Does not currently auto-convert Excel into project/task records here.

### `/project-files/<id>/download`

Roles:

- Scoped to file/project access.

Behavior:

- Downloads file from database BLOB.

### `/project-files/<id>/edit`

Methods:

- POST

Behavior:

- Updates metadata:
  - content
  - department_pic
  - note

### `/project-files/<id>/delete`

Methods:

- POST

Behavior:

- Deletes ProjectFile row.
- Deletes physical file if present.
- If file was global Excel import:
  - deletes ScheduleImport rows,
  - deletes ScheduleImportItem rows,
  - deletes generated Projects,
  - generated Tasks are deleted by Project relationship cascade.

### `/export-report`

Roles:

- all logged-in users.

Behavior:

- GET without query shows export filter screen.
- GET with query exports Excel.
- Uses scoped tasks query.

### `/waiting-screen-1`

Roles:

- logged-in users.

Behavior:

- Shows cards with project info.
- JavaScript auto-redirects to `/waiting-screen-2` after 30 seconds.

### `/waiting-screen-2`

Roles:

- logged-in users.

Behavior:

- Shows overdue/due soon projects.
- JavaScript auto-redirects to `/waiting-screen-1` after 30 seconds.

### `/users`

Roles:

- admin
- manager

Behavior:

- Admin:
  - Sees all users.
  - Can add/edit/disable.
- Manager:
  - Sees only leaders under that manager.
  - Cannot add/edit/disable.

Filters:

- name
- gender
- role

Pagination:

- 10 users per page.

### `/users/add`

Roles:

- admin only.

### `/users/edit/<id>`

Roles:

- admin only.

### `/users/delete/<id>`

Roles:

- admin only.

Behavior:

- Does not physically delete user.
- Sets `status = Inactive`.

## 11. Templates

All templates are in `templates/`.

### `base.html`

Purpose:

- Main layout.
- Loads local Bootstrap CSS and JS.
- Loads app CSS and JS.
- Renders sidebar for admin/manager/leader.
- Staff does not get sidebar.
- Top title shows current role.
- Staff gets Logout link in top bar.
- Provides body data attributes for idle redirect JS:
  - `data-idle-enabled`
  - `data-idle-url`
  - `data-idle-ms`

Important:

- JavaScript is not inline except script tag references.
- JS logic is in `static/js/app.js`.

### `login.html`

Purpose:

- Login screen.
- Accepts Code or Outlook and password.

### `dashboard.html`

Purpose:

- Summary dashboard.
- Shows:
  - total projects
  - total tasks
  - overdue projects
  - alert tasks

### `overall_projects.html`

Purpose:

- Main project list.

Important UI:

- Filter area.
- Project table.
- Project name popover on hover.
- Status chips row.
- Function buttons on right.

### `menu.html`

Purpose:

- Large button menu:
  - Add Project
  - Cancel Project
  - Upload File
  - Export Report

Upload File button currently links to:

- `/upload-file`

### `task_alert_list.html`

Purpose:

- Overdue/Due soon task list.

Actions:

- Reply icon.
- Remind icon.
- Done icon.

### `add_project.html`

Purpose:

- Manual project add form.

### `project_detail.html`

Purpose:

- Project details.
- Task list for that project.
- Cancel/upload actions where permitted.

### `cancel_project.html`

Purpose:

- Cancel project form.
- Has Bootstrap modals for confirmation and missing evidence warning.
- JS behavior is handled in `static/js/app.js`.

### `upload_file.html`

Purpose:

- Global or project-specific upload screen.

Modes:

- If `project` is `None`, shows global uploaded files from variable `files`.
- If `project` exists, shows project files from `project.files`.

Actions:

- Upload.
- Download.
- Edit metadata.
- Delete.

Excel import status:

- Shows converted project/task count when file has schedule import rows.

### `export_report.html`

Purpose:

- Export filter form.

### `users.html`

Purpose:

- User List.

Features:

- Name/gender/role filters.
- Pagination.
- Admin-only edit/disable icons.
- Manager can view only leaders under them.

### `user_form.html`

Purpose:

- Add/edit user.

Important:

- Gender uses radio buttons.
- Password input is visually masked.

### `waiting_screen_1.html`

Purpose:

- Waiting screen with project cards.
- Has `data-auto-redirect-url` and `data-auto-redirect-ms`.
- Redirect logic is in `static/js/app.js`.

### `waiting_screen_2.html`

Purpose:

- Waiting screen with overdue/due soon project table.
- Auto redirects back to screen 1.

## 12. Static Files

### `static/css/app.css`

Purpose:

- Custom application styling.

Important areas:

- Sidebar sizing and styling.
- Page title typography.
- Schedule table colors.
- Status pills:
  - Overdue red
  - Due soon orange
  - On going light gray
  - Cancel gray
  - Done green
- Bottom status/function row.
- Menu large buttons.
- Upload table.
- Waiting screen cards.
- Icon buttons.

### `static/js/app.js`

Purpose:

- All application JavaScript.

Functions:

- `setupPopovers()`
  - Enables Bootstrap popovers with HTML.
  - Trigger: hover/focus.

- `setupIdleRedirect()`
  - If user is inactive for 30 seconds, redirects to Waiting Screen 1.
  - Disabled on login and waiting screens.

- `setupAutoRedirect()`
  - Used by waiting screens.
  - Redirects screen 1 to 2 and screen 2 to 1 after 30 seconds.

- `setupCancelProjectForm()`
  - Handles cancel project confirm modal.
  - Shows evidence warning if no evidence file.

- `setupAutoSubmitFilters()`
  - Submits Overall Projects form when criteria/leader/project dropdown changes.

- `setupConfirmForms()`
  - Handles forms with `data-confirm`.
  - Used for delete file confirmation.

### `static/vendor/bootstrap/`

Purpose:

- Local Bootstrap assets.

Files:

- `static/vendor/bootstrap/css/bootstrap.min.css`
- `static/vendor/bootstrap/js/bootstrap.bundle.min.js`

No CDN is needed.

### `static/icons/`

Purpose:

- Local SVG icons.

Current icons:

- `bell-fill.svg`
- `bell.svg`
- `check2-circle.svg`
- `download.svg`
- `eye.svg`
- `pencil-square.svg`
- `person-plus.svg`
- `reply.svg`
- `slash-circle.svg`
- `trash.svg`
- `upload.svg`

## 13. Uploaded Files

Directory:

- `uploads/project_files/`

Subdirectories:

- `project_<id>/`
  - project-specific files.
- `schedule_imports/`
  - global schedule import files.

Important:

- Physical files are stored here.
- The database also stores file bytes in `project_files.file_data`.
- Download route uses the database BLOB.

## 14. Demo Data

Defined in `seed.py`.

Accounts:

- Admin:
  - code: `hv9999`
  - password: `123456`
- Manager:
  - code: `hv90124`
  - password: `123456`
- Leader:
  - code: `hv10000`
  - password: `123456`
  - manager: Manager
- Staff:
  - code: `hv90122`
  - password: `123456`
- Staff:
  - code: `hv90121`
  - password: `123456`

Seed projects:

- Project I
- Project H
- Project G
- Project F
- Project E
- Project D
- Project B
- Project A

Seed tasks:

- Two tasks for each of the first six seed projects.

## 15. Important Business Rules

### Role redirect

After login:

- admin -> Overall Projects
- manager -> Overall Projects
- leader -> Overall Projects
- staff -> Overall Projects

Sidebar:

- admin/manager/leader see sidebar.
- staff does not see sidebar.

### Manager User List

- Manager can access `/users`.
- Manager can only see leaders where `leader.manager_id == manager.id`.
- Manager cannot add/edit/disable users.
- User CRUD routes are admin-only.

### Overall Projects filter

Default sort:

1. Overdue
2. Due soon
3. On going
4. Done
5. Cancel

Manager-specific filtering:

- Criteria filters project dropdown.
- Leader filters project dropdown.
- Project or leader filters P.I.C dropdown.

### Task Alert List

- Remind button toggles:
  - Not reminded -> Reminded
  - Reminded -> Not reminded
- Reply data is preserved.

### Staff task done

Staff can mark task done only when:

- assigned to that staff,
- visual task status is `On going` or `Due soon`.

### Due soon definition

- Due soon = within last 3 days before end/due date.

### Date format

- UI date format is `dd-mm-yyyy`.
- Date input fields still use browser-native `yyyy-mm-dd` because HTML date inputs require that value format.

## 16. Excel Import Detail

Current parser target file:

- `Follow.thay.d.i.QCDG.OCV5.xlsx`

Observed structure:

- Sheet name: `(18) OCV5`
- Main table starts at row 8.
- Headers around rows 6-7.
- Project row:
  - Column B is bold.
- Task row:
  - Column B is not bold.

Current result for uploaded sample:

- 1 project
- 16 tasks

Why only one project:

- In the provided Excel file, only row 8 in column B is bold.

Future improvement:

- If future Excel files use other visual cues such as fill color, outline level, merged cells, or different font size, parser should be expanded in `services.import_schedule_workbook()`.

## 17. Known Technical Debt / Suggested Next Steps

1. Replace `db.drop_all()` compatibility handling with Alembic migrations.
2. Improve Excel parser:
   - detect project rows by more rules than bold text,
   - support multiple sheets,
   - preserve merged cells metadata,
   - parse calendar timeline columns after column L.
3. Add dashboard charts using `ScheduleImportItem`:
   - tasks by department PIC,
   - delay count,
   - completion rate,
   - overdue by project.
4. Add upload preview before committing import.
5. Add import rollback screen.
6. Add project/task edit screens.
7. Add CSRF protection before production use.
8. Replace plain-text password with password hash for real deployment.
9. Add tests for:
   - role access,
   - Excel import,
   - file delete cascade,
   - filter logic.
10. Improve file storage:
   - choose either DB BLOB or disk as source of truth,
   - currently both are stored intentionally for demo.

## 18. How To Run

Install dependencies:

```powershell
pip install -r requirements.txt
```

Reset DB:

```powershell
py init_db.py
```

Run app:

```powershell
py app.py
```

The app binds to all network interfaces on port `5555` by default:

```text
http://127.0.0.1:5555
```

Company LAN URL requested for this machine:

```text
http://192.168.1.102:5555
```

Runtime host/port can be overridden:

```powershell
$env:APP_HOST="0.0.0.0"
$env:APP_PORT="5555"
py app.py
```

## 19. Verification Commands Used

Compile:

```powershell
py -m py_compile app.py routes.py models.py services.py auth.py seed.py config.py init_db.py
```

Smoke test examples:

```powershell
py -c "from app import app; c=app.test_client(); c.post('/login', data={'identity':'hv90124','password':'123456'}); print(c.get('/overall-projects').status_code)"
```

Upload/import test used during development:

```powershell
py - <<'PY'
from app import app
from models import Project, ProjectFile, ScheduleImport, ScheduleImportItem, Task

path = r'c:\Users\zoxy4\Downloads\Follow.thay.d.i.QCDG.OCV5.xlsx'
c = app.test_client()
c.post('/login', data={'identity': 'hv90124', 'password': '123456'})
with open(path, 'rb') as f:
    c.post(
        '/upload-file',
        data={
            'content': 'Schedule import',
            'department_pic': 'PC-Tinh',
            'note': 'OCV5',
            'document': (f, 'Follow.thay.d.i.QCDG.OCV5.xlsx'),
        },
        content_type='multipart/form-data',
    )

with app.app_context():
    print(ProjectFile.query.count())
    print(ScheduleImport.query.count())
    print(ScheduleImportItem.query.count())
    print(Project.query.count())
    print(Task.query.count())
PY
```

## 20. Files To Ignore / Generated Files

Generated runtime files:

- `instance/np_eci.db`
- `uploads/project_files/...`
- `__pycache__/...`

These should normally not be committed to source control unless the demo DB/upload examples are intentionally part of the deliverable.
