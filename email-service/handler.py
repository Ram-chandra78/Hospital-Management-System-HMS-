# email-service/handler.py
import json
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def send_email(event, context):
    """
    Main Lambda handler. Called by serverless-offline locally.
    Expects: { "trigger": "SIGNUP_WELCOME" | "BOOKING_CONFIRMATION", "data": {...} }
    """
    # Handle CORS preflight
    if event.get('httpMethod') == 'OPTIONS':
        return _cors_response(200, '')

    try:
        body = json.loads(event.get('body', '{}'))
        trigger = body.get('trigger')
        data = body.get('data', {})

        if trigger == 'SIGNUP_WELCOME':
            result = _send_welcome_email(data)
        elif trigger == 'BOOKING_CONFIRMATION':
            result = _send_booking_confirmation(data)
        else:
            return _cors_response(400, json.dumps({'error': f'Unknown trigger: {trigger}'}))

        return _cors_response(200, json.dumps({'success': True, 'trigger': trigger}))

    except Exception as e:
        print(f"[Email Handler] Error: {e}")
        return _cors_response(500, json.dumps({'error': str(e)}))


def _send_welcome_email(data):
    name = data.get('name', 'User')
    email = data.get('email')
    role = data.get('role', 'User')

    subject = f"Welcome to HMS, {name}!"
    html = f"""
    <html><body>
    <h2 style="color:#1a73e8;">Welcome to HMS 🏥</h2>
    <p>Hello <strong>{name}</strong>,</p>
    <p>Your <strong>{role}</strong> account has been created successfully.</p>
    <p>You can now log in and start using the Hospital Management System.</p>
    <br>
    <p>Best regards,<br>HMS Team</p>
    </body></html>
    """
    return _send_smtp(to_email=email, subject=subject, html_body=html)


def _send_booking_confirmation(data):
    patient_name = data.get('patient_name', 'Patient')
    patient_email = data.get('patient_email')
    doctor_name = data.get('doctor_name', 'Doctor')
    doctor_email = data.get('doctor_email')
    date = data.get('date')
    start_time = data.get('start_time')
    end_time = data.get('end_time')

    # Email to patient
    patient_subject = f"Appointment Confirmed — {doctor_name}"
    patient_html = f"""
    <html><body>
    <h2 style="color:#1a73e8;">Appointment Confirmed ✅</h2>
    <p>Hello <strong>{patient_name}</strong>,</p>
    <p>Your appointment has been confirmed:</p>
    <table style="border-collapse:collapse;width:100%;">
        <tr><td style="padding:8px;border:1px solid #ddd;"><strong>Doctor</strong></td>
            <td style="padding:8px;border:1px solid #ddd;">{doctor_name}</td></tr>
        <tr><td style="padding:8px;border:1px solid #ddd;"><strong>Date</strong></td>
            <td style="padding:8px;border:1px solid #ddd;">{date}</td></tr>
        <tr><td style="padding:8px;border:1px solid #ddd;"><strong>Time</strong></td>
            <td style="padding:8px;border:1px solid #ddd;">{start_time} – {end_time}</td></tr>
    </table>
    <br><p>Best regards,<br>HMS Team</p>
    </body></html>
    """
    _send_smtp(to_email=patient_email, subject=patient_subject, html_body=patient_html)

    # Email to doctor
    doctor_subject = f"New Appointment — {patient_name}"
    doctor_html = f"""
    <html><body>
    <h2 style="color:#1a73e8;">New Appointment Booked 📅</h2>
    <p>Hello <strong>{doctor_name}</strong>,</p>
    <p>A new appointment has been booked with you:</p>
    <table style="border-collapse:collapse;width:100%;">
        <tr><td style="padding:8px;border:1px solid #ddd;"><strong>Patient</strong></td>
            <td style="padding:8px;border:1px solid #ddd;">{patient_name}</td></tr>
        <tr><td style="padding:8px;border:1px solid #ddd;"><strong>Date</strong></td>
            <td style="padding:8px;border:1px solid #ddd;">{date}</td></tr>
        <tr><td style="padding:8px;border:1px solid #ddd;"><strong>Time</strong></td>
            <td style="padding:8px;border:1px solid #ddd;">{start_time} – {end_time}</td></tr>
    </table>
    <br><p>Best regards,<br>HMS Team</p>
    </body></html>
    """
    _send_smtp(to_email=doctor_email, subject=doctor_subject, html_body=doctor_html)


# def _send_smtp(to_email, subject, html_body):
#     smtp_host = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
#     smtp_port = int(os.environ.get('SMTP_PORT', 587))
#     smtp_user = os.environ.get('SMTP_USER', '')
#     smtp_pass = os.environ.get('SMTP_PASSWORD', '')
#     from_email = os.environ.get('FROM_EMAIL', smtp_user)

#     if not smtp_user or not smtp_pass:
#         print("[SMTP] No credentials configured — skipping email send.")
#         return False

#     msg = MIMEMultipart('alternative')
#     msg['Subject'] = subject
#     msg['From'] = from_email
#     msg['To'] = to_email
#     msg.attach(MIMEText(html_body, 'html'))

#     try:
#         with smtplib.SMTP(smtp_host, smtp_port) as server:
#             server.starttls()
#             server.login(smtp_user, smtp_pass)
#             server.sendmail(from_email, to_email, msg.as_string())
#         print(f"[SMTP] Email sent to {to_email}: {subject}")
#         return True
#     except Exception as e:
#         print(f"[SMTP] Failed: {e}")
#         return False

def _send_smtp(to_email, subject, html_body):
    smtp_host = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
    smtp_port = int(os.environ.get('SMTP_PORT', 587))
    smtp_user = os.environ.get('SMTP_USER', '')
    smtp_pass = os.environ.get('SMTP_PASSWORD', '')
    from_email = os.environ.get('FROM_EMAIL', smtp_user)

    if not smtp_user or smtp_user == 'yourgmail@gmail.com':
        print(f"[SMTP] Skipping real send — no credentials configured")
        print(f"[SMTP] Would send TO: {to_email} | SUBJECT: {subject}")
        return False

    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = from_email
    msg['To'] = to_email
    msg.attach(MIMEText(html_body, 'html'))

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(from_email, to_email, msg.as_string())
        print(f"[SMTP] Email sent to {to_email}")
        return True
    except Exception as e:
        print(f"[SMTP] Failed: {e}")
        return False

def _cors_response(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Allow-Methods': 'POST, OPTIONS',
        },
        'body': body,
    }