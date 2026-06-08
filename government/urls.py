from django.urls import path
from . import views

app_name = 'government'

urlpatterns = [
    # Dashboard and Analytics
    path('advanced-dashboard/', views.advanced_dashboard, name='advanced_dashboard'),
    path('export-vaccination-data/', views.export_vaccination_data, name='export_vaccination_data'),
    path('supply-chain-analytics/', views.supply_chain_analytics, name='supply_chain_analytics'),
    path('geographic-distribution/', views.geographic_distribution, name='geographic_distribution'),
    
    # Supply Chain Management (Phase 2.2)
    path('critical-items/', views.critical_items_management, name='critical_items_management'),
    path('purchase-limits/', views.purchase_limit_management, name='purchase_limit_management'),
    path('inventory-tracking/', views.inventory_tracking, name='inventory_tracking'),
    
    # Vaccination Management (Phase 2.3)
    path('vaccination-records/', views.vaccination_records_management, name='vaccination_records_management'),
    path('verify-vaccination/<int:record_id>/', views.verify_vaccination_record, name='verify_vaccination_record'),
    path('vaccination-compliance/', views.vaccination_compliance_monitoring, name='vaccination_compliance_monitoring'),
    path('vaccination-coverage-report/', views.vaccination_coverage_report, name='vaccination_coverage_report'),
]
