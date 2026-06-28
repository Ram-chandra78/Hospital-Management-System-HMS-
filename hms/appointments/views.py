# hms/appointments/views.py
import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.utils import timezone
from accounts.models import User
from accounts.decorators import doctor_required, patient_required
from .models import AvailabilitySlot, Booking
from .utils import send_email_notification, create_booking_calendar_events


# ---- DOCTOR VIEWS ----

@doctor_required
def doctor_dashboard(request):
    slots = AvailabilitySlot.objects.filter(doctor=request.user).order_by('date', 'start_time')
    upcoming = slots.filter(date__gte=timezone.now().date())
    return render(request, 'appointments/doctor_dashboard.html', {
        'slots': upcoming,
        'user': request.user,
    })


@doctor_required
def add_slot(request):
    if request.method == 'POST':
        date_str = request.POST.get('date')
        start_str = request.POST.get('start_time')
        end_str = request.POST.get('end_time')
        try:
            date = datetime.date.fromisoformat(date_str)
            start_time = datetime.time.fromisoformat(start_str)
            end_time = datetime.time.fromisoformat(end_str)

            if date < timezone.now().date():
                messages.error(request, 'Cannot add slots in the past.')
                return redirect('appointments:add_slot')

            if start_time >= end_time:
                messages.error(request, 'End time must be after start time.')
                return redirect('appointments:add_slot')

            AvailabilitySlot.objects.create(
                doctor=request.user,
                date=date,
                start_time=start_time,
                end_time=end_time,
            )
            messages.success(request, 'Slot added successfully.')
            return redirect('appointments:doctor_dashboard')

        except (ValueError, Exception) as e:
            messages.error(request, f'Error: {str(e)}')

    return render(request, 'appointments/add_slot.html', {
        'today': timezone.now().date().isoformat()
    })


@doctor_required
def delete_slot(request, slot_id):
    slot = get_object_or_404(AvailabilitySlot, id=slot_id, doctor=request.user)
    if slot.is_booked:
        messages.error(request, 'Cannot delete a booked slot.')
    else:
        slot.delete()
        messages.success(request, 'Slot deleted.')
    return redirect('appointments:doctor_dashboard')


# ---- PATIENT VIEWS ----

@patient_required
def patient_dashboard(request):
    bookings = Booking.objects.filter(patient=request.user).select_related('slot__doctor')
    return render(request, 'appointments/patient_dashboard.html', {
        'bookings': bookings,
        'user': request.user,
    })


@patient_required
def list_doctors(request):
    doctors = User.objects.filter(role='doctor').prefetch_related('availability_slots')
    return render(request, 'appointments/list_doctors.html', {'doctors': doctors})


@patient_required
def doctor_slots(request, doctor_id):
    doctor = get_object_or_404(User, id=doctor_id, role='doctor')
    today = timezone.now().date()
    slots = AvailabilitySlot.objects.filter(
        doctor=doctor,
        date__gte=today,
        is_booked=False
    ).order_by('date', 'start_time')
    return render(request, 'appointments/doctor_slots.html', {
        'doctor': doctor,
        'slots': slots,
    })


@patient_required
def book_slot(request, slot_id):
    """
    RACE CONDITION HANDLING:
    We use select_for_update() inside a transaction to lock the slot row.
    Only one transaction can hold the lock at a time — preventing double booking.
    """
    if request.method == 'POST':
        try:
            with transaction.atomic():
                # Lock this slot row — any concurrent request waits here
                slot = AvailabilitySlot.objects.select_for_update().get(
                    id=slot_id,
                    is_booked=False
                )

                # Mark slot as booked
                slot.is_booked = True
                slot.save()

                # Create the booking
                booking = Booking.objects.create(
                    patient=request.user,
                    slot=slot,
                    notes=request.POST.get('notes', '')
                )

                # Create Google Calendar events (non-blocking)
                try:
                    create_booking_calendar_events(booking)
                except Exception as e:
                    print(f"[Calendar] Event creation failed: {e}")

                # Send confirmation email via serverless
                send_email_notification('BOOKING_CONFIRMATION', {
                    'patient_name': request.user.get_full_name(),
                    'patient_email': request.user.email,
                    'doctor_name': f"Dr. {slot.doctor.get_full_name()}",
                    'doctor_email': slot.doctor.email,
                    'date': str(slot.date),
                    'start_time': str(slot.start_time),
                    'end_time': str(slot.end_time),
                })

                messages.success(request, f'Appointment booked with Dr. {slot.doctor.get_full_name()}!')
                return redirect('appointments:patient_dashboard')

        except AvailabilitySlot.DoesNotExist:
            messages.error(request, 'This slot is no longer available.')
            return redirect('appointments:list_doctors')

    slot = get_object_or_404(AvailabilitySlot, id=slot_id, is_booked=False)
    return render(request, 'appointments/book_slot.html', {'slot': slot})