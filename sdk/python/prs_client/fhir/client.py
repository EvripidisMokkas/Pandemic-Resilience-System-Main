"""
FHIR Client implementation for the Pandemic Resilience System SDK.
"""

import json
import logging
from typing import Dict, List, Optional, Union, Any
from urllib.parse import urljoin

from ..exceptions import PRSApiError, PRSValidationError, PRSConnectionError
from .validator import FHIRValidator
from .converter import FHIRConverter

logger = logging.getLogger("prs_client.fhir")

class FHIRClient:
    """
    Client for interacting with FHIR resources through the PRS API.
    
    This client provides methods for creating, retrieving, updating, and
    validating FHIR resources, with a focus on immunization records.
    """
    
    def __init__(self, parent_client):
        """
        Initialize the FHIR client.
        
        Args:
            parent_client: The parent PRSClient instance
        """
        self.client = parent_client
        self.validator = FHIRValidator(self)
        self.converter = FHIRConverter()
        
    def get_immunizations(self, **params) -> Dict[str, Any]:
        """
        Get immunization resources in FHIR format.
        
        Args:
            **params: Query parameters for filtering immunizations
            
        Returns:
            Dict containing a FHIR Bundle of immunization resources
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get("/api/fhir/Immunization", params=params)
        
    def get_immunization(self, immunization_id: str) -> Dict[str, Any]:
        """
        Get a specific immunization resource in FHIR format.
        
        Args:
            immunization_id: ID of the immunization resource
            
        Returns:
            Dict containing the FHIR immunization resource
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get(f"/api/fhir/Immunization/{immunization_id}")
        
    def create_immunization(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new immunization resource in FHIR format.
        
        Args:
            resource: FHIR immunization resource
            
        Returns:
            Dict containing the created FHIR immunization resource
            
        Raises:
            PRSValidationError: If the resource is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        # Validate the resource before sending
        self.validator.validate_resource_type(resource, "Immunization")
        
        return self.client._post("/api/fhir/Immunization", data=resource)
        
    def update_immunization(self, immunization_id: str, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update an immunization resource in FHIR format.
        
        Args:
            immunization_id: ID of the immunization resource
            resource: Updated FHIR immunization resource
            
        Returns:
            Dict containing the updated FHIR immunization resource
            
        Raises:
            PRSValidationError: If the resource is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        # Validate the resource before sending
        self.validator.validate_resource_type(resource, "Immunization")
        
        # Ensure the resource ID matches the URL
        if "id" in resource and resource["id"] != immunization_id:
            raise PRSValidationError(
                f"Resource ID ({resource['id']}) does not match URL ID ({immunization_id})"
            )
            
        return self.client._put(f"/api/fhir/Immunization/{immunization_id}", data=resource)
        
    def delete_immunization(self, immunization_id: str) -> None:
        """
        Delete an immunization resource.
        
        Args:
            immunization_id: ID of the immunization resource
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        self.client._delete(f"/api/fhir/Immunization/{immunization_id}")
        
    def get_patients(self, **params) -> Dict[str, Any]:
        """
        Get patient resources in FHIR format.
        
        Args:
            **params: Query parameters for filtering patients
            
        Returns:
            Dict containing a FHIR Bundle of patient resources
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get("/api/fhir/Patient", params=params)
        
    def get_patient(self, patient_id: str) -> Dict[str, Any]:
        """
        Get a specific patient resource in FHIR format.
        
        Args:
            patient_id: ID of the patient resource
            
        Returns:
            Dict containing the FHIR patient resource
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get(f"/api/fhir/Patient/{patient_id}")
        
    def create_patient(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new patient resource in FHIR format.
        
        Args:
            resource: FHIR patient resource
            
        Returns:
            Dict containing the created FHIR patient resource
            
        Raises:
            PRSValidationError: If the resource is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        # Validate the resource before sending
        self.validator.validate_resource_type(resource, "Patient")
        
        return self.client._post("/api/fhir/Patient", data=resource)
        
    def update_patient(self, patient_id: str, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update a patient resource in FHIR format.
        
        Args:
            patient_id: ID of the patient resource
            resource: Updated FHIR patient resource
            
        Returns:
            Dict containing the updated FHIR patient resource
            
        Raises:
            PRSValidationError: If the resource is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        # Validate the resource before sending
        self.validator.validate_resource_type(resource, "Patient")
        
        # Ensure the resource ID matches the URL
        if "id" in resource and resource["id"] != patient_id:
            raise PRSValidationError(
                f"Resource ID ({resource['id']}) does not match URL ID ({patient_id})"
            )
            
        return self.client._put(f"/api/fhir/Patient/{patient_id}", data=resource)
        
    def validate_resource(self, resource: Dict[str, Any], profile: Optional[str] = None) -> Dict[str, Any]:
        """
        Validate a FHIR resource against the FHIR specification and optionally a profile.
        
        Args:
            resource: FHIR resource to validate
            profile: Optional FHIR profile to validate against
            
        Returns:
            Dict containing validation results
            
        Raises:
            PRSValidationError: If the resource is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        data = {"resource": resource}
        if profile:
            data["profile"] = profile
            
        return self.client._post("/api/fhir/validate", data=data)
        
    def convert_record_to_fhir(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a vaccination record to FHIR Immunization format.
        
        Args:
            record: Vaccination record data
            
        Returns:
            Dict containing FHIR representation of the record
        """
        return self.converter.convert_record_to_immunization(record)
        
    def convert_fhir_to_record(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Immunization resource to a vaccination record.
        
        Args:
            resource: FHIR Immunization resource
            
        Returns:
            Dict containing vaccination record data
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        # Validate that this is an Immunization resource
        self.validator.validate_resource_type(resource, "Immunization")
        
        return self.converter.convert_immunization_to_record(resource)
