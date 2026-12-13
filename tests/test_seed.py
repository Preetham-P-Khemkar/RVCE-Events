from app.models import Event, Registration, User, now_ist
from seed import seed_database


def test_seed_creates_100_cse_students_without_exceeding_capacity(app):
    seed_database(app=app, quiet=True)

    # All 3 demo users + 30 earlier students + 100 new CSE students = 133 total
    assert User.query.count() == 133
    assert User.query.filter_by(account_status="pending").count() == 0

    # Spot-check demo accounts remain present & approved
    for demo_email in ("admin@rvce.edu.in", "organizer@rvce.edu.in", "student@rvce.edu.in"):
        u = User.query.filter_by(email=demo_email).first()
        assert u is not None and u.account_status == "approved"

    # Verify 1RV26CS001 .. 1RV26CS100 exist with unique lowercased emails, CSE dept, and hashed Student@123
    new_students = (
        User.query.filter(User.usn.like("1RV26CS%"))
        .order_by(User.usn.asc())
        .all()
    )
    assert len(new_students) == 100
    for idx, stu in enumerate(new_students, start=1):
        expected_usn = f"1RV26CS{idx:03d}"
        assert stu.usn == expected_usn
        assert stu.email == f"{expected_usn.lower()}@rvce.edu.in"
        assert stu.department == "CSE"
        assert stu.account_status == "approved"
        assert stu.is_active is True
        assert stu.check_password("Student@123")
        regs = stu.registrations.all()
        assert 2 <= len(regs) <= 5
        assert all(r.event.status == "approved" for r in regs)

    # Never exceed capacity for any seeded event
    for ev in Event.query.all():
        assert ev.registered_count <= ev.capacity, f"{ev.title} exceeded capacity"

    # Check-ins only recorded on events that have already started
    now = now_ist()
    for reg in Registration.query.filter(Registration.checked_in_at.isnot(None)).all():
        assert reg.status == "registered"
        assert reg.event.start_at <= now
