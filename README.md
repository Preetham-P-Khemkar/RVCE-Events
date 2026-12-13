# RVCE Events

A full-stack campus event management portal for **RV College of Engineering (RVCE), Bengaluru**, built with Flask, SQLite, Jinja2, and a custom **"Campus at Dusk" Liquid Glass** design system.

> **Disclaimer:** Student assignment project. Not an official RVCE portal. All seeded student names, USNs, clubs, event dates, venues, and descriptions are invented demo data. Please verify the default campus coordinates (`12.9237, 77.4987` in `config.py` / `.env.example`) on a map before deploying.

---

## Quick Start (Fresh Machine)

```bash
# 1. Clone the repository and enter the folder
git clone <your-repo-url>
cd rvce-events

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 3. Install pinned dependencies
pip install -r requirements.txt

# 4. Copy environment defaults (debug mode is OFF by default)
cp .env.example .env

# 5. Seed the SQLite database with demo data
python seed.py

# 6. Run the server (http://127.0.0.1:5000)
python run.py
```

To enable Flask debug reloader during local development only, set `FLASK_DEBUG=1` in `.env`. Never enable `FLASK_DEBUG=1` in shared or production environments.

To run the automated test suite (`17` tests, `0` warnings):

```bash
python -m pytest -v
```

---

## Demo Logins

| Role | Email | Password | Capabilities |
|---|---|---|---|
| **Admin** | `admin@rvce.edu.in` | `Admin@123` | Approve/reject events & student account requests, manage users/password resets/clubs, reports & sanitized CSV export |
| **Organizer** | `organizer@rvce.edu.in` | `Organizer@123` | Create/edit own events (submitted as `pending`), view attendees, check attendees in via QR scanner or roster |
| **Student** | `student@rvce.edu.in` | `Student@123` | Browse/search (`Ctrl+K`), Month/Week/List calendar, register/waitlist, flip perforated QR tickets, cancel before start |
| **100 CSE Batch** | `1rv26cs001@rvce.edu.in` .. `1rv26cs100@rvce.edu.in` | `Student@123` | Pre-approved 2026 CSE demo students (`1RV26CS001`–`1RV26CS100`), each seeded into 2–5 random approved events |

---

## Account Approval Flow

1. Self-registered student accounts via `/register` are created with `account_status = "pending"` and are **not** signed in automatically — they immediately see a **Waiting for admin approval** screen (`auth/pending.html`).
2. Attempting to sign in while `pending` only shows the waiting screen when the **password is correct** (`403`); an incorrect password keeps the generic `"Invalid credentials"` error (`401`) and lockout counter so account status is never leaked.
3. Server-side access is enforced through `User.is_active` and `load_user`, ensuring no session or `"Remember me"` cookie can access protected routes while `account_status != "approved"`.
4. Admins review pending accounts under **Users → Account requests** (with count badges on both the sidebar and tab): they can **Approve**, **Approve All**, or confirm **Reject** (which deletes the pending record so the USN and email can register again).
5. All demo, seeded, and admin-created accounts start as `approved`.

---

## Screenshots

| Desktop Login (`1440px`) | Student Dashboard (`1440px`) |
|---|---|
| ![Desktop Login](docs/screenshots/login_desktop.png) | ![Student Dashboard](docs/screenshots/dashboard_student.png) |

| Admin Dashboard (`1440px`) | Cover-Led Events List (`1440px`) |
|---|---|
| ![Admin Dashboard](docs/screenshots/dashboard_admin.png) | ![Events List](docs/screenshots/events_desktop.png) |

| Event Detail (`1440px`) | Mobile Event Detail (`390px`) |
|---|---|
| ![Desktop Event Detail](docs/screenshots/event_detail_desktop.png) | ![Mobile Event Detail](docs/screenshots/student_event_detail_mobile.png) |

| Desktop Calendar (`1440px`) | Mobile Calendar (`390px`) |
|---|---|
| ![Desktop Calendar](docs/screenshots/calendar_desktop.png) | ![Mobile Calendar](docs/screenshots/calendar_mobile.png) |

| Flippable QR Ticket (`1440px`) | Mobile Admin Reports Card Table (`390px`) |
|---|---|
| ![Flipped QR Ticket](docs/screenshots/tickets_qr_desktop.png) | ![Mobile Admin Reports](docs/screenshots/admin_reports_mobile.png) |

| Admin Account Requests (`1440px`) | Custom Flatpickr & Select Form (`1440px`) |
|---|---|
| ![Admin Account Requests](docs/screenshots/admin_account_requests.png) | ![Event Form Flatpickr](docs/screenshots/event_form_flatpickr.png) |

---

## Project Folder Structure

```text
.
├── app/
│   ├── __init__.py          # App factory (create_app), extensions, context processors, 403/404/500 handlers
│   ├── extensions.py        # SQLAlchemy, Flask-Login, CSRFProtect, Flask-Limiter instances
│   ├── models.py            # IST clock (now_ist), User, Club, Event, and Registration models
│   ├── forms.py             # Flask-WTF forms, validators, and WTForms SelectChoice helper
│   ├── decorators.py        # Server-side RBAC (@role_required, @admin_required, @organizer_or_admin_required)
│   ├── services/            # Business rules isolated from Flask HTTP routes
│   │   ├── auth_service.py          # Email/USN login, role redirect, @rvce.edu.in registration
│   │   ├── calendar_service.py      # Monday-first Month & Week grids using Python's calendar module
│   │   ├── checkin_service.py       # Single-use QR/manual check-in & end-time gate
│   │   ├── event_service.py         # Date validation, venue clash detection, auto-archival, cover tinting
│   │   ├── registration_service.py  # Capacity checks, start-time lock, FIFO waitlist promotion, QR PNGs
│   │   └── report_service.py        # Department stats & formula-safe CSV attendance export
│   ├── blueprints/          # Thin HTTP route controllers (auth, dashboard, events, calendar, checkin, admin)
│   ├── templates/           # Jinja2 views (base.html, partials/, errors/, admin/, auth/, calendar/, checkin/, dashboard/, events/)
│   └── static/
│       ├── css/             # tokens.css, glass.css, layout.css, components.css (dark autofill, custom select, flatpickr & dropzone)
│       ├── js/              # app.js (Ctrl+K palette, glass selects), auth.js, calendar.js, checkin.js, forms.js, tickets.js
│       ├── vendor/flatpickr/# Self-hosted Flatpickr assets (no runtime CDN dependency for pickers)
│       ├── img/             # rvce_logo.png, generated category covers (covers/), optional campus photos (campus/)
│       └── uploads/         # Validated user-uploaded event cover images (ignored by git)
├── docs/screenshots/        # UI screenshots embedded in this README
├── tests/                   # pytest suite (auth/approval, RBAC, venue clash, IST windows, waitlist, check-in, CSV, seed)
├── config.py                # Config & TestConfig loaded from environment / .env
├── seed.py                  # Populates 3 demo accounts, 30 multi-dept students, 100 CSE students (1RV26CS001-100), 5 clubs, 20 IST events
├── run.py                   # Entry point (debug mode OFF unless FLASK_DEBUG=1)
├── requirements.txt         # Pinned Python dependencies (includes tzdata & WTForms>=3.2.1)
└── .env.example             # Safe sample environment variables
```

---

## Entity-Relationship Diagram

```mermaid
erDiagram
    USER ||--o{ EVENT : "organizes"
    CLUB ||--o{ EVENT : "hosts"
    USER ||--o{ REGISTRATION : "submits"
    EVENT ||--o{ REGISTRATION : "receives"

    USER {
        int id PK
        string name
        string usn UK
        string email UK
        string password_hash
        string role
        string account_status
        string department
        int semester
        datetime created_at
    }

    CLUB {
        int id PK
        string name UK
        string color
        text description
    }

    EVENT {
        int id PK
        string title
        text description
        string category
        int club_id FK
        int organizer_id FK
        string venue
        float lat
        float lng
        datetime start_at
        datetime end_at
        int capacity
        string visibility
        string status
        string cover_path
    }

    REGISTRATION {
        int id PK
        int user_id FK
        int event_id FK
        string status
        string ticket_token UK
        datetime registered_at
        datetime checked_in_at
    }
```

---

## Architecture & Security Notes

- **Consistent `Asia/Kolkata` Clock:** `now_ist()` in `app/models.py` derives naive local IST datetimes from `ZoneInfo("Asia/Kolkata")` (backed by `tzdata` on Windows) so event creation, auto-archival, registration cutoff (`has_started`), and check-in cutoff (`is_past`) share the same clock cleanly with SQLite.
- **Layered Liquid Glass (`tokens.css` & `glass.css`):** Three intentional glass tiers (subtle Level-1 panels, darkened Level-2 readable cards, strong Level-3 floating command palette/sticky bars) over three softly drifting dusk glows, with no nested `backdrop-filter` inside cards and full `prefers-reduced-motion` support.
- **Hardened Exports & Auth:** All routes are protected by Flask-WTF CSRF, `Flask-Limiter` (`5 per minute` failed-login throttle), salted Werkzeug password hashes, and `sanitize_csv_cell()` formula-injection protection on exported spreadsheets.

---

