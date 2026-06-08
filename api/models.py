"""
API Models Module
--------------
Models for API management, including API keys, permissions, and usage tracking.
"""

import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

class APIKey(models.Model):
    """API key for authenticating API requests."""
    
    # Key types
    KEY_TYPE_CHOICES = (
        ('production', 'Production'),
        ('development', 'Development'),
        ('test', 'Test'),
    )
    
    # Fields
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='api_keys')
    name = models.CharField(max_length=100)
    key = models.CharField(max_length=64, unique=True)
    secret = models.CharField(max_length=128)
    key_type = models.CharField(max_length=20, choices=KEY_TYPE_CHOICES, default='development')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    allowed_ips = models.TextField(blank=True, null=True, 
                                   help_text="Comma-separated list of allowed IP addresses")
    allowed_origins = models.TextField(blank=True, null=True, 
                                      help_text="Comma-separated list of allowed origins")
    rate_limit_override = models.IntegerField(null=True, blank=True, 
                                             help_text="Custom rate limit (requests per hour)")
    
    class Meta:
        verbose_name = "API Key"
        verbose_name_plural = "API Keys"
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.name} ({self.key_type})"
        
    def save(self, *args, **kwargs):
        """Override save to ensure key and secret are set."""
        from api.core import APIKeyManager
        
        # Generate key and secret if not set
        if not self.key:
            self.key = APIKeyManager.generate_api_key()
            
        if not self.secret:
            self.secret = APIKeyManager.generate_api_secret()
            
        super().save(*args, **kwargs)
        
    def update_last_used(self):
        """Update last used timestamp."""
        self.last_used_at = timezone.now()
        self.save(update_fields=['last_used_at'])
        
    def get_allowed_ips(self):
        """Get list of allowed IP addresses."""
        if not self.allowed_ips:
            return []
            
        return [ip.strip() for ip in self.allowed_ips.split(',') if ip.strip()]
        
    def get_allowed_origins(self):
        """Get list of allowed origins."""
        if not self.allowed_origins:
            return []
            
        return [origin.strip() for origin in self.allowed_origins.split(',') if origin.strip()]

class APIPermission(models.Model):
    """Custom API permission for fine-grained access control."""
    
    # Fields
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    api_key = models.ForeignKey(APIKey, on_delete=models.CASCADE, related_name='permissions')
    resource = models.CharField(max_length=100)
    action = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "API Permission"
        verbose_name_plural = "API Permissions"
        ordering = ['resource', 'action']
        unique_together = ('api_key', 'resource', 'action')
        
    def __str__(self):
        return f"{self.resource}:{self.action}"

class APIUsage(models.Model):
    """API usage tracking."""
    
    # Fields
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    api_key = models.ForeignKey(APIKey, on_delete=models.CASCADE, related_name='usage')
    endpoint = models.CharField(max_length=255)
    method = models.CharField(max_length=10)
    status_code = models.IntegerField()
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True, null=True)
    request_data = models.TextField(blank=True, null=True)
    response_data = models.TextField(blank=True, null=True)
    processing_time = models.FloatField(help_text="Request processing time in seconds")
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = "API Usage"
        verbose_name_plural = "API Usage"
        ordering = ['-timestamp']
        
    def __str__(self):
        return f"{self.endpoint} ({self.status_code})"

class APISubscription(models.Model):
    """API subscription plan."""
    
    # Subscription tiers
    TIER_CHOICES = (
        ('free', 'Free'),
        ('basic', 'Basic'),
        ('premium', 'Premium'),
        ('enterprise', 'Enterprise'),
    )
    
    # Fields
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='api_subscription')
    tier = models.CharField(max_length=20, choices=TIER_CHOICES, default='free')
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Limits
    rate_limit = models.IntegerField(default=100, help_text="Requests per hour")
    max_keys = models.IntegerField(default=1, help_text="Maximum number of API keys")
    
    class Meta:
        verbose_name = "API Subscription"
        verbose_name_plural = "API Subscriptions"
        ordering = ['-created_at']
        
    def __str__(self):
        return f"{self.user.username} - {self.get_tier_display()}"
        
    def is_expired(self):
        """Check if subscription is expired."""
        if not self.expires_at:
            return False
            
        return timezone.now() > self.expires_at
