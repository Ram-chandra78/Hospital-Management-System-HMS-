# hms/appointments/models.py
from django.db import models
from accounts.models import User


class AvailabilitySlot(models.Model):
    doctor = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='availability_slots',
        limit_choices_to={'role': 'doctor'}
    )
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_booked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['doctor', 'date', 'start_time']
        ordering = ['date', 'start_time']

    def __str__(self):
        return f"Dr.{self.doctor.last_name} | {self.date} {self.start_time}-{self.end_time}"

    @property
    def is_available(self):
        from django.utils import timezone
        import datetime
        slot_datetime = datetime.datetime.combine(self.date, self.start_time)
        slot_datetime = timezone.make_aware(slot_datetime)
        return not self.is_booked and slot_datetime > timezone.now()


class Booking(models.Model):
    STATUS_CONFIRMED = 'confirmed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    patient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='bookings',
        limit_choices_to={'role': 'patient'}
    )
    slot = models.OneToOneField(
        AvailabilitySlot,
        on_delete=models.CASCADE,
        related_name='booking'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_CONFIRMED)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # Google Calendar event IDs (stored after creation)
    doctor_calendar_event_id = models.CharField(max_length=200, blank=True)
    patient_calendar_event_id = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"Booking: {self.patient.get_full_name()} with Dr.{self.slot.doctor.last_name}"