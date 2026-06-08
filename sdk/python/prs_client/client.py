"""
Core client implementation for the Pandemic Resilience System API.
"""

import json
import logging
import requests
from typing import Dict, List, Optional, Union, Any
from datetime import datetime
from urllib.parse import urljoin

from .exceptions import PRSApiError, PRSAuthError, PRSValidationError, PRSConnectionError
from .fhir import FHIRClient
from .country import NHSClient, USCDCClient, EUDCCClient, AusMHRClient

logger = logging.getLogger("prs_client")

class PRSClient:
    """
    Main client for interacting with the Pandemic Resilience System API.
    
    This client provides methods for authentication, vaccination record management,
    and integrations with various country-specific vaccination formats.
    """
    
    def __init__(
        self, 
        api_key: Optional[str] = None, 
        base_url: str = "https://api.pandemicresilience.example.com",
        token: Optional[str] = None,
        timeout: int = 30,
        verify_ssl: bool = True,
        user_agent: Optional[str] = None
    ):
        """
        Initialize the PRS Client.
        
        Args:
            api_key: API key for authentication
            base_url: Base URL of the PRS API
            token: JWT token (if already authenticated)
            timeout: Request timeout in seconds
            verify_ssl: Whether to verify SSL certificates
            user_agent: Custom user agent string
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        
        # Set up user agent
        if user_agent:
            self.user_agent = user_agent
        else:
            from . import __version__
            self.user_agent = f"PRS-Python-SDK/{__version__}"
            
        # Set up session
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.user_agent,
            "Content-Type": "application/json",
            "Accept": "application/json"
        })
        
        if api_key:
            self.session.headers.update({
                "X-API-Key": api_key
            })
            
        if token:
            self.session.headers.update({
                "Authorization": f"Bearer {token}"
            })
            
        # Initialize sub-clients
        self._fhir = None
        self._nhs = None
        self._us_cdc = None
        self._eu_dcc = None
        self._aus_mhr = None
        
    @property
    def fhir(self) -> FHIRClient:
        """Get the FHIR client."""
        if self._fhir is None:
            self._fhir = FHIRClient(self)
        return self._fhir
        
    @property
    def nhs(self) -> NHSClient:
        """Get the NHS client for UK-specific formats."""
        if self._nhs is None:
            self._nhs = NHSClient(self)
        return self._nhs
        
    @property
    def us_cdc(self) -> USCDCClient:
        """Get the US CDC client for US-specific formats."""
        if self._us_cdc is None:
            self._us_cdc = USCDCClient(self)
        return self._us_cdc
        
    @property
    def eu_dcc(self) -> EUDCCClient:
        """Get the EU DCC client for EU Digital COVID Certificate."""
        if self._eu_dcc is None:
            self._eu_dcc = EUDCCClient(self)
        return self._eu_dcc
        
    @property
    def aus_mhr(self) -> AusMHRClient:
        """Get the Australian My Health Record client."""
        if self._aus_mhr is None:
            self._aus_mhr = AusMHRClient(self)
        return self._aus_mhr
    
    def authenticate(self, username: str, password: str) -> Dict[str, Any]:
        """
        Authenticate a user and get a JWT token.
        
        Args:
            username: User's username or email
            password: User's password
            
        Returns:
            Dict containing token information
            
        Raises:
            PRSAuthError: If authentication fails
            PRSConnectionError: If connection to the API fails
        """
        try:
            response = self.session.post(
                urljoin(self.base_url, "/api/token/"),
                json={"username": username, "password": password},
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            
            if response.status_code == 200:
                data = response.json()
                self.token = data.get("access")
                
                if self.token:
                    self.session.headers.update({
                        "Authorization": f"Bearer {self.token}"
                    })
                    
                return data
            else:
                if response.status_code == 401:
                    raise PRSAuthError("Invalid credentials")
                else:
                    self._handle_error_response(response)
                    
        except requests.exceptions.RequestException as e:
            raise PRSConnectionError(f"Connection error: {str(e)}")
            
    def get_vaccination_records(
        self, 
        page: int = 1, 
        page_size: int = 20,
        **filters
    ) -> Dict[str, Any]:
        """
        Get vaccination records.
        
        Args:
            page: Page number
            page_size: Number of records per page
            **filters: Additional filters (user_id, date_from, date_to, etc.)
            
        Returns:
            Dict containing vaccination records and pagination info
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        params = {"page": page, "page_size": page_size, **filters}
        
        return self._get("/api/vaccination-records/", params=params)
        
    def get_vaccination_record(self, record_id: str) -> Dict[str, Any]:
        """
        Get a specific vaccination record.
        
        Args:
            record_id: ID of the vaccination record
            
        Returns:
            Dict containing vaccination record data
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self._get(f"/api/vaccination-records/{record_id}/")
        
    def create_vaccination_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new vaccination record.
        
        Args:
            data: Vaccination record data
            
        Returns:
            Dict containing created vaccination record
            
        Raises:
            PRSValidationError: If the data is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self._post("/api/vaccination-records/", data=data)
        
    def update_vaccination_record(self, record_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update a vaccination record.
        
        Args:
            record_id: ID of the vaccination record
            data: Updated vaccination record data
            
        Returns:
            Dict containing updated vaccination record
            
        Raises:
            PRSValidationError: If the data is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self._put(f"/api/vaccination-records/{record_id}/", data=data)
        
    def delete_vaccination_record(self, record_id: str) -> None:
        """
        Delete a vaccination record.
        
        Args:
            record_id: ID of the vaccination record
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        self._delete(f"/api/vaccination-records/{record_id}/")
        
    def to_fhir(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a vaccination record to FHIR format.
        
        Args:
            record: Vaccination record data
            
        Returns:
            Dict containing FHIR representation of the record
        """
        return self.fhir.convert_record_to_fhir(record)
        
    def validate_fhir(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate a FHIR resource.
        
        Args:
            resource: FHIR resource to validate
            
        Returns:
            Dict containing validation results
            
        Raises:
            PRSValidationError: If the resource is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.fhir.validate_resource(resource)
        
    def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Send a GET request to the API."""
        try:
            url = urljoin(self.base_url, endpoint)
            response = self.session.get(
                url,
                params=params,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            
            return self._handle_response(response)
            
        except requests.exceptions.RequestException as e:
            raise PRSConnectionError(f"Connection error: {str(e)}")
            
    def _post(self, endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Send a POST request to the API."""
        try:
            url = urljoin(self.base_url, endpoint)
            response = self.session.post(
                url,
                json=data,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            
            return self._handle_response(response)
            
        except requests.exceptions.RequestException as e:
            raise PRSConnectionError(f"Connection error: {str(e)}")
            
    def _put(self, endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Send a PUT request to the API."""
        try:
            url = urljoin(self.base_url, endpoint)
            response = self.session.put(
                url,
                json=data,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            
            return self._handle_response(response)
            
        except requests.exceptions.RequestException as e:
            raise PRSConnectionError(f"Connection error: {str(e)}")
            
    def _delete(self, endpoint: str) -> None:
        """Send a DELETE request to the API."""
        try:
            url = urljoin(self.base_url, endpoint)
            response = self.session.delete(
                url,
                timeout=self.timeout,
                verify=self.verify_ssl
            )
            
            if response.status_code not in (200, 202, 204):
                self._handle_error_response(response)
                
        except requests.exceptions.RequestException as e:
            raise PRSConnectionError(f"Connection error: {str(e)}")
            
    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """Handle API response and return JSON data if successful."""
        if 200 <= response.status_code < 300:
            try:
                return response.json()
            except ValueError:
                # Empty response or not JSON
                return {}
        else:
            self._handle_error_response(response)
            
    def _handle_error_response(self, response: requests.Response) -> None:
        """Handle error responses from the API."""
        try:
            error_data = response.json()
            error_message = error_data.get("detail") or error_data.get("message") or str(error_data)
        except ValueError:
            error_message = response.text or f"Error: HTTP {response.status_code}"
            
        if response.status_code == 400:
            raise PRSValidationError(error_message, response=response)
        elif response.status_code == 401:
            raise PRSAuthError("Authentication required", response=response)
        elif response.status_code == 403:
            raise PRSAuthError("Permission denied", response=response)
        elif response.status_code == 404:
            raise PRSApiError(f"Resource not found: {error_message}", response=response)
        else:
            raise PRSApiError(error_message, response=response)
