# Hospital Management System

## Setup and Run

### Prerequisites
- Python 3.11+
- PostgreSQL 14+
- Node.js 18+
- npm

### 1. Clone and install
```bash
git clone <your-repo>
cd hospital-management-system
python -m venv venv && source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment
Copy `.env.example` to `hms/.env` and fill in your DB credentials, SMTP, and Google OAuth details.

### 3. Set up database
```bash
psql -U postgres -c "CREATE DATABASE hms_db;"
psql -U postgres -c "CREATE USER hms_user WITH PASSWORD 'hms_password123';"
psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE hms_db TO hms_user;"
```

### 4. Run Django
```bash
cd hms
python manage.py migrate
python manage.py runserver
```

### 5. Run Email Service
In a new terminal:
```bash
cd email-service
npm install
npx serverless offline
```

App runs at http://localhost:8000  
Email service runs at http://localhost:3000

---

## System Architecture

**Django (hms/)** handles authentication, slot management, and booking logic. Role-based access is enforced at the decorator level (`@doctor_required`, `@patient_required`) so no view logic leaks between roles.

**Serverless Email Service (email-service/)** is a separate Python Lambda function running locally via `serverless-offline`. Django calls it via HTTP POST after signup and booking — the services are decoupled intentionally so the email service could be deployed to AWS independently.

**Google Calendar** is integrated via OAuth2. Tokens are stored per-user in the DB and refreshed automatically when expired.

**Data Model:**
- `User` (custom AbstractUser) — has a `role` field (doctor/patient)
- `DoctorProfile` / `PatientProfile` — one-to-one profile extension
- `AvailabilitySlot` — owned by a doctor, has `is_booked` flag
- `Booking` — links patient to slot, stores Google Calendar event IDs

---

## The Design Decision

**Problem:** How to prevent two patients from booking the same slot simultaneously (race condition).

**Option 1 — Application-level check:** Check `is_booked=False` in Python before creating the booking. Simple, but not safe — two requests can both pass the check before either writes to the DB.

**Option 2 — Database-level lock with `select_for_update()`:** Wrap the booking in a `transaction.atomic()` block and use `select_for_update()` to lock the slot row at the DB level. Only one transaction can hold the lock; others wait and will fail when the first commits (the slot is now booked).

**Decision:** Option 2. The database is the only source of truth under concurrent load. Application-level locks fail under multiple workers or processes. `select_for_update()` is one line of code that gives a hard guarantee — not a best-effort check. The slight latency from locking is negligible for appointment booking.

---

## Limitations

- No slot cancellation flow for patients
- Google Calendar tokens stored as plaintext in DB — should be encrypted in production
- Serverless email has no retry logic — failed emails are silently dropped
- No pagination on slot lists — would be slow with many doctors
- Session-based auth is not suitable for a mobile API — would switch to JWT tokens