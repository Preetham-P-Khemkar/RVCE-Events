from datetime import datetime, timedelta
from app.extensions import db
from app.models import Event
from app.services.checkin_service import process_checkin
from app.services.registration_service import register_for_event


def test_checkin_success_duplicate_invalid_and_ownership(app, seeded_entities):
    org1 = seeded_entities["organizer"]
    org2 = seeded_entities["organizer_two"]
    s1 = seeded_entities["student1"]
    s2 = seeded_entities["student2"]
    club = seeded_entities["club"]

    ev = Event(
        title="Checkin Verification Event",
        description="Testing single check-in and duplicate prevention.",
        category="Technical",
        club_id=club.id,
        organizer_id=org1.id,
        venue="Main Auditorium",
        start_at=datetime.now() + timedelta(hours=2),
        end_at=datetime.now() + timedelta(hours=4),
        capacity=1,
        visibility="public",
        status="approved",
    )
    db.session.add(ev)
    db.session.commit()

    reg1, _, _ = register_for_event(s1, ev)
    reg2, _, _ = register_for_event(s2, ev)  # waitlisted

    # Invalid token
    outcome_inv, _, _ = process_checkin("not-a-real-token", org1)
    assert outcome_inv == "invalid"

    # Waitlisted attendee cannot check in
    outcome_wl, _, _ = process_checkin(reg2.ticket_token, org1)
    assert outcome_wl == "not_confirmed"

    # Different organizer forbidden
    outcome_forb, _, _ = process_checkin(reg1.ticket_token, org2)
    assert outcome_forb == "forbidden"

    # First valid check-in succeeds
    outcome_ok, _, checked_reg = process_checkin(reg1.ticket_token, org1)
    assert outcome_ok == "success"
    assert checked_reg.checked_in_at is not None
    first_ts = checked_reg.checked_in_at

    # Duplicate check-in blocked
    outcome_dup, msg_dup, _ = process_checkin(reg1.ticket_token, org1)
    assert outcome_dup == "duplicate"
    assert "Already checked in" in msg_dup
    db.session.refresh(reg1)
    assert reg1.checked_in_at == first_ts
