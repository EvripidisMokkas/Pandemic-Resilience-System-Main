from django.urls import path
from . import views

app_name = 'supply_chain'

urlpatterns = [
    # Critical Items Management
    path('critical-items/', views.critical_items_management, name='critical_items_management'),
    path('critical-items/category/add/', views.add_category, name='add_category'),
    path('critical-items/category/edit/<int:category_id>/', views.edit_category, name='edit_category'),
    path('critical-items/item/add/', views.add_item, name='add_item'),
    path('critical-items/item/edit/<int:item_id>/', views.edit_item, name='edit_item'),
    
    # Purchase Limits
    path('purchase-limits/', views.purchase_limits, name='purchase_limits'),
    path('purchase-limits/add/', views.add_purchase_limit, name='add_purchase_limit'),
    path('purchase-limits/edit/<int:limit_id>/', views.edit_purchase_limit, name='edit_purchase_limit'),
    
    # Inventory Tracking
    path('inventory/', views.inventory_tracking, name='inventory_tracking'),
    path('inventory/update/', views.update_inventory, name='update_inventory'),
    
    # Purchase Records
    path('purchases/', views.purchase_records, name='purchase_records'),
    path('purchases/record/', views.record_purchase, name='record_purchase'),
    
    # Merchant Dashboard
    path('merchant-dashboard/', views.merchant_dashboard, name='merchant_dashboard'),
    
    # API Endpoints
    path('api/check-purchase-eligibility/', views.check_purchase_eligibility, name='check_purchase_eligibility'),
    path('api/find-nearby-stock/', views.find_nearby_stock, name='find_nearby_stock'),
]
