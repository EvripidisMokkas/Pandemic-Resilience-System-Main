"""
Permission utilities for the Pandemic Resilience System.
This module provides decorators and utility functions for role-based access control.
"""
from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.conf import settings

# Permission check functions
def user_has_permission(user, permission):
    """
    Check if a user has a specific permission based on their role.
    
    Args:
        user: The user object to check
        permission: The permission to check for (e.g., 'can_view_dashboard')
    
    Returns:
        bool: True if the user has the permission, False otherwise
    """
    # Superusers always have all permissions
    if user.is_superuser:
        return True
    
    # Check if the user has a role and the role has the permission
    if user.role and hasattr(user.role, permission):
        return getattr(user.role, permission)
    
    return False


# Permission decorators
def role_required(permission):
    """
    Decorator for views that checks if the user has the required permission.
    
    Args:
        permission: The required permission (e.g., 'can_view_dashboard')
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(settings.LOGIN_URL)
            
            if user_has_permission(request.user, permission):
                return view_func(request, *args, **kwargs)
            
            # Log access attempt for security audit
            if hasattr(request, 'user') and request.user.is_authenticated:
                from audit.models import AuditLog
                AuditLog.objects.create(
                    user=request.user,
                    action='access_denied',
                    entity_affected='view_access',
                    details=f"Access denied to {request.path} - missing permission: {permission}",
                    ip_address=request.META.get('REMOTE_ADDR', None),
                    user_agent=request.META.get('HTTP_USER_AGENT', None),
                    request_path=request.path,
                    http_method=request.method,
                    risk_level='medium',
                    status='failure',
                )
            
            # Show access denied message
            messages.error(request, 'Access denied: You do not have permission to access this resource.')
            
            # Redirect to dashboard or other appropriate page
            return redirect('dashboard:home')
        
        return _wrapped_view
    
    return decorator


# Common permission checks (convenience functions)
def can_view_dashboard(user):
    """Check if user can view the dashboard"""
    return user_has_permission(user, 'can_view_dashboard')


def can_manage_users(user):
    """Check if user can manage users"""
    return user_has_permission(user, 'can_manage_users')


def can_manage_critical_items(user):
    """Check if user can manage critical items"""
    return user_has_permission(user, 'can_manage_critical_items')


def can_verify_vaccination(user):
    """Check if user can verify vaccination records"""
    return user_has_permission(user, 'can_verify_vaccination')


def can_update_stock(user):
    """Check if user can update stock levels"""
    return user_has_permission(user, 'can_update_stock')


def can_access_reports(user):
    """Check if user can access reports"""
    return user_has_permission(user, 'can_access_reports')


# Context processor to make permissions available in templates
def role_permissions(request):
    """
    Context processor that adds permissions to the template context.
    
    This allows checking permissions directly in templates:
    {% if permissions.can_manage_users %}
        <a href="{% url 'users:manage' %}">Manage Users</a>
    {% endif %}
    """
    permissions = {}
    
    if request.user.is_authenticated:
        permissions = {
            'can_view_dashboard': can_view_dashboard(request.user),
            'can_manage_users': can_manage_users(request.user),
            'can_manage_critical_items': can_manage_critical_items(request.user),
            'can_verify_vaccination': can_verify_vaccination(request.user),
            'can_update_stock': can_update_stock(request.user),
            'can_access_reports': can_access_reports(request.user),
            'is_merchant': getattr(request.user, 'is_merchant', False),
        }
        
    return {'permissions': permissions}
