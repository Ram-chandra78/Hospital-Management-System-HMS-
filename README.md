# 🏥 Hospital Management System (HMS)

A full-stack hospital management web application built with **Django** and a **Python Serverless email service**, focused on doctor availability management and patient appointment booking.

---

## 📋 Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup and Run](#setup-and-run)
- [System Architecture](#system-architecture)
- [The Design Decision](#the-design-decision)
- [Limitations](#limitations)
- [AI Tool Usage](#ai-tool-usage)

---

## ✅ Features

- Doctor and Patient role-based authentication (signup / login)
- Doctor dashboard — create and manage availability time slots
- Patient dashboard — browse doctors, view available slots, book appointments
- Slot blocking — once booked, a slot is unavailable to all other patients
- Race condition handling — concurrent booking attempts handled safely at the database level
- Google Calendar integration — calendar events created for both doctor and patient on booking confirmation
- Serverless email notifications — welcome email on signup, confirmation email on booking
- Fully runnable locally — no cloud deployment required

---

## 🛠 Tech Stack

| Layer | Technology |
|---|---|
| Backend Framework | Django 5.x |
| Database | PostgreSQL |
| ORM | Django ORM |
| Authentication | Session-based (username + password, hashed) |
| Email Service | Python Serverless Function (serverless-offline) |
| Calendar Integration | Google Calendar API (OAuth2) |
| Frontend | Django Templates + plain CSS |

---

## 📁 Project Structure

```
hospital-management-system/
├── README.md
├── requirements.txt
├── .gitignore
│
├── ai-tool-usage-log/
│   └── claude-session.md
│
├── hms/                          ← Django application
│   ├── manage.py
│   ├── .env                      ← not committed (see .env.example)
│   ├── .env.example
│   ├── config/
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── accounts/
│   │   ├── models.py             ← Custom User model, DoctorProfile, PatientProfile
│   │   ├── views.py              ← Signup, login, logout, Google OAuth
│   │   ├── forms.py              ← DoctorSignupForm, PatientSignupForm
│   │   ├── decorators.py         ← @doctor_required, @patient_required
│   │   └── urls.py
│   ├── appointments/
│   │   ├── models.py             ← AvailabilitySlot, Booking
│   │   ├── views.py              ← Slot CRUD, booking flow
│   │   ├── utils.py              ← Email + Google Calendar helpers
│   │   └── urls.py
│   └── templates/
│       ├── base.html
│       ├── accounts/
│       └── appointments/
│
└── email-service/                ← Serverless email function
    ├── serverless.yml
    ├── handler.py
    ├── package.json
    └── .env                      ← not committed (see .env.example)
```

---

## 🚀 Setup and Run

### Prerequisites

Make sure you have these installed:

- Python 3.11+
- PostgreSQL 14+
- Node.js 18+ and npm
- Git

---

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/hospital-management-system.git
cd hospital-management-system
```

---

### 2. Set Up Python Environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac / Linux
source venv/bin/activate

pip install -r requirements.txt
```

---

### 3. Set Up PostgreSQL Database

Open your terminal and run:

```bash
psql -U postgres
```

Then inside psql:

```sql
CREATE DATABASE hms_db;
CREATE USER hms_user WITH PASSWORD 'hms_password123';
GRANT ALL PRIVILEGES ON DATABASE hms_db TO hms_user;
\q
```

---

### 4. Configure Environment Variables

Copy the example env file:

```bash
cd hms
copy .env.example .env       # Windows
cp .env.example .env         # Mac/Linux
```

Edit `hms/.env` and fill in your values:

```env
SECRET_KEY=your-very-secret-key-change-this
DEBUG=True
DB_NAME=hms_db
DB_USER=hms_user
DB_PASSWORD=hms_password123
DB_HOST=localhost
DB_PORT=5432
EMAIL_SERVICE_URL=http://localhost:3000/dev/send-email
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
```

---

### 5. Run Django Migrations

```bash
cd hms
python manage.py makemigrations accounts
python manage.py makemigrations appointments
python manage.py migrate
python manage.py createsuperuser
```

---

### 6. Start the Django Server

```bash
python manage.py runserver
```

App is now running at: **http://localhost:8000**

---

### 7. Set Up and Start the Email Service

Open a **second terminal**:

```bash
cd email-service
npm install
```

Copy and configure the email env:

```bash
copy .env.example .env    # Windows
cp .env.example .env      # Mac/Linux
```

Edit `email-service/.env`:

```env
SMTP_USER=yourgmail@gmail.com
SMTP_PASSWORD=your-gmail-app-password
```

> **How to get a Gmail App Password:**
> Google Account → Security → 2-Step Verification → App Passwords → Generate for "Mail"

Start the serverless service:

```bash
npx serverless offline
```

Email service is now running at: **http://localhost:3000**

---

### 8. Google Calendar Setup (Optional but Required for Full Demo)

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project
3. APIs & Services → Enable **Google Calendar API**
4. Credentials → Create OAuth 2.0 Client ID (Web Application)
5. Add Authorized Redirect URI: `http://localhost:8000/accounts/google/callback/`
6. Copy Client ID and Client Secret into `hms/.env`

After logging in, click **"Connect Google Calendar"** in the nav bar to authorize.

---

### Running Both Services Together

| Terminal | Command | URL |
|---|---|---|
| Terminal 1 | `cd hms && python manage.py runserver` | http://localhost:8000 |
| Terminal 2 | `cd email-service && npx serverless offline` | http://localhost:3000 |

---

## 🏗 System Architecture

### Overview

```
Browser
  │
  ▼
Django (port 8000)
  ├── accounts app     → Auth, user roles, Google OAuth
  ├── appointments app → Slots, bookings, calendar integration
  │
  ├── HTTP POST ──────────────────────► Serverless Email Service (port 3000)
  │                                         └── Gmail SMTP
  │
  └── Google Calendar API ────────────► Google Calendar (OAuth2)
```

### Authentication & Role-Based Access

- Custom `User` model extends `AbstractUser` with a `role` field (`doctor` or `patient`)
- Role enforcement happens at the **decorator level** using `@doctor_required` and `@patient_required`
- No role logic bleeds into view code — access is denied at the entry point
- Passwords are hashed by Django's default PBKDF2 hasher

### Data Model

```
User (AbstractUser)
 ├── role: doctor | patient
 ├── google_access_token
 └── google_refresh_token

DoctorProfile ──────────── OneToOne ──► User
PatientProfile ─────────── OneToOne ──► User

AvailabilitySlot
 ├── doctor (FK → User)
 ├── date, start_time, end_time
 └── is_booked (bool)

Booking
 ├── patient (FK → User)
 ├── slot (OneToOne → AvailabilitySlot)
 ├── status
 ├── doctor_calendar_event_id
 └── patient_calendar_event_id
```

### Serverless Email Service

The email service is a **completely separate process** from Django. Django calls it via HTTP POST after signup and booking. This separation means:

- The email service can be deployed to AWS Lambda independently
- Django does not import or depend on any email code
- If the email service is down, the booking still succeeds (non-blocking)

The service supports two triggers:

| Trigger | When | Recipients |
|---|---|---|
| `SIGNUP_WELCOME` | User creates an account | New user |
| `BOOKING_CONFIRMATION` | Appointment is booked | Patient + Doctor |

### Google Calendar Integration

OAuth2 tokens are stored per user in the database. On each calendar API call:

1. Credentials are reconstructed from stored tokens
2. If expired, they are refreshed automatically using the refresh token
3. The updated access token is saved back to the database

---

## 🤔 The Design Decision

### Problem: Race Condition in Slot Booking

When two patients attempt to book the same slot at exactly the same time, the system must guarantee only one succeeds. This is a classic race condition.

### Option 1 — Application-Level Check

Read the slot, check `is_booked == False` in Python, then create the booking.

**Problem:** Under concurrent load (two requests hitting the server simultaneously), both can read `is_booked=False` before either writes. Both proceed, and the slot gets double-booked. This approach is not safe under any real traffic.

### Option 2 — Database-Level Row Lock with `select_for_update()`

Wrap the booking inside `transaction.atomic()` and use Django's `select_for_update()` to lock the slot row at the database level before reading it.

```python
with transaction.atomic():
    slot = AvailabilitySlot.objects.select_for_update().get(
        id=slot_id,
        is_booked=False
    )
    slot.is_booked = True
    slot.save()
    Booking.objects.create(patient=request.user, slot=slot)
```

Any concurrent transaction trying to lock the same row **waits** until the first transaction commits. At that point, `is_booked=True` and the second request's `get()` raises `DoesNotExist` — correctly rejecting the double booking.

### Decision: Option 2

The database is the single source of truth. Application-level checks are unreliable under multiple workers, multiple processes, or even async tasks. `select_for_update()` is a one-line, well-supported Django feature that gives a hard database-level guarantee at negligible cost for an appointment booking workload. A "check then act" pattern in application code will always have a window of failure. A database lock does not.

---

## ⚠️ Limitations

**What would break in production and what I would fix first:**

1. **Google OAuth tokens stored as plaintext** — tokens in the DB are unencrypted. In production, these must be encrypted at rest using something like `django-cryptography`. This is the highest priority fix — it's a security vulnerability.

2. **No email retry logic** — if the serverless function is unreachable, the email is silently dropped. A production system needs a task queue (Celery + Redis) with retries and dead-letter logging.

3. **No slot cancellation** — patients cannot cancel bookings. The slot stays permanently blocked even if a patient no longer needs the appointment.

4. **Session-based auth is not API-friendly** — if a mobile app or third-party client needs to consume this API, sessions won't work. Would switch to JWT (via `djangorestframework-simplejwt`).

5. **No pagination** — the doctor list and slot list load all records. With 1000 doctors this becomes slow. Django's `Paginator` would fix this in an afternoon.

6. **`select_for_update()` requires PostgreSQL** — the race condition fix only works correctly with PostgreSQL (SQLite ignores row locks). This is already the chosen DB, but worth documenting as a hard dependency.

---

## 🤖 AI Tool Usage

All AI tool interactions used during this project are logged in the `ai-tool-usage-log/` folder.

See: [`ai-tool-usage-log/claude-session.md`](./ai-tool-usage-log/claude-session.md)
