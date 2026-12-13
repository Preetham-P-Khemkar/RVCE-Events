import pytest
from app import create_app
from app.extensions import db, limiter
from app.models import Club, User
from config import TestConfig


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        limiter.reset()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seeded_entities(app):
    admin = User(
        name="Admin User",
        usn="RVCEADM01",
        email="admin@rvce.edu.in",
        role="admin",
        department="CSE",
    )
    admin.set_password("Admin@123")

    organizer = User(
        name="Organizer One",
        usn="1RV23CS001",
        email="organizer@rvce.edu.in",
        role="organizer",
        department="CSE",
        semester=6,
    )
    organizer.set_password("Organizer@123")

    organizer_two = User(
        name="Organizer Two",
        usn="1RV23IS002",
        email="organizer2@rvce.edu.in",
        role="organizer",
        department="ISE",
        semester=6,
    )
    organizer_two.set_password("Organizer@123")

    student1 = User(
        name="Student One",
        usn="1RV24CS010",
        email="student1@rvce.edu.in",
        role="student",
        department="CSE",
        semester=4,
    )
    student1.set_password("Student@123")

    student2 = User(
        name="Student Two",
        usn="1RV24EC020",
        email="student2@rvce.edu.in",
        role="student",
        department="ECE",
        semester=4,
    )
    student2.set_password("Student@123")

    club = Club(name="Coding Club", color="#3B82F6", description="Tech club")
    db.session.add_all([admin, organizer, organizer_two, student1, student2, club])
    db.session.commit()

    return {
        "admin": admin,
        "organizer": organizer,
        "organizer_two": organizer_two,
        "student1": student1,
        "student2": student2,
        "club": club,
    }


def login_as(client, identifier: str, password: str):
    return client.post(
        "/login",
        data={"identifier": identifier, "password": password},
        follow_redirects=False,
    )
