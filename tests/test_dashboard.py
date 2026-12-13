from datetime import timedelta
from app.extensions import db
from app.models import Event, Registration, User, now_ist
from app.services.registration_service import register_for_event
from tests.conftest import login_as


def test_student_dashboard_hides_admin_stats_and_shows_empty_tickets(client, seeded_entities):
    org = seeded_entities["organizer"]
    club = seeded_entities["club"]
    now = now_ist()

    next_ev = Event(
        title="Campus Dusk Keynote",
        description="Upcoming campus keynote for students.",
        category="Seminar",
        club_id=club.id,
        organizer_id=org.id,
        venue="Main Auditorium",
        start_at=now + timedelta(hours=5),
        end_at=now + timedelta(hours=7),
        capacity=100,
        visibility="public",
        status="approved",
    )
    db.session.add(next_ev)
    db.session.commit()

    login_as(client, "student1@rvce.edu.in", "Student@123")
    res = client.get("/")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    # Must NOT expose admin statistics or department chart to students
    assert "Registrations by Department" not in html
    assert "Check-ins Recorded" not in html
    assert "Pending Event Approvals" not in html
    assert "Seats Filled" not in html

    # Student with 0 registrations sees next campus event hero + Register + empty tickets
    assert "Up Next on Campus" in html
    assert "Campus Dusk Keynote" in html
    assert "Register" in html
    assert "No tickets yet" in html
    assert "This Week on Campus" in html


def test_admin_dashboard_pending_first_and_sorted_departments(client, seeded_entities):
    org = seeded_entities["organizer"]
    club = seeded_entities["club"]
    s1 = seeded_entities["student1"]  # CSE
    s2 = seeded_entities["student2"]  # ECE
    now = now_ist()

    extra_cse = User(
        name="CSE Extra",
        usn="1RV24CS099",
        email="cse.extra@rvce.edu.in",
        role="student",
        department="CSE",
        semester=4,
    )
    extra_cse.set_password("Student@123")
    db.session.add(extra_cse)

    approved_ev = Event(
        title="Approved Upcoming Talk",
        description="Approved event for admin dashboard.",
        category="Technical",
        club_id=club.id,
        organizer_id=org.id,
        venue="CSE Hall",
        start_at=now + timedelta(days=1),
        end_at=now + timedelta(days=1, hours=2),
        capacity=60,
        visibility="public",
        status="approved",
    )
    pending_ev = Event(
        title="Pending Review Fest",
        description="Pending organizer submission.",
        category="Cultural",
        club_id=club.id,
        organizer_id=org.id,
        venue="Quadrangle",
        start_at=now + timedelta(days=2),
        end_at=now + timedelta(days=2, hours=2),
        capacity=80,
        visibility="public",
        status="pending",
    )
    db.session.add_all([approved_ev, pending_ev])
    db.session.commit()

    # 2 CSE registrations vs 1 ECE registration -> CSE must appear before ECE
    register_for_event(s1, approved_ev)
    register_for_event(extra_cse, approved_ev)
    register_for_event(s2, approved_ev)

    login_as(client, "admin@rvce.edu.in", "Admin@123")
    res = client.get("/")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    assert "Pending Event Approvals" in html
    assert "Pending Review Fest" in html
    assert html.index("Pending Event Approvals") < html.index("Upcoming Events</h2>")

    # Department chart sorted high to low (CSE=2 before ECE=1)
    chart_section = html[html.index("Registrations by Department"):]
    assert chart_section.index("CSE") < chart_section.index("ECE")
