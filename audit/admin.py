from django.contrib import admin
from .models import AuditLog, SecurityEvent
from .encryption import EncryptionKey


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'entity_affected', 'action_time', 'status', 'risk_level', 'ip_address')
    list_filter = ('action', 'action_time', 'risk_level', 'status', 'is_reviewed')
    search_fields = ('user__full_name', 'user__email', 'entity_affected', 'details', 'user_agent')
    date_hierarchy = 'action_time'
    readonly_fields = (
        'user', 'user_role', 'action', 'action_time', 'status', 'risk_level', 
        'entity_affected', 'object_id', 'content_type',
        'data_before', 'data_after', 'ip_address', 'user_agent',
        'request_path', 'http_method', 'details'
    )
    fieldsets = (
        ('User Information', {
            'fields': ('user', 'user_role')
        }),
        ('Action Details', {
            'fields': ('action', 'action_time', 'status', 'risk_level', 'entity_affected')
        }),
        ('Target Information', {
            'fields': ('content_type', 'object_id')
        }),
        ('Data Changes', {
            'fields': ('data_before', 'data_after')
        }),
        ('Request Information', {
            'fields': ('ip_address', 'user_agent', 'request_path', 'http_method')
        }),
        ('Additional Information', {
            'fields': ('details', 'is_reviewed', 'reviewed_by', 'review_time')
        }),
    )


@admin.register(EncryptionKey)
class EncryptionKeyAdmin(admin.ModelAdmin):
    list_display = ('key_type', 'owner', 'created_date', 'active')
    list_filter = ('key_type', 'active', 'created_date')
    search_fields = ('owner',)
    date_hierarchy = 'created_date'
    readonly_fields = ('created_date',)


@admin.register(SecurityEvent)
class SecurityEventAdmin(admin.ModelAdmin):
    list_display = ('event_type', 'severity', 'status', 'detected_at', 'user')
    list_filter = ('event_type', 'severity', 'status', 'detected_at')
    search_fields = ('description', 'user__full_name', 'user__email', 'ip_address')
    date_hierarchy = 'detected_at'
    readonly_fields = ('detected_at',)
    fieldsets = (
        ('Event Classification', {
            'fields': ('event_type', 'severity', 'status')
        }),
        ('Detection Information', {
            'fields': ('detected_at', 'description')
        }),
        ('User Information', {
            'fields': ('user', 'ip_address', 'user_agent', 'location_data')
        }),
        ('Response Tracking', {
            'fields': ('assigned_to', 'mitigated_at', 'mitigation_notes')
        }),
        ('Technical Details', {
            'fields': ('raw_data',),
            'classes': ('collapse',)
        }),
    )
