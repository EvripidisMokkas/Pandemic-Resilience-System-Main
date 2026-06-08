"""
URL configuration for Pandemic Resilience System project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    path('', include('dashboard.urls')),
    path('accounts/', include('users.urls')),
    path('government/', include('government.urls')),
    path('merchant/', include('merchant.urls')),
    path('public/', include('public.urls')),
    path('supply-chain/', include('supply_chain.urls')),
    path('vaccination/', include('vaccination.urls')),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
