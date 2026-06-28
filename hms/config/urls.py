# hms/config/urls.py
from django.contrib import admin
from django.urls import path, include
from accounts import views as account_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('appointments/', include('appointments.urls', namespace='appointments')),
    path('dashboard/', account_views.dashboard, name='dashboard'),
    path('', account_views.login_view, name='home'),
]