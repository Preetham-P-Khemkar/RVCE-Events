import calendar
import os
import random
import secrets
from datetime import date, datetime, time, timedelta
from PIL import Image, ImageDraw, ImageFilter

from app import create_app
from app.extensions import db
from app.models import Club, Event, Registration, User, now_ist
from config import Config

FIRST_NAMES_100 = [
    "Aarav", "Aditi", "Akash", "Ananya", "Anirudh", "Arjun", "Bhavana", "Chaitanya",
    "Darshan", "Deepak", "Deeksha", "Gaurav", "Harini", "Ishaan", "Keerthana", "Kiran",
    "Lakshmi", "Madhav", "Meghana", "Niharika", "Omkar", "Pallavi", "Raghav", "Sahana",
    "Tarun",
]

LAST_NAMES_100 = [
    "Bhat", "Desai", "Gowda", "Hegde", "Iyer", "Joshi", "Kamath", "Kulkarni",
    "Menon", "Murthy", "Nair", "Nayak", "Patil", "Prasad", "Rao", "Reddy",
    "Sharma", "Shenoy", "Shetty", "Verma",
]


def shift_month_day(base: date, month_offset: int, day: int) -> date:
    """Return a valid date in (base month + month_offset) clamped to month length."""
    total_months = (base.year * 12 + (base.month - 1)) + month_offset
    year = total_months // 12
    month = (total_months % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, max_day))


def generate_default_covers(app, force: bool = False) -> dict:
    """Create rich editorial dusk-harmonized PNG covers for each category."""
    covers_dir = os.path.join(app.static_folder, "img", "covers")
    os.makedirs(covers_dir, exist_ok=True)

    palettes = {
        "Technical": ((16, 17, 52), (35, 28, 110), (96, 165, 250)),
        "Cultural": ((36, 14, 46), (112, 26, 68), (244, 114, 182)),
        "Sports": ((12, 34, 40), (16, 102, 78), (52, 211, 153)),
        "Workshop": ((28, 18, 60), (88, 46, 158), (167, 139, 250)),
        "Seminar": ((40, 22, 26), (130, 74, 34), (251, 191, 36)),
        "Placement": ((14, 24, 48), (16, 86, 116), (34, 211, 238)),
    }

    paths = {}
    for idx, (category, (c1, c2, accent)) in enumerate(palettes.items()):
        filename = f"{category.lower()}.png"
        full_path = os.path.join(covers_dir, filename)
        if force or not os.path.exists(full_path):
            size = 480
            img = Image.new("RGB", (size, size))
            draw = ImageDraw.Draw(img)
            for y in range(size):
                t = y / (size - 1)
                r = int(c1[0] * (1 - t) + c2[0] * t)
                g = int(c1[1] * (1 - t) + c2[1] * t)
                b = int(c1[2] * (1 - t) + c2[2] * t)
                draw.line([(0, y), (size, y)], fill=(r, g, b))

            # Soft glowing ambient orb layer
            glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            gdraw = ImageDraw.Draw(glow)
            gdraw.ellipse([180, -60, 520, 280], fill=(accent[0], accent[1], accent[2], 145))
            gdraw.ellipse([-90, 230, 250, 540], fill=(215, 38, 30, 85))
            glow = glow.filter(ImageFilter.GaussianBlur(58))
            img = Image.alpha_composite(img.convert("RGBA"), glow)

            # Crisp geometric overlay per category
            overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            odraw = ImageDraw.Draw(overlay)
            for step in range(40, size, 64):
                odraw.line([(step, 0), (step, size)], fill=(255, 255, 255, 16), width=1)
                odraw.line([(0, step), (size, step)], fill=(255, 255, 255, 16), width=1)

            if category == "Technical":
                odraw.rounded_rectangle([84, 84, 396, 396], radius=48, outline=(accent[0], accent[1], accent[2], 160), width=4)
                odraw.rounded_rectangle([148, 148, 332, 332], radius=28, outline=(255, 255, 255, 190), width=3)
                odraw.ellipse([212, 212, 268, 268], fill=(255, 255, 255, 210))
            elif category == "Cultural":
                odraw.arc([70, 70, 410, 410], start=20, end=230, fill=(255, 255, 255, 190), width=6)
                odraw.arc([120, 120, 360, 360], start=170, end=350, fill=(accent[0], accent[1], accent[2], 210), width=6)
                odraw.ellipse([210, 210, 270, 270], fill=(accent[0], accent[1], accent[2], 210))
            elif category == "Sports":
                odraw.ellipse([96, 96, 384, 384], outline=(255, 255, 255, 185), width=5)
                odraw.line([(96, 240), (384, 240)], fill=(accent[0], accent[1], accent[2], 190), width=4)
                odraw.arc([150, 96, 330, 384], start=270, end=90, fill=(accent[0], accent[1], accent[2], 170), width=4)
            elif category == "Workshop":
                odraw.polygon([(240, 78), (392, 344), (88, 344)], outline=(255, 255, 255, 190), width=4)
                odraw.polygon([(240, 150), (336, 314), (144, 314)], outline=(accent[0], accent[1], accent[2], 210), width=4)
            elif category == "Seminar":
                for r_off in (70, 120, 170):
                    odraw.ellipse([240 - r_off, 240 - r_off, 240 + r_off, 240 + r_off], outline=(accent[0], accent[1], accent[2], 160), width=3)
                odraw.ellipse([222, 222, 258, 258], fill=(255, 255, 255, 220))
            else:  # Placement
                odraw.line([(80, 340), (190, 240), (265, 285), (400, 130)], fill=(255, 255, 255, 220), width=6)
                odraw.ellipse([384, 114, 416, 146], fill=(accent[0], accent[1], accent[2], 240))

            final_img = Image.alpha_composite(img, overlay).convert("RGB")
            final_img.save(full_path, format="PNG")
        paths[category] = f"img/covers/{filename}"
    return paths


def seed_database(app=None, config_class=Config, quiet: bool = False):
    if app is None:
        app = create_app(config_class)
    with app.app_context():
        db.drop_all()
        db.create_all()

        cover_paths = generate_default_covers(app)

        # 1. Core Demo Accounts
        admin = User(
            name="Dr. Kavitha Rao",
            usn="RVCEADM01",
            email="admin@rvce.edu.in",
            role="admin",
            account_status="approved",
            department="CSE",
            semester=None,
        )
        admin.set_password("Admin@123")

        organizer = User(
            name="Aarav Sharma",
            usn="1RV23CS001",
            email="organizer@rvce.edu.in",
            role="organizer",
            account_status="approved",
            department="CSE",
            semester=6,
        )
        organizer.set_password("Organizer@123")

        demo_student = User(
            name="Diya Nair",
            usn="1RV24CS042",
            email="student@rvce.edu.in",
            role="student",
            account_status="approved",
            department="CSE",
            semester=4,
        )
        demo_student.set_password("Student@123")

        db.session.add_all([admin, organizer, demo_student])
        db.session.flush()

        # 2. 30 Fictional Students across the 10 RVCE departments
        student_names = [
            "Rohan Kulkarni", "Ananya Deshmukh", "Karthik Hegde", "Sneha Bhat",
            "Vikram Joshi", "Meera Iyer", "Pranav Shetty", "Aditi Kamath",
            "Siddharth Menon", "Neha Gowda", "Arjun Pai", "Pooja Murthy",
            "Nikhil Verma", "Shreya Patil", "Varun Reddy", "Tanvi Kulkarni",
            "Devansh Rao", "Ishita Krishnan", "Rahul Nayak", "Kavya Shenoy",
            "Abhishek Jain", "Riya Kapoor", "Samarth Acharya", "Divya Suresh",
            "Tejaswini Prasad", "Manav Agarwal", "Nandini Mohan", "Harsha Prasad",
            "Akshata Desai", "Yashwanth Kumar",
        ]
        departments = Config.DEPARTMENTS
        students = [demo_student]

        for idx, full_name in enumerate(student_names, start=1):
            dept = departments[(idx - 1) % len(departments)]
            dept_code = dept[:2].upper() if len(dept) >= 2 else "RV"
            usn = f"1RV24{dept_code}{idx:03d}"
            slug = full_name.lower().replace(" ", ".")
            student = User(
                name=full_name,
                usn=usn,
                email=f"{slug}@rvce.edu.in",
                role="student",
                account_status="approved",
                department=dept,
                semester=((idx - 1) % 8) + 1,
            )
            student.set_password("Student@123")
            students.append(student)
            db.session.add(student)

        # 2b. 100 Approved Demo CSE Students (1RV26CS001 to 1RV26CS100)
        students_100 = []
        for idx in range(1, 101):
            usn = f"1RV26CS{idx:03d}"
            first = FIRST_NAMES_100[(idx - 1) % len(FIRST_NAMES_100)]
            last = LAST_NAMES_100[((idx - 1) // len(FIRST_NAMES_100) + (idx - 1) * 3) % len(LAST_NAMES_100)]
            stu = User(
                name=f"{first} {last}",
                usn=usn,
                email=f"{usn.lower()}@rvce.edu.in",
                role="student",
                account_status="approved",
                department="CSE",
                semester=((idx - 1) % 4) + 1,
            )
            stu.set_password("Student@123")
            students_100.append(stu)
            db.session.add(stu)

        db.session.flush()

        # 3. 5 Sample Clubs
        clubs_data = [
            ("RV QuizCorp", "#F59E0B", "Official quizzing society of RVCE hosting tech, pop-culture, and general quizzes."),
            ("Footprints", "#EC4899", "RVCE's premier dance collective celebrating contemporary, hip-hop, and classical styles."),
            ("CARV", "#10B981", "Centre for Arts and Theatre at RVCE — drama, street plays, and stagecraft."),
            ("Alaap", "#8B5CF6", "Music club of RVCE bringing acoustic jams, Indian classical, and band nights."),
            ("Coding Club", "#3B82F6", "Competitive programming, hackathons, open-source sprints, and developer workshops."),
        ]
        clubs = {}
        for name, color, desc in clubs_data:
            club = Club(name=name, color=color, description=desc)
            db.session.add(club)
            clubs[name] = club
        db.session.flush()

        # 4. 20 Sample Events across last month (-1), this month (0), and next month (+1)
        now = now_ist()
        today = now.date()
        base_lat = Config.CAMPUS_LAT
        base_lng = Config.CAMPUS_LNG

        event_specs = [
            # Last month (archived)
            (-1, 5, 10, 0, 2, "QuizCorp Prelims", "General & tech trivia prelims open to all branches.", "Cultural", "RV QuizCorp", "IEM Auditorium", 80, "public"),
            (-1, 11, 14, 0, 3, "Git & Open Source Sprint", "Hands-on session on Git workflows, pull requests, and open-source issues.", "Workshop", "Coding Club", "CSE Seminar Hall", 60, "college"),
            (-1, 17, 16, 30, 2, "Alaap Monsoon Jam", "Unplugged acoustic evening featuring student vocalists and bands.", "Cultural", "Alaap", "Open Air Theatre", 120, "public"),
            (-1, 23, 9, 30, 3, "Placement Prep: Systems Design", "Senior alumni walk through scalable backend design interviews.", "Placement", "Coding Club", "Main Auditorium", 150, "college"),
            (-1, 27, 15, 0, 2, "CARV Improv Workshop", "Theatre warmups, voice modulation, and spontaneous scene work.", "Workshop", "CARV", "Biotech Seminar Hall", 40, "college"),

            # This month (mix of past archived + upcoming approved + 2 pending)
            (0, max(1, today.day - 6) if today.day > 6 else 1, 10, 0, 2, "Embedded Systems Bootcamp", "Microcontroller interfacing and RTOS fundamentals for beginners.", "Technical", "Coding Club", "ECE Lab 2", 45, "college"),
            (0, today.day, 15, 0, 2, "Under the Peepal Tree", "Storytelling, poetry slam, and acoustic music beneath the iconic campus tree.", "Cultural", "CARV", "Peepal Tree Quadrangle", 100, "public"),
            (0, today.day, 17, 30, 2, "CodeSprint DSA Challenge", "90-minute timed algorithmic coding contest for all semesters.", "Technical", "Coding Club", "CSE Lab Complex", 60, "college"),
            (0, min(28, today.day + 2) if today.day <= 26 else 28, 9, 30, 3, "Placement Talk: Cloud & AI Careers", "Industry engineering leads share hiring trends, portfolios, and resume tips.", "Placement", "Coding Club", "Main Auditorium", 180, "public"),
            (0, min(28, today.day + 4) if today.day <= 24 else 27, 14, 0, 3, "Footprints Street Dance Jam", "High-energy freestyle cyphers and choreography showcase.", "Cultural", "Footprints", "Quadrangle Stage", 90, "public"),
            (0, min(28, today.day + 5) if today.day <= 23 else 26, 10, 0, 6, "RVCE 24-Hour Hackathon", "Build campus-impact software prototypes in teams of 2-4 with mentor reviews.", "Technical", "Coding Club", "Innovation Centre", 10, "public"),
            (0, min(28, today.day + 8) if today.day <= 20 else 25, 16, 0, 2, "Inter-Dept Basketball Cup", "Knockout campus basketball clash between engineering departments.", "Sports", "Footprints", "RVCE Basketball Court", 50, "public"),
            (0, min(28, today.day + 10) if today.day <= 18 else 24, 11, 0, 2, "Aerospace Design Symposium", "Guest lecture on UAV aerodynamics and propulsion testing.", "Seminar", "RV QuizCorp", "Aerospace Block Hall", 75, "college"),
            (0, min(28, today.day + 12) if today.day <= 16 else 22, 15, 0, 2, "QuizCorp Mega Finals", "Flagship buzzer round featuring top 6 teams from campus prelims.", "Cultural", "RV QuizCorp", "IEM Auditorium", 120, "public"),
            (0, min(28, today.day + 14) if today.day <= 14 else 21, 14, 30, 2, "UI/UX Liquid Glass Lab", "Hands-on design workshop crafting modern accessible interfaces.", "Workshop", "Coding Club", "ISE Seminar Hall", 40, "college"),

            # Next month (upcoming)
            (1, 3, 10, 0, 4, "8th Mile Kickoff", "Grand cultural and technical fest curtain-raiser with club parades and DJ night.", "Cultural", "CARV", "Main Ground", 300, "public"),
            (1, 7, 18, 0, 3, "FLARE Cultural Night", "Annual spotlight for dance, drama, and live music ensembles at RVCE.", "Cultural", "Footprints", "Main Auditorium", 250, "public"),
            (1, 12, 10, 0, 3, "Biotech Innovation Seminar", "Research talks on bioinformatics, CRISPR workflows, and lab careers.", "Seminar", "RV QuizCorp", "Biotech Seminar Hall", 70, "college"),
            (1, 18, 14, 0, 3, "Mock Interview Marathon", "1-on-1 technical and HR mock interviews hosted with final-year mentors.", "Placement", "Coding Club", "Placement Cell", 50, "college"),
            (1, 22, 16, 0, 3, "Alaap Acoustic Evening", "Sunset concert celebrating indie compositions and classical fusion.", "Cultural", "Alaap", "Open Air Theatre", 140, "public"),
        ]

        created_events = []
        for idx, (m_off, day_num, hr, mn, dur_hrs, title, desc, cat, club_name, venue, cap, vis) in enumerate(event_specs):
            ev_date = shift_month_day(today, m_off, day_num)
            start_dt = datetime.combine(ev_date, time(hr, mn))
            end_dt = start_dt + timedelta(hours=dur_hrs)

            # Determine status dynamically
            if end_dt < now:
                status = "archived"
            elif title in ("UI/UX Liquid Glass Lab", "Biotech Innovation Seminar"):
                status = "pending"
            else:
                status = "approved"

            # Slight coordinate jitter around campus center so map markers feel distinct
            lat = round(base_lat + ((idx % 5) - 2) * 0.00035, 6)
            lng = round(base_lng + ((idx % 4) - 1.5) * 0.00035, 6)

            ev = Event(
                title=title,
                description=f"{desc}\n\nNote: Demo event data created for RVCE Events assignment.",
                category=cat,
                club_id=clubs[club_name].id,
                organizer_id=organizer.id,
                venue=venue,
                lat=lat,
                lng=lng,
                start_at=start_dt,
                end_at=end_dt,
                capacity=cap,
                visibility=vis,
                status=status,
                cover_path=cover_paths[cat],
            )
            db.session.add(ev)
            created_events.append(ev)

        db.session.flush()

        # 5. Seed Realistic Registrations, Check-ins, and Waitlists
        rng = random.Random(42)
        for ev in created_events:
            if ev.status == "pending":
                continue

            if ev.title == "RVCE 24-Hour Hackathon":
                # Capacity 10: register 10 students + 3 waitlisted (including demo_student on waitlist!)
                pool = [s for s in students if s.id != demo_student.id][:12]
                for i, stu in enumerate(pool):
                    reg_status = "registered" if i < 10 else "waitlisted"
                    db.session.add(
                        Registration(
                            user_id=stu.id,
                            event_id=ev.id,
                            status=reg_status,
                            ticket_token=secrets.token_urlsafe(24),
                            registered_at=now - timedelta(days=2, hours=12 - i),
                        )
                    )
                db.session.add(
                    Registration(
                        user_id=demo_student.id,
                        event_id=ev.id,
                        status="waitlisted",
                        ticket_token=secrets.token_urlsafe(24),
                        registered_at=now - timedelta(hours=3),
                    )
                )
                continue

            sample_count = min(len(students) - 1, rng.randint(8, 18))
            chosen = rng.sample([s for s in students if s.id != demo_student.id], sample_count)
            for s_idx, stu in enumerate(chosen):
                checked_at = None
                if ev.status == "archived" and s_idx % 4 != 0:
                    checked_at = ev.start_at + timedelta(minutes=15 + s_idx)
                db.session.add(
                    Registration(
                        user_id=stu.id,
                        event_id=ev.id,
                        status="registered",
                        ticket_token=secrets.token_urlsafe(24),
                        registered_at=ev.start_at - timedelta(days=3, hours=s_idx),
                        checked_in_at=checked_at,
                    )
                )

            # Register demo student on a few key events
            if ev.title in (
                "Under the Peepal Tree",
                "Placement Talk: Cloud & AI Careers",
                "8th Mile Kickoff",
                "QuizCorp Prelims",
            ):
                checked_at = ev.start_at + timedelta(minutes=10) if ev.status == "archived" else None
                db.session.add(
                    Registration(
                        user_id=demo_student.id,
                        event_id=ev.id,
                        status="registered",
                        ticket_token=secrets.token_urlsafe(24),
                        registered_at=ev.start_at - timedelta(days=2),
                        checked_in_at=checked_at,
                    )
                )

        db.session.flush()

        # 5b. Register each of the 100 new CSE students for 2 to 5 random approved events
        rng_100 = random.Random(2026)
        approved_events = [ev for ev in created_events if ev.status == "approved"]
        active_counts = {
            ev.id: Registration.query.filter_by(event_id=ev.id, status="registered").count()
            for ev in approved_events
        }

        for stu in students_100:
            k = rng_100.randint(2, min(5, len(approved_events)))
            chosen_events = rng_100.sample(approved_events, k)
            for ev in chosen_events:
                if active_counts[ev.id] < ev.capacity:
                    reg_status = "registered"
                    active_counts[ev.id] += 1
                else:
                    reg_status = "waitlisted"

                checked_at = None
                if reg_status == "registered" and ev.start_at <= now and rng_100.random() < 0.6:
                    checked_at = min(now, ev.start_at + timedelta(minutes=rng_100.randint(5, 45)))

                db.session.add(
                    Registration(
                        user_id=stu.id,
                        event_id=ev.id,
                        status=reg_status,
                        ticket_token=secrets.token_urlsafe(24),
                        registered_at=now - timedelta(days=rng_100.randint(1, 5), hours=rng_100.randint(0, 12)),
                        checked_in_at=checked_at,
                    )
                )

        db.session.commit()

        if not quiet:
            print("=" * 56)
            print("RVCE Events database seeded successfully! (Demo data)")
            print("=" * 56)
            print("Demo Logins:")
            print("  Admin     : admin@rvce.edu.in     / Admin@123")
            print("  Organizer : organizer@rvce.edu.in / Organizer@123")
            print("  Student   : student@rvce.edu.in   / Student@123")
            print("  100 CSE Students: 1rv26cs001@rvce.edu.in .. 1rv26cs100@rvce.edu.in / Student@123")
            print(f"Users: {User.query.count()} | Clubs: {Club.query.count()} | Events: {Event.query.count()} | Registrations: {Registration.query.count()}")
            print("=" * 56)


if __name__ == "__main__":
    seed_database()
