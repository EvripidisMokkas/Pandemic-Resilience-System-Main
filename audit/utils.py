import secrets
import string
from django.utils import timezone

from .models import AuditLog


def generate_key(length=32):
    """Generate a secure random key"""
    alphabet = string.ascii_letters + string.digits + string.punctuation
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def log_action(request, action, entity_affected, record_id=None, details=None):
    """
    Create an audit log entry for user actions
    
    Args:
        request: HttpRequest object
        action: String representing the action (create, read, update, delete, etc.)
        entity_affected: String name of the entity affected (e.g., "User", "VaccinationRecord")
        record_id: Optional ID of the affected record
        details: Optional text details about the action
    """
    if request.user.is_authenticated:
        # Get IP address from request
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip_address = x_forwarded_for.split(',')[0].strip()
        else:
            ip_address = request.META.get('REMOTE_ADDR')
        
        AuditLog.objects.create(
            user=request.user,
            action=action,
            entity_affected=entity_affected,
            record_id=record_id,
            ip_address=ip_address,
            details=details
        )
