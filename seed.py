from __future__ import annotations

from datetime import date, timedelta

from extensions import db
from models import Project, Task, User


def seed_demo_data() -> None:
    if User.query.count():
        return

    admin = User(name="Admin", code="hv9999", role="admin", outlook="admin@company.com", gender="male", password="123456")
    manager = User(
        name="Manager",
        code="hv90124",
        role="manager",
        outlook="manager.nguyen.duy.au0@ap.denso.com",
        gender="male",
        password="123456",
    )
    leader = User(
        name="Vu Hoang Phuong",
        code="hv10000",
        role="leader",
        outlook="phuong.vu.hoang.a7p@ap.denso.com",
        manager=manager,
        gender="female",
        password="123456",
    )
    staff_1 = User(
        id=4,
        name="Nguyen Duy Hung",
        code="hv90122",
        role="staff",
        outlook="hung.nguyen.duy.a0u@ap.denso.com",
        manager=manager,
        leader=leader,
        gender="male",
        password="123456",
    )
    staff_2 = User(
        name="Vu Quang Anh",
        code="hv90121",
        role="staff",
        outlook="anh.vu.quang.a6i@ap.denso.com",
        manager=manager,
        leader=leader,
        gender="male",
        password="123456",
    )
    db.session.add_all([admin, manager, leader, staff_1, staff_2])
    db.session.flush()

    today = date.today()
    project_specs = [
        ("NP-0001", "NP", "Project I", staff_1.id, leader.id, "HVxxxxxxxxxx", today - timedelta(days=500), today - timedelta(days=5), "On going"),
        ("ECI-0001", "ECI", "Project H", staff_1.id, leader.id, "HVyyyyyyyy", today - timedelta(days=320), today + timedelta(days=3), "On going"),
        ("ECI-0002", "ECI", "Project G", staff_2.id, leader.id, "HVzzzzzzzzzz", today - timedelta(days=200), today + timedelta(days=8), "On going"),
        ("ECI-0003", "ECI", "Project F", staff_2.id, leader.id, "HVmmmmmmmm", today - timedelta(days=100), today + timedelta(days=20), "On going"),
        ("ECI-0004", "ECI", "Project E", staff_1.id, leader.id, "HVeeeeeeee", today - timedelta(days=10), today + timedelta(days=60), "On going"),
        ("NP-0002", "NP", "Project D", staff_1.id, leader.id, "HVdddddddd", today - timedelta(days=20), today + timedelta(days=90), "Cancel"),
        ("NP-0003", "NP", "Project B", staff_2.id, leader.id, "HVbbbbbbbb", today - timedelta(days=70), today - timedelta(days=30), "Done"),
        ("NP-0004", "NP", "Project A", staff_1.id, leader.id, "HVaaaaaaaa", today - timedelta(days=90), today - timedelta(days=20), "Done"),
    ]
    projects = []
    for code, criteria, name, pic_id, leader_id, assy, start, end, status in project_specs:
        project = Project(
            project_code=code,
            criteria=criteria,
            project_name=name,
            project_pic_id=pic_id,
            leader_id=leader_id,
            assy_pn=assy,
            one_qa=(start + timedelta(days=20)).strftime("%d-%m-%Y"),
            two_qa=(start + timedelta(days=45)).strftime("%d-%m-%Y"),
            sop=end.strftime("%d-%m-%Y"),
            start_date=start,
            end_date=end,
            status=status,
            created_by=admin.id,
        )
        projects.append(project)
        db.session.add(project)
    db.session.flush()

    task_id = 1
    for project in projects[:6]:
        for offset in range(2):
            due = project.end_date - timedelta(days=offset * 8)
            db.session.add(
                Task(
                    task_code=f"T{task_id:06d}",
                    project_id=project.id,
                    task_name=f"Task {task_id}",
                    task_pic_id=project.project_pic_id,
                    due_date=due,
                    status="On going",
                )
            )
            task_id += 1

    db.session.commit()
