from django.urls import path
from . import views

app_name = 'merchant'

urlpatterns = [
    # Merchant registration and management
    path('register/', views.merchant_registration, name='registration'),
    path('registration-status/', views.registration_status, name='registration_status'),
    path('registration/<int:registration_id>/update/', views.update_registration, name='update_registration'),
    
    # Merchant portal dashboard
    path('dashboard/', views.merchant_dashboard, name='dashboard'),
    path('profile/', views.merchant_profile, name='profile'),
    path('profile/edit/', views.edit_merchant_profile, name='edit_profile'),
    
    # Merchant staff management
    path('staff/', views.staff_management, name='staff_management'),
    path('staff/add/', views.add_staff_member, name='add_staff'),
    path('staff/<int:staff_id>/edit/', views.edit_staff_member, name='edit_staff'),
    path('staff/<int:staff_id>/deactivate/', views.deactivate_staff_member, name='deactivate_staff'),
    
    # Merchant locations management
    path('locations/', views.location_management, name='locations'),
    path('locations/add/', views.add_location, name='add_location'),
    path('locations/<int:location_id>/edit/', views.edit_location, name='edit_location'),
    path('locations/<int:location_id>/deactivate/', views.deactivate_location, name='deactivate_location'),
    
    # Document management
    path('documents/', views.document_management, name='documents'),
    path('documents/upload/', views.upload_document, name='upload_document'),
    path('documents/<int:document_id>/view/', views.view_document, name='view_document'),
    
    # Inventory management
    path('inventory/', views.inventory_management, name='inventory'),
    path('inventory/add/', views.add_inventory, name='add_inventory'),
    path('inventory/<int:inventory_id>/update/', views.update_inventory, name='update_inventory'),
    path('inventory/export/', views.export_inventory, name='export_inventory'),
    
    # Item management
    path('items/', views.item_management, name='items'),
    path('items/create/', views.create_item, name='create_item'),
    path('items/<int:item_id>/edit/', views.edit_item, name='edit_item'),
    path('items/<int:item_id>/deactivate/', views.deactivate_item, name='deactivate_item'),
    
    # Item categories
    path('categories/', views.category_management, name='categories'),
    path('categories/create/', views.create_category, name='create_category'),
    path('categories/<int:category_id>/edit/', views.edit_category, name='edit_category'),
    
    # Customer Verification
    path('verification/', views.customer_verification, name='customer_verification'),
    path('verification/verify/', views.verify_customer, name='verify_customer'),
    path('verification/check-eligibility/', views.check_eligibility, name='check_eligibility'),
    path('verification/record-purchase/', views.record_purchase, name='record_purchase'),
    path('verification/history/', views.verification_history, name='verification_history'),
]
