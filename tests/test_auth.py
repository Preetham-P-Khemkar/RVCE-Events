from app.extensions import db
from app.models import User
from tests.conftest import login_as


def test_login_with_email_and_usn(client, seeded_entities):
    res = login_as(client, "student1@rvce.edu.in", "Student@123")
    assert res.status_code == 302

    client.post("/logout", follow_redirects=False)

    res_usn = login_as(client, "1RV24CS010", "Student@123")
    assert res_usn.status_code == 302


def test_invalid_login_generic_message_and_lockout(client, seeded_entities):
    for _ in range(5):
        res = login_as(client, "student1@rvce.edu.in", "WrongPassword")
        assert res.status_code == 401
        assert b"Invalid credentials" in res.data

    # 6th attempt in the same minute triggers rate limit lockout
    locked = login_as(client, "student1@rvce.edu.in", "WrongPassword")
    assert locked.status_code == 429
    assert b"Too many failed login attempts" in locked.data


def test_student_registration_domain_enforcement(client, seeded_entities):
    bad = client.post(
        "/register",
        data={
            "name": "External Person",
            "usn": "1RV24CS099",
            "department": "CSE",
            "semester": "4",
            "email": "person@gmail.com",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
    )
    assert bad.status_code == 200
    assert b"rvce.edu.in" in bad.data
    assert User.query.filter_by(email="person@gmail.com").first() is None

    good = client.post(
        "/register",
        data={
            "name": "Valid Student",
            "usn": "1RV24CS099",
            "department": "CSE",
            "semester": "4",
            "email": "valid.student@rvce.edu.in",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
        follow_redirects=False,
    )
    assert good.status_code == 200
    assert b"Waiting for admin approval" in good.data
    user = User.query.filter_by(email="valid.student@rvce.edu.in").first()
    assert user is not None
    assert user.role == "student"
    assert user.account_status == "pending"
    assert user.is_active is False
    assert user.check_password("Password@123")


def test_pending_user_blocked_and_approved_can_login(client, seeded_entities):
    client.post(
        "/register",
        data={
            "name": "Pending Student",
            "usn": "1RV24CS198",
            "department": "CSE",
            "semester": "4",
            "email": "pending.student@rvce.edu.in",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
    )
    pending = User.query.filter_by(email="pending.student@rvce.edu.in").first()
    assert pending is not None and not pending.is_active

    # Not logged in automatically after registering
    assert client.get("/", follow_redirects=False).status_code == 302

    # Wrong password at login still shows generic "Invalid credentials"
    bad_pw = login_as(client, "pending.student@rvce.edu.in", "WrongPass999")
    assert bad_pw.status_code == 401
    assert b"Invalid credentials" in bad_pw.data
    assert b"Waiting for admin approval" not in bad_pw.data

    # Correct password shows Waiting for admin approval and does not start session
    right_pw = login_as(client, "pending.student@rvce.edu.in", "Password@123")
    assert right_pw.status_code == 403
    assert b"Waiting for admin approval" in right_pw.data
    assert client.get("/", follow_redirects=False).status_code == 302

    # Even if a session cookie references a pending user ID, load_user & is_active block access
    with client.session_transaction() as sess:
        sess["_user_id"] = str(pending.id)
    assert client.get("/", follow_redirects=False).status_code == 302

    # Only admin can approve; student/organizer receive 403
    login_as(client, "organizer@rvce.edu.in", "Organizer@123")
    assert client.post(f"/admin/users/{pending.id}/approve").status_code == 403
    assert client.post(f"/admin/users/{pending.id}/reject").status_code == 403
    assert client.post("/admin/users/requests/approve-all").status_code == 403
    client.post("/logout")

    # Admin approves user -> user can now log in and open dashboard
    login_as(client, "admin@rvce.edu.in", "Admin@123")
    approve_res = client.post(f"/admin/users/{pending.id}/approve", follow_redirects=True)
    assert approve_res.status_code == 200
    db.session.refresh(pending)
    assert pending.account_status == "approved"
    assert pending.is_active is True
    client.post("/logout")

    ok_login = login_as(client, "pending.student@rvce.edu.in", "Password@123")
    assert ok_login.status_code == 302
    assert client.get("/", follow_redirects=False).status_code == 200


def test_admin_reject_deletes_request_and_approve_all(client, seeded_entities):
    for idx in (1, 2):
        client.post(
            "/register",
            data={
                "name": f"Req Student {idx}",
                "usn": f"1RV24CS18{idx}",
                "department": "ISE",
                "semester": "4",
                "email": f"req{idx}@rvce.edu.in",
                "password": "Password@123",
                "confirm_password": "Password@123",
            },
        )
    u1 = User.query.filter_by(email="req1@rvce.edu.in").first()
    u2 = User.query.filter_by(email="req2@rvce.edu.in").first()
    assert u1 is not None and u2 is not None

    login_as(client, "admin@rvce.edu.in", "Admin@123")
    rej = client.post(f"/admin/users/{u1.id}/reject", follow_redirects=True)
    assert rej.status_code == 200
    assert User.query.filter_by(email="req1@rvce.edu.in").first() is None
    client.post("/logout")

    # Rejected USN and email can be used to register again
    re_reg = client.post(
        "/register",
        data={
            "name": "Req Student One Reloaded",
            "usn": "1RV24CS181",
            "department": "ISE",
            "semester": "4",
            "email": "req1@rvce.edu.in",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
    )
    assert re_reg.status_code == 200
    assert User.query.filter_by(email="req1@rvce.edu.in").first() is not None

    # Approve All approves remaining pending accounts
    login_as(client, "admin@rvce.edu.in", "Admin@123")
    bulk = client.post("/admin/users/requests/approve-all", follow_redirects=True)
    assert bulk.status_code == 200
    assert User.query.filter_by(account_status="pending").count() == 0
