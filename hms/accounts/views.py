# hms/accounts/views.py
import json
import requests
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from .forms import DoctorSignupForm, PatientSignupForm
from .models import User
from appointments.utils import send_email_notification


def signup_choice(request):
    """Show signup choice: doctor or patient"""
    return render(request, 'accounts/signup_choice.html')


def doctor_signup(request):
    if request.method == 'POST':
        form = DoctorSignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            # Send welcome email via serverless function
            send_email_notification('SIGNUP_WELCOME', {
                'name': user.get_full_name(),
                'email': user.email,
                'role': 'Doctor'
            })
            messages.success(request, f'Welcome Dr. {user.get_full_name()}!')
            return redirect('dashboard')
    else:
        form = DoctorSignupForm()
    return render(request, 'accounts/doctor_signup.html', {'form': form})


def patient_signup(request):
    if request.method == 'POST':
        form = PatientSignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            # Send welcome email via serverless function
            send_email_notification('SIGNUP_WELCOME', {
                'name': user.get_full_name(),
                'email': user.email,
                'role': 'Patient'
            })
            messages.success(request, f'Welcome {user.get_full_name()}!')
            return redirect('dashboard')
    else:
        form = PatientSignupForm()
    return render(request, 'accounts/patient_signup.html', {'form': form})


# def login_view(request):
#     if request.method == 'POST':
#         username = request.POST['username']
#         password = request.POST['password']
#         user = authenticate(request, username=username, password=password)
#         if user:
#             login(request, user)
#             return redirect('dashboard')
#         else:
#             messages.error(request, 'Invalid username or password.')
#     return render(request, 'accounts/login.html')

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        
        if not username or not password:
            messages.error(request, 'Please enter both username and password.')
            return render(request, 'accounts/login.html')
        
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'accounts/login.html')

def logout_view(request):
    logout(request)
    return redirect('accounts:login')


@login_required
def dashboard(request):
    """Route to correct dashboard based on role"""
    if request.user.is_doctor():
        return redirect('appointments:doctor_dashboard')
    else:
        return redirect('appointments:patient_dashboard')


# ---- Google OAuth2 ----
def google_oauth_start(request):
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=['https://www.googleapis.com/auth/calendar'],
    )
    flow.redirect_uri = settings.GOOGLE_REDIRECT_URI
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true',
        prompt='consent'
    )
    request.session['oauth_state'] = state
    request.session['oauth_code_verifier'] = flow.code_verifier
    return redirect(authorization_url)


def google_oauth_callback(request):
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        },
        scopes=['https://www.googleapis.com/auth/calendar'],
        state=request.session.get('oauth_state'),
        code_verifier=request.session.pop('oauth_code_verifier', None),
    )
    flow.redirect_uri = settings.GOOGLE_REDIRECT_URI
    flow.fetch_token(authorization_response=request.build_absolute_uri())

    credentials = flow.credentials
    user = request.user
    user.google_access_token = credentials.token
    user.google_refresh_token = credentials.refresh_token
    user.google_token_expiry = credentials.expiry
    user.save()

    messages.success(request, 'Google Calendar connected!')
    return redirect('dashboard')