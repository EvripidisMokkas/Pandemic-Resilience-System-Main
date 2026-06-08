from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views
from . import fhir_views
from . import mobile_views

# Create a router and register our viewsets with it
router = DefaultRouter()
router.register(r'users', views.UserViewSet, basename='user')
router.register(r'roles', views.RoleViewSet, basename='role')
router.register(r'vaccination-records', views.VaccinationRecordViewSet, basename='vaccination-record')
router.register(r'documents', views.DocumentViewSet, basename='document')
router.register(r'audit-logs', views.AuditLogViewSet, basename='audit-log')

# Mobile API router
mobile_router = DefaultRouter()
mobile_router.register(r'', mobile_views.MobileAPIViewSet, basename='mobile')

# Wire up our API using automatic URL routing
urlpatterns = [
    path('', include(router.urls)),
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    
    # FHIR API endpoints
    path('fhir/', include([
        path('validate', fhir_views.validate_fhir, name='validate-fhir'),
        path('Immunization', fhir_views.immunization_list, name='immunization-list'),
        path('Immunization/<str:id>', fhir_views.immunization_detail, name='immunization-detail'),
        path('Patient', fhir_views.patient_list, name='patient-list'),
        path('Patient/<str:id>', fhir_views.patient_detail, name='patient-detail'),
    ])),
    
    # Mobile API endpoints
    path('mobile/', include([
        path('', include(mobile_router.urls)),
        path('notifications/vapid-public-key', mobile_views.vapid_public_key, name='vapid-public-key'),
        path('notifications/subscribe', mobile_views.subscribe_push, name='subscribe-push'),
        path('notifications/unsubscribe', mobile_views.unsubscribe_push, name='unsubscribe-push'),
    ])),
]
