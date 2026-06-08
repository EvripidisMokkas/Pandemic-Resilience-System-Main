from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard_home, name='home'),
    path('vaccinations/', views.vaccination_records, name='vaccination_records'),
    path('profile/', views.user_profile, name='profile'),
]
