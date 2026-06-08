"""
FHIR Validator implementation for the Pandemic Resilience System SDK.
"""

import json
import logging
from typing import Dict, List, Optional, Union, Any, Set

from ..exceptions import PRSValidationError

logger = logging.getLogger("prs_client.fhir.validator")

class FHIRValidator:
    """
    Validator for FHIR resources.
    
    This class provides methods for validating FHIR resources against
    the FHIR specification and specific profiles, with a focus on
    immunization and vaccination records.
    """
    
    # Set of supported FHIR resource types
    SUPPORTED_RESOURCE_TYPES = {
        "Patient",
        "Practitioner",
        "Organization",
        "Location",
        "Immunization",
        "ImmunizationRecommendation",
        "ImmunizationEvaluation",
        "Observation",
        "Condition",
        "AllergyIntolerance",
        "DocumentReference",
        "Bundle"
    }
    
    def __init__(self, fhir_client):
        """
        Initialize the FHIR validator.
        
        Args:
            fhir_client: The FHIRClient instance
        """
        self.fhir_client = fhir_client
        
    def validate_resource_type(self, resource: Dict[str, Any], expected_type: Optional[str] = None) -> bool:
        """
        Validate that a resource has a valid resourceType.
        
        Args:
            resource: FHIR resource to validate
            expected_type: Optional expected resource type
            
        Returns:
            True if resource type is valid
            
        Raises:
            PRSValidationError: If the resource type is invalid or unexpected
        """
        if not isinstance(resource, dict):
            raise PRSValidationError("FHIR resource must be a dictionary")
            
        if "resourceType" not in resource:
            raise PRSValidationError("FHIR resource must have a resourceType")
            
        resource_type = resource["resourceType"]
        
        if resource_type not in self.SUPPORTED_RESOURCE_TYPES:
            raise PRSValidationError(
                f"Unsupported FHIR resource type: {resource_type}. "
                f"Supported types: {', '.join(sorted(self.SUPPORTED_RESOURCE_TYPES))}"
            )
            
        if expected_type and resource_type != expected_type:
            raise PRSValidationError(
                f"Unexpected FHIR resource type: {resource_type}. Expected: {expected_type}"
            )
            
        return True
        
    def validate_required_fields(self, resource: Dict[str, Any], required_fields: Dict[str, Any]) -> bool:
        """
        Validate that a resource has all required fields.
        
        Args:
            resource: FHIR resource to validate
            required_fields: Dictionary mapping field paths to error messages
            
        Returns:
            True if all required fields are present
            
        Raises:
            PRSValidationError: If any required field is missing
        """
        missing_fields = []
        
        for field_path, error_message in required_fields.items():
            parts = field_path.split(".")
            current = resource
            
            for part in parts:
                if isinstance(current, dict) and part in current:
                    current = current[part]
                else:
                    missing_fields.append((field_path, error_message))
                    break
                    
        if missing_fields:
            errors = [f"{path}: {message}" for path, message in missing_fields]
            raise PRSValidationError(
                f"Missing required fields: {', '.join(path for path, _ in missing_fields)}",
                field_errors={path: message for path, message in missing_fields}
            )
            
        return True
        
    def validate_immunization(self, resource: Dict[str, Any]) -> bool:
        """
        Validate an Immunization resource.
        
        Args:
            resource: FHIR Immunization resource to validate
            
        Returns:
            True if the resource is valid
            
        Raises:
            PRSValidationError: If the resource is invalid
        """
        # Validate resource type
        self.validate_resource_type(resource, "Immunization")
        
        # Validate required fields
        required_fields = {
            "status": "Immunization status is required",
            "vaccineCode": "Vaccine code is required",
            "patient": "Patient reference is required",
            "occurrenceDateTime": "Occurrence date/time is required"
        }
        
        self.validate_required_fields(resource, required_fields)
        
        # Validate status
        valid_statuses = {"completed", "entered-in-error", "not-done"}
        status = resource.get("status")
        
        if status not in valid_statuses:
            raise PRSValidationError(
                f"Invalid Immunization status: {status}. "
                f"Valid values: {', '.join(sorted(valid_statuses))}"
            )
            
        # Validate patient reference
        patient = resource.get("patient", {})
        if not isinstance(patient, dict) or "reference" not in patient:
            raise PRSValidationError("Patient reference must include a reference field")
            
        return True
        
    def validate_patient(self, resource: Dict[str, Any]) -> bool:
        """
        Validate a Patient resource.
        
        Args:
            resource: FHIR Patient resource to validate
            
        Returns:
            True if the resource is valid
            
        Raises:
            PRSValidationError: If the resource is invalid
        """
        # Validate resource type
        self.validate_resource_type(resource, "Patient")
        
        # No specific required fields for Patient in our implementation,
        # but we could add validation for name, gender, birthDate, etc.
        
        return True
        
    def validate_bundle(self, resource: Dict[str, Any]) -> bool:
        """
        Validate a Bundle resource.
        
        Args:
            resource: FHIR Bundle resource to validate
            
        Returns:
            True if the resource is valid
            
        Raises:
            PRSValidationError: If the resource is invalid
        """
        # Validate resource type
        self.validate_resource_type(resource, "Bundle")
        
        # Validate required fields
        required_fields = {
            "type": "Bundle type is required",
            "entry": "Bundle must have entries"
        }
        
        self.validate_required_fields(resource, required_fields)
        
        # Validate bundle type
        valid_types = {
            "document", "message", "transaction", "transaction-response",
            "batch", "batch-response", "history", "searchset", "collection"
        }
        
        bundle_type = resource.get("type")
        if bundle_type not in valid_types:
            raise PRSValidationError(
                f"Invalid Bundle type: {bundle_type}. "
                f"Valid values: {', '.join(sorted(valid_types))}"
            )
            
        # Validate entries
        entries = resource.get("entry", [])
        if not isinstance(entries, list):
            raise PRSValidationError("Bundle entries must be a list")
            
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise PRSValidationError(f"Bundle entry {i} must be a dictionary")
                
            if "resource" not in entry:
                raise PRSValidationError(f"Bundle entry {i} must have a resource")
                
            resource_entry = entry["resource"]
            try:
                self.validate_resource_type(resource_entry)
            except PRSValidationError as e:
                raise PRSValidationError(f"Invalid resource in Bundle entry {i}: {str(e)}")
                
        return True
        
    def validate_nhs_extensions(self, resource: Dict[str, Any]) -> bool:
        """
        Validate NHS-specific extensions in a FHIR resource.
        
        Args:
            resource: FHIR resource to validate
            
        Returns:
            True if the extensions are valid
            
        Raises:
            PRSValidationError: If any NHS extension is invalid
        """
        # Check for extensions
        extensions = resource.get("extension", [])
        
        for i, extension in enumerate(extensions):
            url = extension.get("url", "")
            
            # Validate NHS Number extension
            if url == "https://fhir.nhs.uk/StructureDefinition/Extension-UKCore-NHSNumber":
                value_identifier = extension.get("valueIdentifier", {})
                system = value_identifier.get("system")
                value = value_identifier.get("value")
                
                if system != "https://fhir.nhs.uk/Id/nhs-number":
                    raise PRSValidationError(
                        f"Invalid system for NHS Number extension: {system}"
                    )
                    
                if not value or not isinstance(value, str) or len(value) != 10:
                    raise PRSValidationError(
                        f"Invalid NHS Number: {value}. Must be a 10-digit string."
                    )
                    
                # Check NHS Number validity using the check digit algorithm
                try:
                    check_digit = int(value[9])
                    weights = [10, 9, 8, 7, 6, 5, 4, 3, 2]
                    total = sum(int(value[i]) * weights[i] for i in range(9))
                    check_value = 11 - (total % 11)
                    
                    if check_value == 11:
                        check_value = 0
                        
                    if check_digit != check_value:
                        raise PRSValidationError(
                            f"Invalid NHS Number checksum: {value}"
                        )
                except (ValueError, IndexError):
                    raise PRSValidationError(
                        f"Invalid NHS Number format: {value}"
                    )
            
            # Validate other NHS extensions as needed
            
        return True
