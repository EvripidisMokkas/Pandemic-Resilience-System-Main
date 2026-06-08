"""
Permissions for the PRS API.

This module defines custom permission classes for the Django REST Framework
to enforce role-based access control for API endpoints.
"""
from rest_framework import permissions
from users.permissions import user_has_permission
from audit.models import AuditLog


class RoleBasedPermission(permissions.BasePermission):
    """
    Permission class that enforces role-based access control for API endpoints.
    
    To use this permission, set the `required_permission` attribute in your view:
    
    class MyViewSet(viewsets.ModelViewSet):
        permission_classes = [RoleBasedPermission]
        required_permission = 'can_manage_users'
    """
    message = "You do not have the required role permission to perform this action."
    
    def has_permission(self, request, view):
        # Check if the view has defined a required permission
        required_permission = getattr(view, 'required_permission', None)
        
        # If no specific permission is required, deny access by default
        if not required_permission:
            return False
        
        # Check if the user has the required permission
        has_perm = user_has_permission(request.user, required_permission)
        
        # Log the access attempt for auditing
        self._log_access_attempt(request, view, has_perm, required_permission)
        
        return has_perm
    
    def _log_access_attempt(self, request, view, has_permission, required_permission):
        """Log API access attempts for audit purposes"""
        if not request.user.is_authenticated:
            return
        
        # Get the view name or URL for logging
        view_name = getattr(view, 'basename', None)
        if not view_name:
            view_name = view.__class__.__name__
        
        action = 'access_denied' if not has_permission else request.method.lower()
        status = 'failure' if not has_permission else 'success'
        risk_level = 'medium' if not has_permission else 'low'
        
        # Create audit log entry
        try:
            AuditLog.objects.create(
                user=request.user,
                action=action,
                entity_affected=f"API:{view_name}",
                details=(
                    f"API access: {request.method} {request.path} - "
                    f"Permission: {required_permission} - "
                    f"Result: {'Denied' if not has_permission else 'Granted'}"
                ),
                ip_address=request.META.get('REMOTE_ADDR'),
                user_agent=request.META.get('HTTP_USER_AGENT'),
                request_path=request.path,
                http_method=request.method,
                status=status,
                risk_level=risk_level
            )
        except Exception:
            # Don't let logging failures block API access
            pass


class IsGovernmentOfficial(permissions.BasePermission):
    """Permission class for Government Official role"""
    message = "Only government officials can access this resource."
    
    def has_permission(self, request, view):
        return request.user.is_authenticated and \
               request.user.role and \
               request.user.role.name == 'Government Official'


class IsMerchant(permissions.BasePermission):
    """Permission class for Merchant role"""
    message = "Only registered merchants can access this resource."
    
    def has_permission(self, request, view):
        return request.user.is_authenticated and \
               (request.user.is_merchant or \
                (request.user.role and request.user.role.name == 'Merchant'))


class IsPublicMember(permissions.BasePermission):
    """Permission class for Public Member role"""
    message = "Only public members can access this resource."
    
    def has_permission(self, request, view):
        return request.user.is_authenticated and \
               request.user.role and \
               request.user.role.name == 'Public Member'


class IsOwnerOrAdmin(permissions.BasePermission):
    """
    Object-level permission to only allow owners of an object to edit it.
    Assumes the model instance has an `owner` attribute.
    """
    message = "You must be the owner of this object to perform this action."
    
    def has_object_permission(self, request, view, obj):
        # Allow administrators to edit any object
        if request.user.is_superuser or user_has_permission(request.user, 'can_manage_users'):
            return True
            
        # Check if the object has an owner field
        if hasattr(obj, 'user'):
            return obj.user == request.user
        elif hasattr(obj, 'owner'):
            return obj.owner == request.user
        
        # Default deny if no ownership can be determined
        return False


# Composite permissions for common use cases
class IsAuthenticatedGovernmentOfficial(permissions.IsAuthenticated):
    """Combined permission for authenticated government officials"""
    def has_permission(self, request, view):
        return super().has_permission(request, view) and \
               IsGovernmentOfficial().has_permission(request, view)


class IsAuthenticatedMerchant(permissions.IsAuthenticated):
    """Combined permission for authenticated merchants"""
    def has_permission(self, request, view):
        return super().has_permission(request, view) and \
               IsMerchant().has_permission(request, view)


class IsAuthenticatedPublicMember(permissions.IsAuthenticated):
    """Combined permission for authenticated public members"""
    def has_permission(self, request, view):
        return super().has_permission(request, view) and \
               IsPublicMember().has_permission(request, view)
