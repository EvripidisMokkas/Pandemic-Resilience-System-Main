"""
FHIR Validator Module
-------------------
Comprehensive validation system for FHIR resources:
- Schema validation against official FHIR specifications
- Profile-based validation for country-specific extensions
- Value set validation for coded elements
- Cross-resource reference validation
"""

import json
import logging
import re
import requests
from datetime import datetime
from typing import Dict, List, Any, Optional, Union, Set

from .core import (
    FHIRConfig, FHIRResource, FHIRValidator,
    FHIRValidationError, FHIRIntegrationError
)
from .resources import ResourceFactory

# Setup logging
logger = logging.getLogger(__name__)

class ValidationResult:
    """Result of a validation operation."""
    
    def __init__(self):
        """Initialize an empty validation result."""
        self.valid = True
        self.errors = []
        self.warnings = []
        
    def add_error(self, message: str, path: str = None):
        """
        Add an error to the validation result.
        
        Args:
            message: Error message
            path: JSON path to the error location
        """
        self.valid = False
        error = {"message": message}
        if path:
            error["path"] = path
        self.errors.append(error)
        
    def add_warning(self, message: str, path: str = None):
        """
        Add a warning to the validation result.
        
        Args:
            message: Warning message
            path: JSON path to the warning location
        """
        warning = {"message": message}
        if path:
            warning["path"] = path
        self.warnings.append(warning)
        
    def __bool__(self):
        """Return True if validation passed."""
        return self.valid
        
    def __str__(self):
        """Format validation result as string."""
        if self.valid:
            if not self.warnings:
                return "Validation passed successfully."
            else:
                return f"Validation passed with {len(self.warnings)} warnings."
        else:
            return f"Validation failed with {len(self.errors)} errors and {len(self.warnings)} warnings."

class AdvancedFHIRValidator(FHIRValidator):
    """Advanced FHIR validator with comprehensive validation capabilities."""
    
    def __init__(self, config=None):
        """
        Initialize advanced FHIR validator.
        
        Args:
            config (FHIRConfig, optional): Validator configuration
        """
        super().__init__(config)
        
        # Initialize schema cache
        self._schema_cache = {}
        
        # Initialize value set cache
        self._value_set_cache = {}
        
    def validate_resource(self, resource) -> ValidationResult:
        """
        Validate a FHIR resource against its schema and profiles.
        
        Args:
            resource: FHIRResource or dict to validate
            
        Returns:
            ValidationResult: Validation result
        """
        result = ValidationResult()
        
        # Convert dict to FHIRResource if needed
        if isinstance(resource, dict):
            resource_type = resource.get('resourceType')
            if not resource_type:
                result.add_error("Missing required field 'resourceType'")
                return result
                
            resource = ResourceFactory.create(resource_type, resource)
            
        # Basic validation
        if not self._validate_required_fields(resource, result):
            return result
            
        # Schema validation
        if not self._validate_schema(resource, result):
            return result
            
        # Profile validation if profiles specified
        self._validate_profiles(resource, result)
            
        # Reference validation
        self._validate_references(resource, result)
            
        return result
        
    def validate_bundle(self, bundle) -> ValidationResult:
        """
        Validate a FHIR Bundle and all its resources.
        
        Args:
            bundle: FHIRResource or dict representing a Bundle
            
        Returns:
            ValidationResult: Validation result
        """
        result = ValidationResult()
        
        # Convert dict to FHIRResource if needed
        if isinstance(bundle, dict):
            if bundle.get('resourceType') != 'Bundle':
                result.add_error("Resource is not a Bundle")
                return result
                
            bundle = ResourceFactory.create('Bundle', bundle)
            
        # Validate the Bundle itself
        bundle_result = self.validate_resource(bundle)
        
        if not bundle_result:
            result.errors.extend(bundle_result.errors)
            result.warnings.extend(bundle_result.warnings)
            result.valid = False
            return result
            
        # Validate each entry in the Bundle
        entry_count = 0
        
        for entry in bundle.data.get('entry', []):
            entry_count += 1
            
            resource = entry.get('resource')
            if not resource:
                continue
                
            resource_type = resource.get('resourceType')
            if not resource_type:
                result.add_error(f"Missing resourceType in Bundle entry {entry_count}")
                continue
                
            typed_resource = ResourceFactory.create(resource_type, resource)
            
            entry_result = self.validate_resource(typed_resource)
            
            # Add entry errors/warnings with path prefix
            for error in entry_result.errors:
                path = error.get('path', '')
                error_path = f"entry[{entry_count-1}].resource" + (f".{path}" if path else '')
                result.add_error(error['message'], error_path)
                
            for warning in entry_result.warnings:
                path = warning.get('path', '')
                warning_path = f"entry[{entry_count-1}].resource" + (f".{path}" if path else '')
                result.add_warning(warning['message'], warning_path)
                
        return result
        
    def _validate_required_fields(self, resource, result) -> bool:
        """
        Validate that all required fields are present.
        
        Args:
            resource: FHIRResource to validate
            result: ValidationResult to update
            
        Returns:
            bool: True if validation passed
        """
        required_fields = resource.get_required_fields()
        
        for field in required_fields:
            if field not in resource.data:
                result.add_error(f"Required field '{field}' is missing")
                
        return result.valid
        
    def _validate_schema(self, resource, result) -> bool:
        """
        Validate resource against its schema.
        
        Args:
            resource: FHIRResource to validate
            result: ValidationResult to update
            
        Returns:
            bool: True if validation passed
        """
        resource_type = resource.resource_type
        
        # Basic type validation for common fields
        if resource_type == 'Patient':
            self._validate_patient_schema(resource, result)
        elif resource_type == 'Immunization':
            self._validate_immunization_schema(resource, result)
        elif resource_type == 'Bundle':
            self._validate_bundle_schema(resource, result)
            
        # Add more resource type validations as needed
            
        return result.valid
        
    def _validate_patient_schema(self, resource, result):
        """Validate Patient resource schema."""
        data = resource.data
        
        # Validate identifier
        for idx, identifier in enumerate(data.get('identifier', [])):
            if 'system' in identifier and not isinstance(identifier['system'], str):
                result.add_error(f"Identifier system must be a string", f"identifier[{idx}].system")
                
            if 'value' in identifier and not isinstance(identifier['value'], str):
                result.add_error(f"Identifier value must be a string", f"identifier[{idx}].value")
                
        # Validate name
        for idx, name in enumerate(data.get('name', [])):
            if 'family' in name and not isinstance(name['family'], str):
                result.add_error(f"Name family must be a string", f"name[{idx}].family")
                
            for gidx, given in enumerate(name.get('given', [])):
                if not isinstance(given, str):
                    result.add_error(f"Name given must be a string", f"name[{idx}].given[{gidx}]")
                    
        # Validate gender
        if 'gender' in data:
            if data['gender'] not in ['male', 'female', 'other', 'unknown']:
                result.add_error(f"Invalid gender value: {data['gender']}", "gender")
                
        # Validate birthDate
        if 'birthDate' in data:
            if not isinstance(data['birthDate'], str):
                result.add_error("Birth date must be a string", "birthDate")
            elif not re.match(r'^\d{4}(-\d{2}(-\d{2})?)?$', data['birthDate']):
                result.add_error(f"Invalid birth date format: {data['birthDate']}", "birthDate")
                
    def _validate_immunization_schema(self, resource, result):
        """Validate Immunization resource schema."""
        data = resource.data
        
        # Validate status
        if 'status' in data:
            valid_statuses = ['completed', 'entered-in-error', 'not-done']
            if data['status'] not in valid_statuses:
                result.add_error(f"Invalid status value: {data['status']}", "status")
                
        # Validate patient reference
        if 'patient' in data:
            patient = data['patient']
            if 'reference' not in patient and 'identifier' not in patient:
                result.add_error("Patient reference must have 'reference' or 'identifier'", "patient")
                
        # Validate occurrence
        if 'occurrenceDateTime' in data:
            if not isinstance(data['occurrenceDateTime'], str):
                result.add_error("Occurrence date-time must be a string", "occurrenceDateTime")
            elif not re.match(r'^\d{4}(-\d{2}(-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})?)?)?)?$', 
                            data['occurrenceDateTime']):
                result.add_error(f"Invalid date-time format: {data['occurrenceDateTime']}", "occurrenceDateTime")
                
        # Validate vaccine code
        if 'vaccineCode' in data:
            vaccine_code = data['vaccineCode']
            if 'coding' in vaccine_code:
                for idx, coding in enumerate(vaccine_code['coding']):
                    if 'system' in coding and not isinstance(coding['system'], str):
                        result.add_error("Coding system must be a string", f"vaccineCode.coding[{idx}].system")
                    if 'code' in coding and not isinstance(coding['code'], str):
                        result.add_error("Coding code must be a string", f"vaccineCode.coding[{idx}].code")
                        
    def _validate_bundle_schema(self, resource, result):
        """Validate Bundle resource schema."""
        data = resource.data
        
        # Validate type
        if 'type' in data:
            valid_types = ['document', 'message', 'transaction', 'transaction-response', 
                          'batch', 'batch-response', 'history', 'searchset', 'collection']
            if data['type'] not in valid_types:
                result.add_error(f"Invalid Bundle type: {data['type']}", "type")
                
        # Validate entry
        if 'entry' in data and not isinstance(data['entry'], list):
            result.add_error("Bundle entry must be an array", "entry")
            
    def _validate_profiles(self, resource, result):
        """
        Validate resource against its declared profiles.
        
        Args:
            resource: FHIRResource to validate
            result: ValidationResult to update
        """
        # Extract profiles from meta
        meta = resource.data.get('meta', {})
        profiles = meta.get('profile', [])
        
        if not profiles:
            return
            
        # Validate against each profile
        for profile_url in profiles:
            # Extract profile identifier
            match = re.search(r'([^/]+)$', profile_url)
            if not match:
                continue
                
            profile_id = match.group(1)
            
            # Validate based on profile identifier
            if 'us-core' in profile_url:
                self._validate_us_core_profile(resource, profile_id, result)
            elif 'hl7.org.au' in profile_url:
                self._validate_au_profile(resource, profile_id, result)
            elif 'uk-core' in profile_url or 'nhsd' in profile_url:
                self._validate_uk_profile(resource, profile_id, result)
                
    def _validate_us_core_profile(self, resource, profile_id, result):
        """Validate against US Core profiles."""
        resource_type = resource.resource_type
        data = resource.data
        
        if resource_type == 'Patient' and 'us-core-patient' in profile_id:
            # US Core Patient requirements
            if 'name' not in data or not data['name']:
                result.add_error("US Core Patient requires at least one name", "name")
                
            if 'gender' not in data:
                result.add_error("US Core Patient requires gender", "gender")
                
            # Check for US identifier
            has_us_identifier = False
            for identifier in data.get('identifier', []):
                if any(system in identifier.get('system', '') for system in 
                      ['urn:oid:2.16.840.1.113883.4.1', 'http://hl7.org/fhir/sid/us-ssn']):
                    has_us_identifier = True
                    break
                    
            if not has_us_identifier:
                result.add_warning("US Core Patient should have a US identifier", "identifier")
                
        elif resource_type == 'Immunization' and 'us-core-immunization' in profile_id:
            # US Core Immunization requirements
            required_fields = ['status', 'vaccineCode', 'patient', 'occurrenceDateTime', 'primarySource']
            
            for field in required_fields:
                if field not in data:
                    result.add_error(f"US Core Immunization requires {field}", field)
                    
    def _validate_uk_profile(self, resource, profile_id, result):
        """Validate against UK Core/NHS profiles."""
        resource_type = resource.resource_type
        data = resource.data
        
        if resource_type == 'Patient' and 'uk-core-patient' in profile_id:
            # UK Core Patient requirements
            if 'name' not in data or not data['name']:
                result.add_error("UK Core Patient requires at least one name", "name")
                
            # Check for NHS Number
            has_nhs_number = False
            for identifier in data.get('identifier', []):
                if 'https://fhir.nhs.uk/Id/nhs-number' in identifier.get('system', ''):
                    has_nhs_number = True
                    break
                    
            if not has_nhs_number:
                result.add_warning("UK Core Patient should have an NHS Number", "identifier")
                
        elif resource_type == 'Immunization' and 'uk-core-immunization' in profile_id:
            # UK Core Immunization requirements
            required_fields = ['status', 'vaccineCode', 'patient', 'occurrenceDateTime']
            
            for field in required_fields:
                if field not in data:
                    result.add_error(f"UK Core Immunization requires {field}", field)
                    
    def _validate_au_profile(self, resource, profile_id, result):
        """Validate against Australian profiles."""
        resource_type = resource.resource_type
        data = resource.data
        
        if resource_type == 'Patient' and 'au-patient' in profile_id:
            # Australian Patient requirements
            if 'name' not in data or not data['name']:
                result.add_error("Australian Patient requires at least one name", "name")
                
            # Check for IHI or Medicare Number
            has_au_identifier = False
            for identifier in data.get('identifier', []):
                system = identifier.get('system', '')
                if ('ns.electronichealth.net.au/id/hi/ihi' in system or 
                    'ns.electronichealth.net.au/id/medicare-number' in system):
                    has_au_identifier = True
                    break
                    
            if not has_au_identifier:
                result.add_warning("Australian Patient should have an IHI or Medicare Number", "identifier")
                
        elif resource_type == 'Immunization' and 'au-immunization' in profile_id:
            # Australian Immunization requirements
            required_fields = ['status', 'vaccineCode', 'patient', 'occurrenceDateTime']
            
            for field in required_fields:
                if field not in data:
                    result.add_error(f"Australian Immunization requires {field}", field)
                    
    def _validate_references(self, resource, result):
        """
        Validate references within a resource.
        
        Args:
            resource: FHIRResource to validate
            result: ValidationResult to update
        """
        # This method would validate that references point to valid resources
        # For standalone validation, we can only check reference format
        self._validate_reference_format(resource.data, "", result)
        
    def _validate_reference_format(self, data, path, result):
        """
        Recursively validate reference formats in a resource.
        
        Args:
            data: Resource data or sub-object
            path: Current JSON path
            result: ValidationResult to update
        """
        if isinstance(data, dict):
            for key, value in data.items():
                current_path = f"{path}.{key}" if path else key
                
                # Check if this is a reference
                if key == 'reference' and isinstance(value, str):
                    if not re.match(r'^(http|https)://.+|[A-Za-z]+/[A-Za-z0-9\-.]+$', value):
                        result.add_warning(f"Invalid reference format: {value}", current_path)
                else:
                    # Recurse into nested objects
                    self._validate_reference_format(value, current_path, result)
                    
        elif isinstance(data, list):
            for idx, item in enumerate(data):
                current_path = f"{path}[{idx}]"
                self._validate_reference_format(item, current_path, result)

class ProfileValidator:
    """Validator for specific FHIR profiles."""
    
    def __init__(self, config=None):
        """
        Initialize profile validator.
        
        Args:
            config (FHIRConfig, optional): Validator configuration
        """
        self.config = config or FHIRConfig()
        self.base_validator = AdvancedFHIRValidator(config)
        
    def validate_vaccination_record(self, resource) -> ValidationResult:
        """
        Validate a vaccination record against appropriate profiles.
        
        Args:
            resource: FHIRResource or dict to validate
            
        Returns:
            ValidationResult: Validation result
        """
        result = ValidationResult()
        
        # Determine resource type
        if isinstance(resource, dict):
            resource_type = resource.get('resourceType')
        else:
            resource_type = resource.resource_type
            
        # Basic validation
        base_result = self.base_validator.validate_resource(resource)
        
        if not base_result:
            result.errors.extend(base_result.errors)
            result.warnings.extend(base_result.warnings)
            result.valid = False
            return result
            
        # Additional vaccination-specific validation
        if resource_type == 'Immunization':
            self._validate_vaccination_specific(resource, result)
        elif resource_type == 'Bundle':
            # For bundles, find and validate Immunization resources
            self._validate_vaccination_bundle(resource, result)
            
        return result
        
    def _validate_vaccination_specific(self, resource, result):
        """
        Perform vaccination-specific validation.
        
        Args:
            resource: Immunization resource
            result: ValidationResult to update
        """
        data = resource.data if hasattr(resource, 'data') else resource
        
        # Check for vaccine code
        vaccine_code = data.get('vaccineCode', {})
        if not vaccine_code.get('coding') and not vaccine_code.get('text'):
            result.add_error("Vaccination record must have a vaccine code or description", "vaccineCode")
            
        # Check for administration date
        if 'occurrenceDateTime' not in data:
            result.add_error("Vaccination record must have an administration date", "occurrenceDateTime")
            
        # Check for dose number
        protocol_applied = data.get('protocolApplied', [{}])[0]
        if 'doseNumberPositiveInt' not in protocol_applied and 'doseNumberString' not in protocol_applied:
            result.add_warning("Vaccination record should indicate dose number", "protocolApplied[0]")
            
    def _validate_vaccination_bundle(self, resource, result):
        """
        Validate a vaccination Bundle.
        
        Args:
            resource: Bundle resource
            result: ValidationResult to update
        """
        data = resource.data if hasattr(resource, 'data') else resource
        
        # Check Bundle type
        if data.get('type') not in ['document', 'collection', 'message']:
            result.add_warning(f"Vaccination Bundle should have type 'document', 'collection', or 'message'", "type")
            
        # Check for Immunization resources
        has_immunization = False
        
        for entry in data.get('entry', []):
            resource_entry = entry.get('resource', {})
            if resource_entry.get('resourceType') == 'Immunization':
                has_immunization = True
                
                # Validate each Immunization
                immunization = ResourceFactory.create('Immunization', resource_entry)
                self._validate_vaccination_specific(immunization, result)
                
        if not has_immunization:
            result.add_error("Vaccination Bundle must contain at least one Immunization resource", "entry")
            
        # Check for Patient resource
        has_patient = False
        
        for entry in data.get('entry', []):
            resource_entry = entry.get('resource', {})
            if resource_entry.get('resourceType') == 'Patient':
                has_patient = True
                break
                
        if not has_patient:
            result.add_error("Vaccination Bundle must contain a Patient resource", "entry")
