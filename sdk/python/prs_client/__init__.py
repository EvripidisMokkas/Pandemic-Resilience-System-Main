"""
Pandemic Resilience System Python SDK
------------------------------------

A comprehensive SDK for integrating with the Pandemic Resilience System API,
with full support for NHS FHIR and other international vaccination record standards.
"""

__version__ = "0.1.0"

from .client import PRSClient
from .exceptions import PRSApiError, PRSAuthError, PRSValidationError, PRSConnectionError

__all__ = [
    "PRSClient",
    "PRSApiError",
    "PRSAuthError",
    "PRSValidationError",
    "PRSConnectionError"
]
