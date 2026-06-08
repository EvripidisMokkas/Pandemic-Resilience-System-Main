from django.db import models
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils import timezone
import json

from users.models import User


class AuditLog(models.Model):
    """Enhanced model for tracking user actions in the system with security focus"""
    # Action categories
    ACTION_TYPES = (
        # Data operations
        ('create', 'Create'),
        ('read', 'Read'),
        ('update', 'Update'),
        ('delete', 'Delete'),
        
        # Authentication events
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('login_failed', 'Failed Login'),
        ('password_change', 'Password Change'),
        ('password_reset', 'Password Reset'),
        ('mfa_enabled', 'MFA Enabled'),
        ('mfa_disabled', 'MFA Disabled'),
        
        # Security events
        ('access_denied', 'Access Denied'),
        ('permission_change', 'Permission Change'),
        ('role_change', 'Role Change'),
        ('suspicious_activity', 'Suspicious Activity'),
        ('data_export', 'Data Export'),
        ('encrypt_data', 'Data Encryption'),
        ('decrypt_data', 'Data Decryption'),
        
        # System events
        ('system_error', 'System Error'),
        ('configuration_change', 'Configuration Change'),
        
        # Supply chain specific
        ('purchase_limit_set', 'Purchase Limit Set'),
        ('purchase_attempt', 'Purchase Attempt'),
        ('inventory_update', 'Inventory Update'),
        
        # Vaccination related
        ('vaccination_record_added', 'Vaccination Record Added'),
        ('vaccination_record_verified', 'Vaccination Record Verified'),
        ('vaccination_record_rejected', 'Vaccination Record Rejected'),
        
        ('other', 'Other'),
    )
    
    # Risk levels for security events
    RISK_LEVELS = (
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    )
    
    # User who performed the action (can be null for system events)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, related_name='audit_logs', null=True)
    user_role = models.CharField(max_length=100, blank=True, null=True)  # Store role at time of action
    
    # Action details
    action = models.CharField(max_length=50, choices=ACTION_TYPES)
    action_time = models.DateTimeField(default=timezone.now)  # When the action happened
    status = models.CharField(max_length=20, default='success')  # success, failure, etc.
    risk_level = models.CharField(max_length=10, choices=RISK_LEVELS, default='low')
    
    # Target information - what was affected (Generic relation to any model)
    entity_affected = models.CharField(max_length=100)
    content_type = models.ForeignKey(ContentType, on_delete=models.SET_NULL, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Data before and after (for updates)
    data_before = models.JSONField(null=True, blank=True)
    data_after = models.JSONField(null=True, blank=True)
    
    # Network details
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, null=True)
    request_path = models.CharField(max_length=255, blank=True, null=True)
    http_method = models.CharField(max_length=10, blank=True, null=True)  # GET, POST, etc.
    
    # Additional information
    details = models.TextField(blank=True, null=True)
    is_reviewed = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, 
        null=True, blank=True, 
        related_name='reviewed_logs'
    )
    review_time = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-action_time']
        indexes = [
            models.Index(fields=['action_time']),
            models.Index(fields=['user']),
            models.Index(fields=['action']),
            models.Index(fields=['risk_level']),
            models.Index(fields=['entity_affected']),
        ]
    
    def __str__(self):
        user_str = self.user.full_name if self.user else 'System'
        return f"{user_str} - {self.get_action_display()} - {self.action_time}"
    
    def mark_as_reviewed(self, reviewed_by):
        self.is_reviewed = True
        self.reviewed_by = reviewed_by
        self.review_time = timezone.now()
        self.save()


class SecurityEvent(models.Model):
    """Model for tracking security-specific events that need additional monitoring"""
    EVENT_TYPES = (
        ('brute_force', 'Brute Force Attempt'),
        ('unusual_login', 'Unusual Login Location'),
        ('multiple_failed_logins', 'Multiple Failed Logins'),
        ('sensitive_data_access', 'Sensitive Data Access'),
        ('unauthorized_access_attempt', 'Unauthorized Access Attempt'),
        ('system_abuse', 'System Abuse'),
        ('api_abuse', 'API Abuse'),
        ('data_exfiltration', 'Potential Data Exfiltration'),
        ('malware_detected', 'Malware Activity Detected'),
    )
    
    SEVERITY_LEVELS = (
        ('info', 'Informational'),
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    )
    
    STATUS_CHOICES = (
        ('new', 'New'),
        ('investigating', 'Under Investigation'),
        ('resolved', 'Resolved'),
        ('false_positive', 'False Positive'),
        ('escalated', 'Escalated'),
    )
    
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)
    severity = models.CharField(max_length=10, choices=SEVERITY_LEVELS)
    detected_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    
    # Related entities
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, 
        null=True, blank=True,
        related_name='security_events'
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, null=True)
    location_data = models.JSONField(null=True, blank=True)  # Store geolocation data if available
    
    # Event details
    description = models.TextField()
    raw_data = models.JSONField(null=True, blank=True)  # Store raw event data
    related_events = models.ManyToManyField('self', blank=True, symmetrical=False)
    
    # Response tracking
    assigned_to = models.ForeignKey(
        User, on_delete=models.SET_NULL, 
        null=True, blank=True,
        related_name='assigned_security_events'
    )
    mitigated_at = models.DateTimeField(null=True, blank=True)
    mitigation_notes = models.TextField(blank=True, null=True)
    
    class Meta:
        ordering = ['-detected_at']
        indexes = [
            models.Index(fields=['event_type']),
            models.Index(fields=['severity']),
            models.Index(fields=['status']),
            models.Index(fields=['user']),
            models.Index(fields=['detected_at']),
        ]
    
    def __str__(self):
        return f"{self.get_event_type_display()} - {self.severity} - {self.detected_at}"
    
    def escalate(self, notes=None):
        """Escalate the security event"""
        self.status = 'escalated'
        if notes:
            if self.mitigation_notes:
                self.mitigation_notes += f"\n\nESCALATED: {notes}"
            else:
                self.mitigation_notes = f"ESCALATED: {notes}"
        self.save()
    
    def resolve(self, user, notes=None):
        """Mark the security event as resolved"""
        self.status = 'resolved'
        self.assigned_to = user
        self.mitigated_at = timezone.now()
        if notes:
            if self.mitigation_notes:
                self.mitigation_notes += f"\n\nRESOLVED: {notes}"
            else:
                self.mitigation_notes = f"RESOLVED: {notes}"
        self.save()
