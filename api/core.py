"""
API Core Module
-------------
Comprehensive API for third-party integration with the Pandemic Resilience System,
providing secure access to critical data and services.
"""

import json
import logging
import time
import uuid
import hmac
import hashlib
import base64
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Union, Tuple

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied

# Setup logging
logger = logging.getLogger(__name__)

class APIError(Exception):
    """Base exception for API errors."""
    
    def __init__(self, message, status_code=400, error_code=None):
        """
        Initialize API error.
        
        Args:
            message: Error message
            status_code: HTTP status code
            error_code: API-specific error code
        """
        self.message = message
        self.status_code = status_code
        self.error_code = error_code or "API_ERROR"
        super().__init__(self.message)

class AuthenticationError(APIError):
    """Authentication error."""
    
    def __init__(self, message="Authentication failed", error_code="AUTH_FAILED"):
        """Initialize authentication error."""
        super().__init__(message, status_code=401, error_code=error_code)

class AuthorizationError(APIError):
    """Authorization error."""
    
    def __init__(self, message="Not authorized", error_code="NOT_AUTHORIZED"):
        """Initialize authorization error."""
        super().__init__(message, status_code=403, error_code=error_code)

class ValidationError(APIError):
    """Validation error."""
    
    def __init__(self, message="Validation failed", error_code="VALIDATION_FAILED", details=None):
        """
        Initialize validation error.
        
        Args:
            message: Error message
            error_code: API-specific error code
            details: Validation error details
        """
        self.details = details or {}
        super().__init__(message, status_code=400, error_code=error_code)

class RateLimitError(APIError):
    """Rate limit error."""
    
    def __init__(self, message="Rate limit exceeded", error_code="RATE_LIMIT"):
        """Initialize rate limit error."""
        super().__init__(message, status_code=429, error_code=error_code)

class APIKeyManager:
    """Manager for API keys."""
    
    @staticmethod
    def generate_api_key() -> str:
        """
        Generate a new API key.
        
        Returns:
            str: New API key
        """
        return base64.b64encode(uuid.uuid4().bytes).decode('utf-8').rstrip('=')
        
    @staticmethod
    def generate_api_secret() -> str:
        """
        Generate a new API secret.
        
        Returns:
            str: New API secret
        """
        return base64.b64encode(uuid.uuid4().bytes + uuid.uuid4().bytes).decode('utf-8').rstrip('=')
        
    @staticmethod
    def validate_signature(api_key, signature, payload, timestamp, api_secret):
        """
        Validate request signature.
        
        Args:
            api_key: API key
            signature: Request signature
            payload: Request payload
            timestamp: Request timestamp
            api_secret: API secret
            
        Returns:
            bool: True if signature is valid
        """
        # Create message to sign
        message = f"{api_key}.{timestamp}.{payload}"
        
        # Create expected signature
        expected_signature = hmac.new(
            api_secret.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # Compare signatures
        return hmac.compare_digest(signature, expected_signature)

class RateLimiter:
    """Rate limiter for API requests."""
    
    def __init__(self, limit=100, window=3600):
        """
        Initialize rate limiter.
        
        Args:
            limit: Request limit
            window: Time window in seconds
        """
        self.limit = limit
        self.window = window
        self.requests = {}
        
    def check_rate_limit(self, api_key):
        """
        Check if rate limit is exceeded.
        
        Args:
            api_key: API key
            
        Returns:
            bool: True if rate limit is not exceeded
            
        Raises:
            RateLimitError: If rate limit is exceeded
        """
        now = time.time()
        
        # Get requests for API key
        if api_key not in self.requests:
            self.requests[api_key] = []
            
        # Remove expired requests
        self.requests[api_key] = [req_time for req_time in self.requests[api_key] 
                                 if now - req_time < self.window]
                                 
        # Check if rate limit is exceeded
        if len(self.requests[api_key]) >= self.limit:
            raise RateLimitError()
            
        # Add current request
        self.requests[api_key].append(now)
        
        return True

class APIAuthentication:
    """API authentication handler."""
    
    @staticmethod
    def authenticate_request(request):
        """
        Authenticate API request.
        
        Args:
            request: HTTP request
            
        Returns:
            Tuple[str, User]: API key and authenticated user
            
        Raises:
            AuthenticationError: If authentication fails
        """
        # Get authentication headers
        api_key = request.headers.get('X-API-Key')
        signature = request.headers.get('X-API-Signature')
        timestamp = request.headers.get('X-API-Timestamp')
        
        # Check if authentication headers are present
        if not api_key or not signature or not timestamp:
            raise AuthenticationError("Missing authentication headers")
            
        # Check if timestamp is valid (within 5 minutes)
        try:
            ts = int(timestamp)
            now = int(time.time())
            
            if abs(now - ts) > 300:
                raise AuthenticationError("Invalid timestamp")
                
        except ValueError:
            raise AuthenticationError("Invalid timestamp format")
            
        # Get API key from database
        try:
            from api.models import APIKey
            api_key_obj = APIKey.objects.get(key=api_key, is_active=True)
            
        except ImportError:
            # Fallback for development/testing
            logger.warning("API models not available, using development authentication")
            
            # Check if API key is valid
            if api_key != getattr(settings, 'DEV_API_KEY', 'test_api_key'):
                raise AuthenticationError("Invalid API key")
                
            # Get development user
            try:
                user = User.objects.get(username='api_user')
            except User.DoesNotExist:
                user = User.objects.create_user(username='api_user', email='api@example.com')
                
            return api_key, user
            
        except APIKey.DoesNotExist:
            raise AuthenticationError("Invalid API key")
            
        # Verify signature
        payload = request.body.decode('utf-8') if request.body else ''
        
        if not APIKeyManager.validate_signature(
            api_key, signature, payload, timestamp, api_key_obj.secret
        ):
            raise AuthenticationError("Invalid signature")
            
        # Return API key and user
        return api_key, api_key_obj.user

def api_view(permissions=None, rate_limit=None):
    """
    Decorator for API views.
    
    Args:
        permissions: Required permissions
        rate_limit: Rate limit (requests per hour)
        
    Returns:
        Callable: Decorated view function
    """
    permissions = permissions or []
    rate_limiter = RateLimiter(limit=rate_limit or 100)
    
    def decorator(view_func):
        @csrf_exempt
        def wrapped_view(request, *args, **kwargs):
            try:
                # Parse JSON request body
                if request.body:
                    try:
                        request.json_data = json.loads(request.body)
                    except json.JSONDecodeError:
                        raise ValidationError("Invalid JSON body")
                else:
                    request.json_data = {}
                    
                # Authenticate request
                api_key, user = APIAuthentication.authenticate_request(request)
                
                # Check rate limit
                rate_limiter.check_rate_limit(api_key)
                
                # Check permissions
                for permission in permissions:
                    if not user.has_perm(permission):
                        raise AuthorizationError(f"Missing permission: {permission}")
                        
                # Set user on request
                request.user = user
                
                # Call view function
                response_data = view_func(request, *args, **kwargs)
                
                # Convert response to JsonResponse if needed
                if isinstance(response_data, dict):
                    return JsonResponse(response_data)
                else:
                    return response_data
                    
            except APIError as e:
                # Handle API errors
                error_response = {
                    "error": {
                        "code": e.error_code,
                        "message": e.message
                    }
                }
                
                # Add validation error details if available
                if hasattr(e, 'details') and e.details:
                    error_response["error"]["details"] = e.details
                    
                return JsonResponse(error_response, status=e.status_code)
                
            except Exception as e:
                # Log unexpected errors
                logger.exception("Unexpected error in API view")
                
                # Return generic error response
                error_response = {
                    "error": {
                        "code": "SERVER_ERROR",
                        "message": "An unexpected error occurred"
                    }
                }
                
                return JsonResponse(error_response, status=500)
                
        return wrapped_view
        
    return decorator

def validate_request_data(data, schema):
    """
    Validate request data against schema.
    
    Args:
        data: Request data
        schema: Validation schema
        
    Raises:
        ValidationError: If validation fails
    """
    errors = {}
    
    # Check required fields
    for field, field_schema in schema.items():
        if field_schema.get('required', False) and field not in data:
            errors[field] = "This field is required"
            
    # Validate field values
    for field, value in data.items():
        if field not in schema:
            continue
            
        field_schema = schema[field]
        field_type = field_schema.get('type')
        
        # Check field type
        if field_type == 'string' and not isinstance(value, str):
            errors[field] = "This field must be a string"
        elif field_type == 'number' and not isinstance(value, (int, float)):
            errors[field] = "This field must be a number"
        elif field_type == 'integer' and not isinstance(value, int):
            errors[field] = "This field must be an integer"
        elif field_type == 'boolean' and not isinstance(value, bool):
            errors[field] = "This field must be a boolean"
        elif field_type == 'array' and not isinstance(value, list):
            errors[field] = "This field must be an array"
        elif field_type == 'object' and not isinstance(value, dict):
            errors[field] = "This field must be an object"
            
        # Check string length
        if field_type == 'string' and isinstance(value, str):
            min_length = field_schema.get('minLength')
            max_length = field_schema.get('maxLength')
            
            if min_length is not None and len(value) < min_length:
                errors[field] = f"This field must be at least {min_length} characters long"
            elif max_length is not None and len(value) > max_length:
                errors[field] = f"This field must be at most {max_length} characters long"
                
        # Check numeric range
        if field_type in ['number', 'integer'] and isinstance(value, (int, float)):
            minimum = field_schema.get('minimum')
            maximum = field_schema.get('maximum')
            
            if minimum is not None and value < minimum:
                errors[field] = f"This field must be at least {minimum}"
            elif maximum is not None and value > maximum:
                errors[field] = f"This field must be at most {maximum}"
                
        # Check enum values
        if 'enum' in field_schema and value not in field_schema['enum']:
            enum_values = ', '.join(str(v) for v in field_schema['enum'])
            errors[field] = f"This field must be one of: {enum_values}"
            
    # Raise validation error if there are any errors
    if errors:
        raise ValidationError("Validation failed", details=errors)

def paginate_queryset(queryset, page=1, page_size=20):
    """
    Paginate a queryset.
    
    Args:
        queryset: Django queryset
        page: Page number
        page_size: Page size
        
    Returns:
        Dict: Pagination results
    """
    # Convert page and page_size to integers
    try:
        page = int(page)
        page_size = int(page_size)
    except ValueError:
        page = 1
        page_size = 20
        
    # Ensure page and page_size are positive
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    
    # Calculate offset and limit
    offset = (page - 1) * page_size
    
    # Get total count
    total_count = queryset.count()
    
    # Paginate queryset
    paginated_queryset = queryset[offset:offset + page_size]
    
    # Create pagination metadata
    total_pages = (total_count + page_size - 1) // page_size
    
    pagination = {
        "page": page,
        "pageSize": page_size,
        "totalCount": total_count,
        "totalPages": total_pages,
        "hasNextPage": page < total_pages,
        "hasPreviousPage": page > 1
    }
    
    return {
        "data": paginated_queryset,
        "pagination": pagination
    }
