from datetime import datetime, timedelta
import csv
import io
from app.extensions import db
from app.models import Club, Event, User
from app.services.registration_service import register_for_event
from tests.conftest import login_as


def test_admin_user_password_reset_club_and_csv_export(client, seeded_entities):
    org = seeded_entities["organizer"]
    s1 = seeded_entities["student1"]
    club = seeded_entities["club"]

    ev = Event(
        title="CSV Export Event",
        description="Verifying admin CSV export.",
        category="Seminar",
        club_id=club.id,
        organizer_id=org.id,
        venue="Seminar Hall",
        start_at=datetime.now() + timedelta(days=2),
        end_at=datetime.now() + timedelta(days=2, hours=2),
        capacity=30,
        visibility="public",
        status="approved",
    )
    db.session.add(ev)
    db.session.commit()
    register_for_event(s1, ev)

    login_as(client, "admin@rvce.edu.in", "Admin@123")

    # Reset student password
    res_pw = client.post(
        f"/admin/users/{s1.id}/reset-password",
        data={"new_password": "NewStudent@2026"},
        follow_redirects=True,
    )
    assert res_pw.status_code == 200
    db.session.refresh(s1)
    assert s1.check_password("NewStudent@2026")

    # Add club
    res_club = client.post(
        "/admin/clubs",
        data={"name": "Ashwa Racing", "color": "#EF4444", "description": "Formula Student"},
        follow_redirects=True,
    )
    assert res_club.status_code == 200
    assert Club.query.filter_by(name="Ashwa Racing").first() is not None

    # Export CSV
    csv_res = client.get(f"/admin/reports/export/{ev.id}")
    assert csv_res.status_code == 200
    assert csv_res.mimetype == "text/csv"
    body = csv_res.data.decode("utf-8")
    assert "CSV Export Event" in body
    assert s1.usn in body


def test_csv_export_neutralizes_formula_injection(client, seeded_entities):
    org = seeded_entities["organizer"]
    club = seeded_entities["club"]

    risky_student = User(
        name='=CMD("calc")',
        usn='@SUM(1,1)',
        email="formula@rvce.edu.in",
        role="student",
        department="CSE",
        semester=4,
    )
    risky_student.set_password("Student@123")
    db.session.add(risky_student)

    risky_event = Event(
        title="+1+1 Formula Title",
        description="Testing spreadsheet formula neutralization.",
        category="Workshop",
        club_id=club.id,
        organizer_id=org.id,
        venue="-2+3 Hall",
        start_at=datetime.now() + timedelta(days=3),
        end_at=datetime.now() + timedelta(days=3, hours=2),
        capacity=25,
        visibility="public",
        status="approved",
    )
    db.session.add(risky_event)
    db.session.commit()
    register_for_event(risky_student, risky_event)

    login_as(client, "admin@rvce.edu.in", "Admin@123")
    csv_res = client.get(f"/admin/reports/export/{risky_event.id}")
    assert csv_res.status_code == 200

    rows = list(csv.reader(io.StringIO(csv_res.data.decode("utf-8"))))
    assert len(rows) == 2
    data_row = rows[1]
    assert data_row[1] == "'+1+1 Formula Title"
    assert data_row[4] == "'-2+3 Hall"
    assert data_row[6] == '\'=CMD("calc")'
    assert data_row[7] == "'@SUM(1,1)"
