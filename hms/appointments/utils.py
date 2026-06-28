# hms/appointments/utils.py
import requests
import json
import datetime
from django.conf import settings
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from google.auth.transport.requests import Request


def send_email_notification(trigger_type, payload):
    """
    Calls the serverless email function.
    trigger_type: 'SIGNUP_WELCOME' or 'BOOKING_CONFIRMATION'
    payload: dict with email data
    """
    try:
        response = requests.post(
            settings.EMAIL_SERVICE_URL,
            json={'trigger': trigger_type, 'data': payload},
            timeout=5
        )
        return response.status_code == 200
    except requests.exceptions.RequestException as e:
        print(f"[Email Service] Failed to send {trigger_type}: {e}")
        return False


def get_google_calendar_service(user):
    """Build a Google Calendar service for a given user."""
    if not user.google_access_token:
        return None

    creds = Credentials(
        token=user.google_access_token,
        refresh_token=user.google_refresh_token,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
    )

    # Refresh token if expired
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        user.google_access_token = creds.token
        user.google_token_expiry = creds.expiry
        user.save()

    return build('calendar', 'v3', credentials=creds)


def create_calendar_event(user, title, start_dt, end_dt, description=''):
    """Create a Google Calendar event for a user."""
    service = get_google_calendar_service(user)
    if not service:
        return None

    event = {
        'summary': title,
        'description': description,
        'start': {
            'dateTime': start_dt.isoformat(),
            'timeZone': 'Asia/Kolkata',
        },
        'end': {
            'dateTime': end_dt.isoformat(),
            'timeZone': 'Asia/Kolkata',
        },
    }

    try:
        created = service.events().insert(calendarId='primary', body=event).execute()
        return created.get('id')
    except Exception as e:
        print(f"[Google Calendar] Failed to create event: {e}")
        return None


def create_booking_calendar_events(booking):
    """Create calendar events for both doctor and patient."""
    slot = booking.slot
    doctor = slot.doctor
    patient = booking.patient

    start_dt = datetime.datetime.combine(slot.date, slot.start_time)
    end_dt = datetime.datetime.combine(slot.date, slot.end_time)

    # Patient's calendar event
    patient_event_id = create_calendar_event(
        user=patient,
        title=f"Appointment with Dr. {doctor.get_full_name()}",
        start_dt=start_dt,
        end_dt=end_dt,
        description=f"Medical appointment at HMS"
    )

    # Doctor's calendar event
    doctor_event_id = create_calendar_event(
        user=doctor,
        title=f"Appointment with {patient.get_full_name()}",
        start_dt=start_dt,
        end_dt=end_dt,
        description=f"Patient appointment"
    )

    if patient_event_id:
        booking.patient_calendar_event_id = patient_event_id
    if doctor_event_id:
        booking.doctor_calendar_event_id = doctor_event_id
    booking.save()