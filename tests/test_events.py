from datetime import datetime, timedelta
from app.extensions import db
from app.models import Event
from app.services.event_service import approve_event, archive_past_events, create_event
from tests.conftest import login_as


def test_role_permissions_enforced(client, seeded_entities):
    login_as(client, "student1@rvce.edu.in", "Student@123")
    assert client.get("/events/new").status_code == 403
    assert client.get("/checkin/scanner").status_code == 403
    assert client.get("/admin/approvals").status_code == 403
    assert client.get("/admin/users").status_code == 403

    client.post("/logout")
    login_as(client, "organizer@rvce.edu.in", "Organizer@123")
    assert client.get("/events/new").status_code == 200
    assert client.get("/admin/users").status_code == 403


def test_event_date_validation_and_approval_clash(app, seeded_entities):
    organizer = seeded_entities["organizer"]
    club = seeded_entities["club"]
    now = datetime.now()

    # End before start rejected
    ev, err = create_event(
        {
            "title": "Bad Times",
            "description": "Invalid schedule test description.",
            "category": "Technical",
            "club_id": club.id,
            "venue": "IEM Auditorium",
            "start_at": now + timedelta(days=2, hours=4),
            "end_at": now + timedelta(days=2, hours=2),
            "capacity": 40,
            "visibility": "public",
        },
        organizer,
    )
    assert ev is None
    assert "after start time" in err

    # Past event rejected
    ev_past, err_past = create_event(
        {
            "title": "Past Event",
            "description": "Cannot create event in the past.",
            "category": "Technical",
            "club_id": club.id,
            "venue": "IEM Auditorium",
            "start_at": now - timedelta(days=1),
            "end_at": now - timedelta(hours=20),
            "capacity": 40,
            "visibility": "public",
        },
        organizer,
    )
    assert ev_past is None
    assert "past" in err_past.lower()

    # Organizer creates two overlapping events -> both start as pending
    start = now + timedelta(days=3)
    end = start + timedelta(hours=2)
    ev1, err1 = create_event(
        {
            "title": "First Tech Talk",
            "description": "First approved event at IEM Auditorium.",
            "category": "Technical",
            "club_id": club.id,
            "venue": "IEM Auditorium",
            "start_at": start,
            "end_at": end,
            "capacity": 50,
            "visibility": "public",
        },
        organizer,
    )
    assert err1 is None
    assert ev1.status == "pending"

    ev2, err2 = create_event(
        {
            "title": "Clashing Workshop",
            "description": "Overlapping event at the exact same venue.",
            "category": "Workshop",
            "club_id": club.id,
            "venue": "iem auditorium ",  # case/space insensitive
            "start_at": start + timedelta(minutes=30),
            "end_at": end + timedelta(minutes=30),
            "capacity": 30,
            "visibility": "public",
        },
        organizer,
    )
    assert err2 is None

    ok1, msg1 = approve_event(ev1)
    assert ok1 is True
    assert msg1 is None

    ok2, msg2 = approve_event(ev2)
    assert ok2 is False
    assert "First Tech Talk" in msg2


def test_past_events_auto_archived(app, seeded_entities):
    organizer = seeded_entities["organizer"]
    club = seeded_entities["club"]
    past_ev = Event(
        title="Yesterday Seminar",
        description="Already ended event.",
        category="Seminar",
        club_id=club.id,
        organizer_id=organizer.id,
        venue="CSE Hall",
        start_at=datetime.now() - timedelta(days=2),
        end_at=datetime.now() - timedelta(days=2) + timedelta(hours=2),
        capacity=40,
        visibility="public",
        status="approved",
    )
    db.session.add(past_ev)
    db.session.commit()

    changed = archive_past_events()
    assert changed == 1
    db.session.refresh(past_ev)
    assert past_ev.status == "archived"
