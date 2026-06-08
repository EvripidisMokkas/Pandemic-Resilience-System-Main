"""
Middleware for handling security and permissions in the Pandemic Resilience System.
"""
import re
from django.conf import settings
from django.shortcuts import redirect
from django.contrib import messages
from django.urls import resolve, reverse
from django.contrib.auth.views import LoginView, LogoutView
from .permissions import user_has_permission


class RoleBasedAccessMiddleware:
    """
    Middleware that enforces role-based permissions for specific URL patterns.
    
    This provides a global layer of protection to ensure
    users cannot access views they don't have permission for.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        # URL patterns that require specific permissions
        # Format: (url_pattern, permission_required)
        self.permission_patterns = [
            # Dashboard access
            (r'^/dashboard/', 'can_view_dashboard'),
            
            # User management
            (r'^/users/manage/', 'can_manage_users'),
            
            # Critical items management
            (r'^/supply-chain/items/', 'can_manage_critical_items'),
            (r'^/supply-chain/limits/', 'can_manage_critical_items'),
            
            # Vaccination verification
            (r'^/vaccination/verify/', 'can_verify_vaccination'),
            
            # Stock management
            (r'^/supply-chain/inventory/', 'can_update_stock'),
            
            # Reports access
            (r'^/reports/', 'can_access_reports'),
        ]
        
        # Public URLs that are always accessible
        self.public_urls = [
            settings.LOGIN_URL,
            reverse('admin:index'),
            '/accounts/login/',
            '/accounts/logout/',
            '/accounts/register/',
            '/static/',
            '/media/',
        ]
    
    def __call__(self, request):
        # Skip middleware for unauthenticated users - they'll be redirected to login
        if not request.user.is_authenticated:
            return self.get_response(request)
        
        # Check if the URL is public
        if any(request.path.startswith(url) for url in self.public_urls):
            return self.get_response(request)
        
        # Superusers bypass all permission checks
        if request.user.is_superuser or request.user.is_staff:
            return self.get_response(request)
        
        # Check permission patterns
        for pattern, permission in self.permission_patterns:
            if re.match(pattern, request.path):
                if not user_has_permission(request.user, permission):
                    # Log access attempt
                    if 'audit.models' in settings.INSTALLED_APPS:
                        from audit.models import AuditLog
                        AuditLog.objects.create(
                            user=request.user,
                            action='access_denied',
                            entity_affected='view_access',
                            details=f"Middleware denied access to {request.path} - missing permission: {permission}",
                            ip_address=request.META.get('REMOTE_ADDR', None),
                            user_agent=request.META.get('HTTP_USER_AGENT', None),
                            request_path=request.path,
                            http_method=request.method,
                            risk_level='medium',
                            status='failure',
                        )
                    
                    messages.error(
                        request, 
                        f"Access denied: You don't have permission to access this resource."
                    )
                    return redirect('dashboard:home')
        
        # If we get here, either the URL doesn't match any protected pattern,
        # or the user has the necessary permission
        return self.get_response(request)


class SecurityHeadersMiddleware:
    """
    Middleware that adds security headers to all responses.
    
    These headers help protect against common web vulnerabilities
    such as XSS, clickjacking, and MIME sniffing.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        response = self.get_response(request)
        
        # Add security headers
        # Content Security Policy - More permissive for development
        if settings.DEBUG:
            # In development, use a more permissive CSP that allows inline scripts and Google Fonts
            response['Content-Security-Policy'] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com unpkg.com; "
                "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com fonts.googleapis.com unpkg.com; "
                "img-src 'self' data: unpkg.com *.openstreetmap.org; "
                "font-src 'self' cdnjs.cloudflare.com fonts.gstatic.com; "
                "connect-src 'self';"
            )
        else:
            # In production, use a stricter CSP with nonces or hashes for inline scripts
            response['Content-Security-Policy'] = (
                "default-src 'self'; "
                "script-src 'self' cdn.jsdelivr.net cdnjs.cloudflare.com unpkg.com; "
                "style-src 'self' 'unsafe-inline' cdn.jsdelivr.net cdnjs.cloudflare.com unpkg.com; "
                "img-src 'self' data: unpkg.com *.openstreetmap.org; "
                "font-src 'self' cdnjs.cloudflare.com fonts.gstatic.com;"
            )
        
        # Prevent MIME type sniffing
        response['X-Content-Type-Options'] = 'nosniff'
        
        # Clickjacking protection
        response['X-Frame-Options'] = 'SAMEORIGIN'
        
        # XSS protection
        response['X-XSS-Protection'] = '1; mode=block'
        
        # Referrer policy
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        # HSTS (only in production)
        if not settings.DEBUG:
            response['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        
        return response


class ActivityLoggingMiddleware:
    """
    Middleware for logging user activity.
    
    This middleware logs authenticated user actions for audit purposes.
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        # List of URL patterns to exclude from logging (to avoid excessive logs)
        self.exclude_patterns = [
            r'^/static/',
            r'^/media/',
            r'^/admin/jsi18n/',
            r'^/favicon.ico',
        ]
        
    def __call__(self, request):
        response = self.get_response(request)
        
        # Only log for authenticated users and if audit app is available
        if request.user.is_authenticated and 'audit.models' in settings.INSTALLED_APPS:
            # Skip logging for excluded patterns
            if any(re.match(pattern, request.path) for pattern in self.exclude_patterns):
                return response
                
            # Determine the action based on request method
            action_map = {
                'GET': 'read',
                'POST': 'create' if 'pk' not in request.resolver_match.kwargs else 'update',
                'PUT': 'update',
                'PATCH': 'update',
                'DELETE': 'delete'
            }
            
            try:
                # Get the resolved URL name
                url_name = resolve(request.path).url_name or request.path
                
                # Log the action
                from audit.models import AuditLog
                AuditLog.objects.create(
                    user=request.user,
                    action=action_map.get(request.method, 'other'),
                    entity_affected=url_name,
                    details=f"User accessed {request.path} via {request.method}",
                    ip_address=request.META.get('REMOTE_ADDR', None),
                    user_agent=request.META.get('HTTP_USER_AGENT', None),
                    request_path=request.path,
                    http_method=request.method,
                    risk_level='low',
                    status='success',
                )
            except Exception as e:
                # Don't let logging errors affect the response
                if settings.DEBUG:
                    print(f"Error logging activity: {str(e)}")
                    
        return response
