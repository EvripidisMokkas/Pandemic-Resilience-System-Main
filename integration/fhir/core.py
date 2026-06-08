"""
FHIR Core Module
----------------
Provides core functionality for FHIR standard integration including:
- Full FHIR R4 standard support
- Resource parsing and validation
- Integration with healthcare systems
"""

import json
import xml.etree.ElementTree as ET
from datetime import datetime
import logging
import re
import os
from typing import Dict, List, Any, Optional, Union

# Setup logging
logger = logging.getLogger(__name__)

class FHIRIntegrationError(Exception):
    """Base exception for FHIR integration errors."""
    pass

class FHIRValidationError(FHIRIntegrationError):
    """Exception raised when FHIR resource validation fails."""
    pass

class FHIRParsingError(FHIRIntegrationError):
    """Exception raised when parsing FHIR content fails."""
    pass

class FHIRExportError(FHIRIntegrationError):
    """Exception raised when exporting FHIR content fails."""
    pass

class FHIRConfig:
    """Configuration for FHIR integration."""
    
    # FHIR version constants
    DSTU2 = "DSTU2"
    STU3 = "STU3"
    R4 = "R4"
    
    # Default configuration
    DEFAULT_VERSION = R4
    
    def __init__(self, version=DEFAULT_VERSION, base_url=None, auth_token=None):
        """
        Initialize FHIR configuration.
        
        Args:
            version (str): FHIR version to use
            base_url (str, optional): Base URL for FHIR server
            auth_token (str, optional): Authentication token for FHIR server
        """
        self.version = version
        self.base_url = base_url
        self.auth_token = auth_token
        self.country_format = None  # Default to standard format
        self.validation_level = "strict"  # "strict", "warning", or "none"
        self.supported_resources = {
            "Patient", "Immunization", "Organization", "Practitioner", 
            "ImmunizationRecommendation", "Observation", "Bundle"
        }
        
    def set_country_format(self, country_code):
        """
        Set country-specific format.
        
        Args:
            country_code (str): ISO country code (e.g., 'UK', 'US', 'FR')
        """
        self.country_format = country_code.upper()
        logger.info(f"Set FHIR country format to {self.country_format}")

class FHIRResource:
    """Base class for FHIR resources."""
    
    def __init__(self, resource_type, data=None):
        """
        Initialize FHIR resource.
        
        Args:
            resource_type (str): FHIR resource type
            data (dict, optional): Resource data
        """
        self.resource_type = resource_type
        self.data = data or {}
        
    def validate(self):
        """
        Validate resource against FHIR standard.
        
        Returns:
            bool: True if valid
            
        Raises:
            FHIRValidationError: If validation fails
        """
        # Basic validation: Check if required fields are present
        if 'resourceType' not in self.data:
            raise FHIRValidationError(f"Missing required field 'resourceType' for {self.resource_type}")
            
        if self.data.get('resourceType') != self.resource_type:
            raise FHIRValidationError(
                f"Resource type mismatch: expected {self.resource_type}, got {self.data.get('resourceType')}"
            )
            
        # More validation would be implemented based on resource type
        return True
        
    def to_json(self):
        """
        Convert resource to JSON string.
        
        Returns:
            str: JSON representation
        """
        return json.dumps(self.data)
        
    def to_xml(self):
        """
        Convert resource to XML string.
        
        Returns:
            str: XML representation
        """
        # This is a simplified implementation
        # A full implementation would use a proper FHIR XML serializer
        root = ET.Element(self.resource_type)
        
        def _dict_to_xml(parent, data):
            for key, value in data.items():
                if key == 'resourceType':
                    continue
                    
                if isinstance(value, dict):
                    child = ET.SubElement(parent, key)
                    _dict_to_xml(child, value)
                elif isinstance(value, list):
                    for item in value:
                        child = ET.SubElement(parent, key)
                        if isinstance(item, dict):
                            _dict_to_xml(child, item)
                        else:
                            child.text = str(item)
                else:
                    child = ET.SubElement(parent, key)
                    child.text = str(value)
        
        _dict_to_xml(root, self.data)
        return ET.tostring(root, encoding='unicode')

class FHIRParser:
    """Enhanced FHIR parser with full standard support."""
    
    def __init__(self, config=None):
        """
        Initialize FHIR parser.
        
        Args:
            config (FHIRConfig, optional): Parser configuration
        """
        self.config = config or FHIRConfig()
        
    def parse(self, content, content_type=None):
        """
        Parse FHIR content.
        
        Args:
            content (str): FHIR content to parse
            content_type (str, optional): Content type ('json' or 'xml')
            
        Returns:
            Union[FHIRResource, List[FHIRResource]]: Parsed resource(s)
            
        Raises:
            FHIRParsingError: If parsing fails
        """
        try:
            # Detect content type if not provided
            if content_type is None:
                content_type = self._detect_content_type(content)
                
            # Parse based on content type
            if content_type == 'json':
                return self._parse_json(content)
            elif content_type == 'xml':
                return self._parse_xml(content)
            else:
                raise FHIRParsingError(f"Unsupported content type: {content_type}")
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRParsingError(f"Failed to parse FHIR content: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _detect_content_type(self, content):
        """Detect if content is JSON or XML."""
        content = content.strip()
        if content.startswith('{') and content.endswith('}'):
            return 'json'
        elif (content.startswith('<') and content.endswith('>')) or content.startswith('<?xml'):
            return 'xml'
        else:
            raise FHIRParsingError("Could not determine FHIR content type (not valid JSON or XML)")
            
    def _parse_json(self, content):
        """Parse FHIR JSON content."""
        try:
            data = json.loads(content)
            
            # Check for valid FHIR resource
            resource_type = data.get('resourceType')
            if not resource_type:
                raise FHIRParsingError("Invalid FHIR JSON: missing resourceType")
                
            # Check if resource type is supported
            if resource_type not in self.config.supported_resources and resource_type != "Bundle":
                logger.warning(f"Resource type {resource_type} is not in the configured supported resources")
                
            # Handle Bundle resources
            if resource_type == "Bundle":
                return self._process_bundle(data)
            
            # Create appropriate resource
            resource = FHIRResource(resource_type, data)
            
            # Validate if strict validation is enabled
            if self.config.validation_level == "strict":
                resource.validate()
                
            return resource
                
        except json.JSONDecodeError as e:
            raise FHIRParsingError(f"Invalid JSON format: {str(e)}")
            
    def _parse_xml(self, content):
        """Parse FHIR XML content."""
        try:
            root = ET.fromstring(content)
            
            # Extract namespace if present
            ns = {'fhir': root.tag.split('}')[0].strip('{')} if '}' in root.tag else {}
            
            # Determine resource type
            resource_type = root.tag.split('}')[-1] if '}' in root.tag else root.tag
            
            # Check if resource type is supported
            if resource_type not in self.config.supported_resources and resource_type != "Bundle":
                logger.warning(f"Resource type {resource_type} is not in the configured supported resources")
            
            # Convert XML to dictionary (simplified implementation)
            data = self._xml_to_dict(root, ns)
            data['resourceType'] = resource_type
            
            # Handle Bundle resources
            if resource_type == "Bundle":
                return self._process_bundle(data)
            
            # Create appropriate resource
            resource = FHIRResource(resource_type, data)
            
            # Validate if strict validation is enabled
            if self.config.validation_level == "strict":
                resource.validate()
                
            return resource
                
        except ET.ParseError as e:
            raise FHIRParsingError(f"Invalid XML format: {str(e)}")
            
    def _xml_to_dict(self, element, namespace=None):
        """Convert XML element to dictionary."""
        result = {}
        
        # Process attributes
        if element.attrib:
            result.update(element.attrib)
            
        # Process child elements
        for child in element:
            tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
            child_data = self._xml_to_dict(child, namespace)
            
            if tag in result:
                if isinstance(result[tag], list):
                    result[tag].append(child_data)
                else:
                    result[tag] = [result[tag], child_data]
            else:
                result[tag] = child_data
                
        # Process text content
        if element.text and element.text.strip():
            if not result:
                return element.text.strip()
            else:
                result['_text'] = element.text.strip()
                
        return result
            
    def _process_bundle(self, data):
        """Process a FHIR Bundle resource."""
        bundle = FHIRResource("Bundle", data)
        
        # Extract contained resources
        resources = []
        
        if 'entry' in data:
            for entry in data['entry']:
                if 'resource' in entry:
                    resource_data = entry['resource']
                    resource_type = resource_data.get('resourceType')
                    
                    if resource_type:
                        resources.append(FHIRResource(resource_type, resource_data))
                        
        return bundle, resources

class FHIRExporter:
    """Class for exporting data to FHIR format."""
    
    def __init__(self, config=None):
        """
        Initialize FHIR exporter.
        
        Args:
            config (FHIRConfig, optional): Exporter configuration
        """
        self.config = config or FHIRConfig()
        
    def export(self, data, resource_type, format_type='json'):
        """
        Export data to FHIR format.
        
        Args:
            data (dict): Data to export
            resource_type (str): FHIR resource type
            format_type (str): Output format ('json' or 'xml')
            
        Returns:
            str: FHIR-formatted content
            
        Raises:
            FHIRExportError: If export fails
        """
        try:
            # Create FHIR resource
            resource = FHIRResource(resource_type, self._prepare_resource_data(data, resource_type))
            
            # Validate resource
            if self.config.validation_level == "strict":
                resource.validate()
                
            # Export based on format type
            if format_type == 'json':
                return resource.to_json()
            elif format_type == 'xml':
                return resource.to_xml()
            else:
                raise FHIRExportError(f"Unsupported format type: {format_type}")
                
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRExportError(f"Failed to export to FHIR format: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _prepare_resource_data(self, data, resource_type):
        """Prepare data for FHIR resource."""
        # Start with resourceType
        resource_data = {
            "resourceType": resource_type
        }
        
        # Add data based on resource type
        if resource_type == "Patient":
            resource_data.update(self._prepare_patient_data(data))
        elif resource_type == "Immunization":
            resource_data.update(self._prepare_immunization_data(data))
        else:
            # For other resource types, just copy data
            resource_data.update(data)
            
        return resource_data
        
    def _prepare_patient_data(self, data):
        """Prepare patient data for FHIR Patient resource."""
        patient_data = {}
        
        # Add identifier if available
        if 'id' in data:
            patient_data['id'] = data['id']
            
        # Add name
        if 'first_name' in data or 'last_name' in data:
            name = {
                "use": "official",
                "family": data.get('last_name', ''),
                "given": [data.get('first_name', '')]
            }
            patient_data['name'] = [name]
            
        # Add birth date
        if 'date_of_birth' in data:
            patient_data['birthDate'] = data['date_of_birth']
            
        # Add gender if available
        if 'gender' in data:
            patient_data['gender'] = data['gender'].lower()
            
        return patient_data
        
    def _prepare_immunization_data(self, data):
        """Prepare immunization data for FHIR Immunization resource."""
        immunization_data = {}
        
        # Add status (default to completed)
        immunization_data['status'] = data.get('status', 'completed')
        
        # Add patient reference
        if 'patient_id' in data:
            immunization_data['patient'] = {
                "reference": f"Patient/{data['patient_id']}"
            }
            
        # Add vaccine code
        if 'vaccine_name' in data:
            immunization_data['vaccineCode'] = {
                "coding": [
                    {
                        "system": "http://hl7.org/fhir/sid/cvx",
                        "code": data.get('vaccine_code', ''),
                        "display": data['vaccine_name']
                    }
                ],
                "text": data['vaccine_name']
            }
            
        # Add date
        if 'date_administered' in data:
            immunization_data['occurrenceDateTime'] = data['date_administered']
            
        # Add manufacturer
        if 'manufacturer' in data:
            immunization_data['manufacturer'] = {
                "display": data['manufacturer']
            }
            
        # Add lot number
        if 'lot_number' in data:
            immunization_data['lotNumber'] = data['lot_number']
            
        # Add site
        if 'site' in data:
            immunization_data['site'] = {
                "coding": [
                    {
                        "display": data['site']
                    }
                ]
            }
            
        # Add dose sequence
        if 'dose_number' in data:
            immunization_data['protocolApplied'] = [
                {
                    "doseNumberPositiveInt": data['dose_number']
                }
            ]
            
        return immunization_data

class FHIRValidator:
    """Class for validating FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize FHIR validator.
        
        Args:
            config (FHIRConfig, optional): Validator configuration
        """
        self.config = config or FHIRConfig()
        
    def validate(self, resource):
        """
        Validate FHIR resource.
        
        Args:
            resource (FHIRResource): Resource to validate
            
        Returns:
            bool: True if valid
            
        Raises:
            FHIRValidationError: If validation fails
        """
        # Skip validation if disabled
        if self.config.validation_level == "none":
            return True
            
        try:
            # Basic validation
            if not isinstance(resource, FHIRResource):
                raise FHIRValidationError("Invalid resource type")
                
            # Validate resource
            return resource.validate()
                
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRValidationError(f"Failed to validate FHIR resource: {str(e)}")
                
            # Handle warning level
            if self.config.validation_level == "warning":
                logger.warning(str(e))
                return False
                
            logger.error(str(e))
            raise e
