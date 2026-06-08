from django.urls import path
from . import views

app_name = 'vaccination'

urlpatterns = [
    # Dashboard
    path('dashboard/', views.vaccination_dashboard, name='dashboard'),
    
    # Vaccine Management
    path('vaccines/', views.vaccine_list, name='vaccine_list'),
    path('vaccines/add/', views.add_vaccine, name='add_vaccine'),
    path('vaccines/<int:vaccine_id>/edit/', views.edit_vaccine, name='edit_vaccine'),
    path('vaccines/<int:vaccine_id>/toggle-status/', views.toggle_vaccine_status, name='toggle_vaccine_status'),
    
    # Vaccination Records
    path('records/', views.vaccination_records, name='vaccination_records'),
    path('records/add/', views.add_vaccination_record, name='add_vaccination_record'),
    path('records/<int:record_id>/edit/', views.edit_vaccination_record, name='edit_vaccination_record'),
    path('records/<int:record_id>/verify/', views.verify_vaccination_record, name='verify_vaccination_record'),
    
    # FHIR Integration
    path('fhir/upload/', views.upload_fhir_record, name='upload_fhir'),
    
    # Verification Requests
    path('verification/requests/', views.verification_requests, name='verification_requests'),
    path('verification/requests/<int:request_id>/handle/', views.handle_verification_request, name='handle_verification_request'),
    path('records/<int:record_id>/request-verification/', views.request_verification, name='request_verification'),
    
    # Certificates
    path('certificates/generate/', views.generate_certificate, name='generate_certificate'),
    path('certificates/generate/<int:user_id>/', views.generate_certificate, name='generate_user_certificate'),
    path('certificates/verify/', views.verify_certificate, name='verify_certificate'),
    
    # User Records & Certificates
    path('my-records/', views.my_records, name='my_records'),
    path('my-certificates/', views.my_certificates, name='my_certificates'),
]
