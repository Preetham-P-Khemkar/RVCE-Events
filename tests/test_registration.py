from datetime import timedelta
from app.extensions import db
from app.models import Event, IST, now_ist
from app.services.checkin_service import process_checkin
from app.services.registration_service import cancel_registration, register_for_event
from tests.conftest import login_as


def test_ist_timezone_consistency(app):
    assert IST.key == "Asia/Kolkata"
    assert now_ist().tzinfo is None


def test_registration_cancellation_and_checkin_time_windows(client, seeded_entities):
    org = seeded_entities["organizer"]
    club = seeded_entities["club"]
    s1 = seeded_entities["student1"]
    s2 = seeded_entities["student2"]
    now = now_ist()

    # 1. Just before start (+1 min): registration & cancellation allowed
    ev_before = Event(
        title="Starting In One Minute",
        description="Event starting in 60 seconds.",
        category="Technical",
        club_id=club.id,
        organizer_id=org.id,
        venue="CSE Lab 1",
        start_at=now + timedelta(minutes=1),
        end_at=now + timedelta(hours=2),
        capacity=1,
        visibility="public",
        status="approved",
    )
    db.session.add(ev_before)
    db.session.commit()

    reg1, _, ok1 = register_for_event(s1, ev_before)
    assert ok1 is True and reg1.status == "registered"
    reg2, _, ok2 = register_for_event(s2, ev_before)
    assert ok2 is True and reg2.status == "waitlisted"

    login_as(client, "student1@rvce.edu.in", "Student@123")
    detail_before = client.get(f"/events/{ev_before.id}")
    assert b"Registration Closed" not in detail_before.data
    assert b"Show My Ticket" in detail_before.data

    ok_cancel, _, promoted = cancel_registration(s1, ev_before)
    assert ok_cancel is True
    assert promoted.user_id == s2.id

    # 2. Just after start (-1 min, ends in +1 hr): registration & cancellation closed, check-in open!
    ev_running = Event(
        title="Running Right Now",
        description="Event started 1 minute ago.",
        category="Cultural",
        club_id=club.id,
        organizer_id=org.id,
        venue="Main Ground",
        start_at=now - timedelta(minutes=1),
        end_at=now + timedelta(hours=1),
        capacity=1,
        visibility="public",
        status="approved",
    )
    db.session.add(ev_running)
    db.session.commit()

    # Simulate s1 registered before start and s2 waitlisted before start
    ev_running.start_at = now + timedelta(minutes=5)
    reg_run_1, _, _ = register_for_event(s1, ev_running)
    reg_run_2, _, _ = register_for_event(s2, ev_running)
    assert reg_run_2.status == "waitlisted"
    # Move start_at to 1 min ago (event now running)
    ev_running.start_at = now - timedelta(minutes=1)
    db.session.commit()

    # Unregistered/new registration blocked
    client.post("/logout")
    login_as(client, "student2@rvce.edu.in", "Student@123")
    detail_waitlisted = client.get(f"/events/{ev_running.id}")
    assert b"Registration Closed" in detail_waitlisted.data

    # Direct POST to register also rejected on server
    ev_open_cap = Event(
        title="Running Open Cap",
        description="Started 1 min ago with free seats.",
        category="Workshop",
        club_id=club.id,
        organizer_id=org.id,
        venue="ISE Hall",
        start_at=now - timedelta(minutes=1),
        end_at=now + timedelta(hours=1),
        capacity=20,
        visibility="public",
        status="approved",
    )
    db.session.add(ev_open_cap)
    db.session.commit()
    _, closed_msg, ok_reg_after = register_for_event(s2, ev_open_cap)
    assert ok_reg_after is False
    assert "closed" in closed_msg.lower()

    # Cancellation after start is blocked so s2 is NOT promoted into running event
    ok_cancel_after, cancel_msg, promoted_after = cancel_registration(s1, ev_running)
    assert ok_cancel_after is False
    assert "started" in cancel_msg.lower()
    assert promoted_after is None
    db.session.refresh(reg_run_1)
    db.session.refresh(reg_run_2)
    assert reg_run_1.status == "registered"
    assert reg_run_2.status == "waitlisted"

    # Check-in stays OPEN while running
    outcome_live, _, checked = process_checkin(reg_run_1.ticket_token, org)
    assert outcome_live == "success"
    assert checked.checked_in_at is not None

    # 3. After end (-1 min): check-in, registration, and cancellation are all closed
    ev_ended = Event(
        title="Already Ended Event",
        description="Ended 1 minute ago.",
        category="Seminar",
        club_id=club.id,
        organizer_id=org.id,
        venue="Seminar Hall",
        start_at=now + timedelta(minutes=10),
        end_at=now + timedelta(minutes=20),
        capacity=10,
        visibility="public",
        status="approved",
    )
    db.session.add(ev_ended)
    db.session.commit()
    reg_end, _, _ = register_for_event(s1, ev_ended)
    ev_ended.start_at = now - timedelta(hours=2)
    ev_ended.end_at = now - timedelta(minutes=1)
    db.session.commit()

    _, _, ok_end_reg = register_for_event(s2, ev_ended)
    assert ok_end_reg is False
    ok_end_cancel, _, _ = cancel_registration(s1, ev_ended)
    assert ok_end_cancel is False
    outcome_ended, msg_ended, _ = process_checkin(reg_end.ticket_token, org)
    assert outcome_ended == "not_confirmed"
    assert "ended" in msg_ended.lower()


def test_capacity_duplicate_and_waitlist_promotion(client, seeded_entities):
    organizer = seeded_entities["organizer"]
    club = seeded_entities["club"]
    s1 = seeded_entities["student1"]
    s2 = seeded_entities["student2"]
    now = now_ist()

    ev = Event(
        title="Limited Workshop",
        description="Only one seat available.",
        category="Workshop",
        club_id=club.id,
        organizer_id=organizer.id,
        venue="ISE Lab",
        start_at=now + timedelta(days=4),
        end_at=now + timedelta(days=4, hours=2),
        capacity=1,
        visibility="public",
        status="approved",
    )
    db.session.add(ev)
    db.session.commit()

    # 1st student gets confirmed seat
    reg1, _, ok1 = register_for_event(s1, ev)
    assert ok1 is True
    assert reg1.status == "registered"

    # Duplicate registration blocked
    _, dup_msg, ok_dup = register_for_event(s1, ev)
    assert ok_dup is False
    assert "already" in dup_msg.lower()

    # 2nd student goes to waitlist, never exceeds capacity
    reg2, _, ok2 = register_for_event(s2, ev)
    assert ok2 is True
    assert reg2.status == "waitlisted"
    assert ev.registered_count == 1
    assert ev.waitlist_count == 1

    # QR endpoint works for owner, 403 for other student
    login_as(client, "student1@rvce.edu.in", "Student@123")
    qr_res = client.get(f"/checkin/qr/{reg1.ticket_token}.png")
    assert qr_res.status_code == 200
    assert qr_res.mimetype == "image/png"

    client.post("/logout")
    login_as(client, "student2@rvce.edu.in", "Student@123")
    forbidden_qr = client.get(f"/checkin/qr/{reg1.ticket_token}.png")
    assert forbidden_qr.status_code == 403

    # When 1st student cancels, 2nd student is automatically promoted
    ok_cancel, _, promoted = cancel_registration(s1, ev)
    assert ok_cancel is True
    assert promoted is not None
    assert promoted.user_id == s2.id
    db.session.refresh(reg2)
    assert reg2.status == "registered"
    assert ev.registered_count == 1
    assert ev.waitlist_count == 0
