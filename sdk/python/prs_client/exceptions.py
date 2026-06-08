"""
Exception classes for the Pandemic Resilience System Python SDK.
"""

from typing import Optional, Dict, Any
import requests

class PRSError(Exception):
    """Base exception for all PRS SDK errors."""
    
    def __init__(
        self, 
        message: str, 
        response: Optional[requests.Response] = None,
        request_id: Optional[str] = None
    ):
        super().__init__(message)
        self.message = message
        self.response = response
        self.request_id = request_id
        self.status_code = response.status_code if response else None
        
        # Try to extract detailed error information
        self.details = None
        if response:
            try:
                data = response.json()
                if isinstance(data, dict):
                    self.details = data.get("errors") or data.get("detail") or data
            except (ValueError, AttributeError):
                pass
                
    def __str__(self) -> str:
        if self.status_code:
            return f"{self.message} (Status: {self.status_code})"
        return self.message

class PRSConnectionError(PRSError):
    """Exception raised when there's an issue connecting to the API."""
    pass

class PRSApiError(PRSError):
    """Exception raised when the API returns an error."""
    pass

class PRSAuthError(PRSApiError):
    """Exception raised when there's an authentication or authorization error."""
    pass

class PRSValidationError(PRSApiError):
    """Exception raised when there's a validation error with the request data."""
    
    def __init__(
        self, 
        message: str, 
        response: Optional[requests.Response] = None,
        request_id: Optional[str] = None,
        field_errors: Optional[Dict[str, Any]] = None
    ):
        super().__init__(message, response, request_id)
        self.field_errors = field_errors or {}
        
        # Try to extract field errors from response
        if response and not field_errors:
            try:
                data = response.json()
                if isinstance(data, dict):
                    self.field_errors = data.get("errors", {})
            except (ValueError, AttributeError):
                pass
                
    def __str__(self) -> str:
        base_message = super().__str__()
        if self.field_errors:
            field_messages = []
            for field, errors in self.field_errors.items():
                if isinstance(errors, list):
                    field_messages.append(f"{field}: {', '.join(errors)}")
                else:
                    field_messages.append(f"{field}: {errors}")
                    
            return f"{base_message} - {'; '.join(field_messages)}"
        return base_message
