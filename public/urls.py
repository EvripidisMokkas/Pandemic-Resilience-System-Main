from django.urls import path
from . import views

app_name = 'public'

urlpatterns = [
    # Main public portal pages
    path('', views.public_home, name='home'),
    path('registration/', views.public_registration, name='registration'),
    path('family/', views.family_management, name='family'),
    path('profile/', views.profile_management, name='profile'),
    path('notifications/', views.notification_preferences, name='notifications'),
    
    # Family management
    path('family/add/', views.add_family_member, name='add_family_member'),
    path('family/edit/<int:member_id>/', views.edit_family_member, name='edit_family_member'),
    path('family/remove/<int:member_id>/', views.remove_family_member, name='remove_family_member'),
    
    # Critical Item Locator
    path('items/', views.item_locator, name='item_locator'),
    path('items/search/', views.item_search, name='item_search'),
    path('items/detail/<int:item_id>/', views.item_detail, name='item_detail'),
    path('items/reserve/<int:item_id>/<int:location_id>/', views.reserve_item, name='reserve_item'),
    path('items/reservations/', views.my_reservations, name='my_reservations'),
    path('items/reservations/<str:confirmation_code>/', views.reservation_detail, name='reservation_detail'),
    path('items/reservations/cancel/<str:confirmation_code>/', views.cancel_reservation, name='cancel_reservation'),
    path('items/alerts/', views.stock_alerts, name='stock_alerts'),
    path('items/alerts/create/', views.create_stock_alert, name='create_stock_alert'),
    path('items/alerts/delete/<int:alert_id>/', views.delete_stock_alert, name='delete_stock_alert'),
    
    # Personal Vaccination Management
    path('vaccinations/', views.vaccination_management, name='vaccination_management'),
    
    # Vaccination records
    path('vaccinations/records/', views.vaccination_records, name='vaccination_records'),
    path('vaccinations/records/<int:member_id>/', views.vaccination_records, name='vaccination_records'),
    path('vaccinations/records/add/', views.add_vaccination_record, name='add_vaccination_record'),
    path('vaccinations/records/add/<int:member_id>/', views.add_vaccination_record, name='add_vaccination_record_for_member'),
    path('vaccinations/records/edit/<int:record_id>/', views.edit_vaccination_record, name='edit_vaccination_record'),
    path('vaccinations/records/delete/<int:record_id>/', views.delete_vaccination_record, name='delete_vaccination_record'),
    path('vaccinations/records/upload/', views.upload_vaccination_record, name='upload_vaccination_record'),
    
    # Vaccination schedules
    path('vaccinations/schedules/', views.vaccination_schedules, name='vaccination_schedules'),
    path('vaccinations/schedules/add/', views.add_vaccination_schedule, name='add_vaccination_schedule'),
    path('vaccinations/schedules/add/<int:member_id>/', views.add_vaccination_schedule, name='add_vaccination_schedule_for_member'),
    path('vaccinations/schedules/edit/<int:schedule_id>/', views.edit_vaccination_schedule, name='edit_vaccination_schedule'),
    path('vaccinations/schedules/delete/<int:schedule_id>/', views.delete_vaccination_schedule, name='delete_vaccination_schedule'),
    path('vaccinations/schedules/complete/<int:schedule_id>/', views.mark_schedule_completed, name='mark_schedule_completed'),
    
    # Vaccination reminders
    path('vaccinations/reminders/', views.vaccination_reminders, name='vaccination_reminders'),
    path('vaccinations/reminders/add/', views.add_vaccination_reminder, name='add_vaccination_reminder'),
    path('vaccinations/reminders/add/<int:schedule_id>/', views.add_vaccination_reminder, name='add_reminder_for_schedule'),
    path('vaccinations/reminders/edit/<int:reminder_id>/', views.edit_vaccination_reminder, name='edit_vaccination_reminder'),
    path('vaccinations/reminders/delete/<int:reminder_id>/', views.delete_vaccination_reminder, name='delete_vaccination_reminder'),
    path('vaccinations/reminders/cancel/<int:reminder_id>/', views.cancel_vaccination_reminder, name='cancel_vaccination_reminder'),
    
    # Vaccination certificates
    path('vaccinations/certificates/', views.vaccination_certificates, name='vaccination_certificates'),
    path('vaccinations/certificates/generate/', views.generate_certificate, name='generate_certificate'),
    path('vaccinations/certificates/verify/', views.verify_certificate, name='verify_certificate'),
    path('vaccinations/certificates/<str:certificate_number>/', views.certificate_detail, name='certificate_detail'),
]
