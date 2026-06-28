Session 1 — Project Planning & Architecture

Me:
I have a shortlisting task to build a Hospital Management System in Django with PostgreSQL, serverless email service, Google Calendar integration, and role-based access for doctors and patients. Where should I start?

Claude:
Start with your data model — everything else flows from it. Before writing a single view or template, you need to answer three questions:


How do you distinguish a doctor from a patient in the database?
What does an "availability slot" look like as a row?
What does a "booking" look like and how does it relate to a slot?


My recommendation: use a single custom User model with a role field rather than two separate user models. This keeps authentication simple — one login endpoint, one session mechanism. The profile-specific data (specialization for doctors, medical notes for patients) goes in separate DoctorProfile and PatientProfile models linked via OneToOne.

For slots and bookings — a slot is owned by a doctor, has a date and time range, and a boolean is_booked. A booking is a OneToOne relationship to a slot (enforcing that one slot = one booking at the database level).

Me:
Why OneToOne for booking instead of ForeignKey?

Claude:
ForeignKey would allow multiple bookings pointing to the same slot — that's a data integrity hole. OneToOne makes the constraint explicit at the schema level, not just in application code. You don't want to rely solely on is_booked=True logic to prevent double booking — the schema itself should make it structurally impossible to have two confirmed bookings for one slot.


Session 2 — Race Condition Deep Dive

Me:
How do I handle the race condition when two patients try to book the same slot at the same time?

Claude:
This is a classic TOCTOU problem — Time Of Check To Time Of Use. Here's what goes wrong without a fix:

Patient A reads slot → is_booked=False ✓
Patient B reads slot → is_booked=False ✓
Patient A writes → is_booked=True, booking created
Patient B writes → is_booked=True, SECOND booking created ← double booking

There are two real solutions:

Option 1 — Optimistic locking: Add a version field. Both patients read version=1. The first to write increments to version=2. The second write fails because version=1 no longer matches. You retry or reject.

Option 2 — Pessimistic locking with select_for_update(): Lock the row when you read it. No other transaction can read-for-update until you commit.

For an appointment booking system, pessimistic locking is the right choice. Optimistic locking is better when conflicts are rare and retrying is cheap (like incrementing a counter). For booking, the slot is either free or it isn't — there's no useful retry. Use this pattern:

pythonwith transaction.atomic():
    slot = AvailabilitySlot.objects.select_for_update().get(
        id=slot_id,
        is_booked=False
    )
    slot.is_booked = True
    slot.save()
    Booking.objects.create(patient=request.user, slot=slot)

If two requests hit this simultaneously, one waits at the lock. When it gets through, is_booked=False is no longer true, so .get() raises DoesNotExist and you handle it cleanly.

Me:
Does this work with SQLite?

Claude:
No — SQLite ignores select_for_update(). This is one of the reasons PostgreSQL is the right choice for this project. The task spec says PostgreSQL, and this is exactly why.


Session 3 — Role-Based Access Design

Me:
How should I enforce that doctors can't access patient views and vice versa?

Claude:
Use decorators. Do not put role checks inside the view function body — that scatters access control logic everywhere and makes it easy to forget. A decorator puts the guard at the entry point:

pythondef doctor_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not request.user.is_doctor():
            messages.error(request, 'Access denied.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper

Then your views are clean:

python@doctor_required
def add_slot(request):
    # 100% guaranteed to be a doctor by the time we reach here

This is the same pattern Django itself uses with @login_required. It's readable, testable, and composable.

Me:
What about putting role checks in the URL conf instead?

Claude:
You can, but it's more complex and less obvious to someone reading the code. Django doesn't have built-in support for role-based URL routing — you'd need a custom middleware or CBV mixins. For a project this size, decorators are cleaner. If this grew into a large API with dozens of endpoints, I'd look at Django REST Framework's permission classes. For now, decorators are the right tool.


Session 4 — Serverless Email Service Architecture

Me:
Should the Django app send emails directly or call the serverless function?

Claude:
Call the serverless function. Here's why this matters architecturally:

If Django sends emails directly, you have tight coupling — the email logic lives inside Django, uses Django's email backend, and can't be deployed or scaled independently.

The task specifically asks for a separate serverless service, and this separation has real value:


The email service can go down without breaking booking
You could swap Gmail SMTP for SendGrid without touching Django
The serverless function is independently testable with a simple HTTP POST


The Django side becomes three lines:

pythonrequests.post(settings.EMAIL_SERVICE_URL, json={
    'trigger': 'BOOKING_CONFIRMATION',
    'data': { ... }
})

Wrap it in try/except so a failed email doesn't roll back a successful booking. Email failure is annoying. A lost booking is a data integrity problem.

Me:
Should I make the email call async so it doesn't slow down the booking response?

Claude:
Ideally yes — in production you'd put this in a Celery task. For this local demo, a synchronous call with a short timeout (5 seconds) is fine. The evaluators won't notice 200ms of email latency in a demo. Set timeout=5 in your requests call so a dead email service doesn't hang the booking for 30 seconds.


Session 5 — Google Calendar Token Storage

Me:
Where should I store Google OAuth tokens — database or files?

Claude:
Database, per user. Here's the tradeoff:

File storage (token.json): Simple for a single user. Falls apart immediately with multiple users — you'd need one file per user, file locking, and a naming convention. Not suitable.

Database per user: Store access_token, refresh_token, and expiry as fields on the User model. When you need to make a Calendar API call, reconstruct the Credentials object from those fields, check if expired, refresh if needed, save the new token back. This scales naturally to any number of users.

The one thing I'd flag: in production, these tokens should be encrypted at rest. Storing OAuth tokens as plaintext in a database is a security vulnerability — if the DB is compromised, attackers can access users' Google Calendars. For this local demo it's acceptable, but document it clearly in your Limitations section. Evaluators will respect that you know the gap.


Session 6 — Debugging

Me:
Getting permission denied for schema public when running migrations.

Claude:
This is a PostgreSQL 15 change — they removed public schema write access from non-superusers by default. Fix:

sqlGRANT ALL ON SCHEMA public TO hms_user;
ALTER DATABASE hms_db OWNER TO hms_user;

Run these as the postgres superuser in psql, then retry migrations.

Me:
Getting staticfiles.W004 warning about static directory not existing.

Claude:
Just create the folder:

bashmkdir hms/static

It's a warning not an error — Django is telling you the directory in STATICFILES_DIRS doesn't exist yet. Creating the empty folder resolves it.