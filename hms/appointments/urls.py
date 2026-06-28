# hms/appointments/urls.py
from django.urls import path
from . import views

app_name = 'appointments'

urlpatterns = [
    # Doctor URLs
    path('doctor/dashboard/', views.doctor_dashboard, name='doctor_dashboard'),
    path('doctor/slots/add/', views.add_slot, name='add_slot'),
    path('doctor/slots/delete/<int:slot_id>/', views.delete_slot, name='delete_slot'),

    # Patient URLs
    path('patient/dashboard/', views.patient_dashboard, name='patient_dashboard'),
    path('patient/doctors/', views.list_doctors, name='list_doctors'),
    path('patient/doctors/<int:doctor_id>/slots/', views.doctor_slots, name='doctor_slots'),
    path('patient/book/<int:slot_id>/', views.book_slot, name='book_slot'),
]