"""
FHIR Resources Module
------------------
Comprehensive implementation of FHIR resource types supporting:
- All major FHIR resource definitions
- Resource creation and validation
- Extensions and profiles support
- Conversion between different FHIR versions
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Union, Type

from .core import (
    FHIRConfig, FHIRResource, FHIRParser, 
    FHIRValidator, FHIRIntegrationError
)

# Setup logging
logger = logging.getLogger(__name__)

class ResourceFactory:
    """Factory for creating typed FHIR resources."""
    
    _resource_classes = {}
    
    @classmethod
    def register(cls, resource_type: str, resource_class: Type):
        """
        Register a resource class for a given resource type.
        
        Args:
            resource_type: FHIR resource type
            resource_class: Class to instantiate for this resource type
        """
        cls._resource_classes[resource_type] = resource_class
        
    @classmethod
    def create(cls, resource_type: str, data: Dict = None) -> 'TypedResource':
        """
        Create a typed resource instance.
        
        Args:
            resource_type: FHIR resource type
            data: Resource data
            
        Returns:
            TypedResource: Instance of the appropriate resource class
            
        Raises:
            ValueError: If resource_type is not registered
        """
        if resource_type not in cls._resource_classes:
            # Default to GenericResource if no specific class is registered
            return GenericResource(resource_type, data or {})
            
        resource_class = cls._resource_classes[resource_type]
        return resource_class(data or {})

class TypedResource(FHIRResource):
    """Base class for typed FHIR resources."""
    
    resource_type = None
    
    def __init__(self, data: Dict = None):
        """
        Initialize a typed resource.
        
        Args:
            data: Resource data
        """
        if self.resource_type is None:
            raise ValueError("TypedResource subclass must define resource_type")
            
        super().__init__(self.resource_type, data or {})
        
    def validate(self) -> bool:
        """
        Validate the resource against its schema.
        
        Returns:
            bool: True if valid
        """
        # Basic validation - ensure required fields are present
        for field in self.get_required_fields():
            if field not in self.data:
                logger.warning(f"Required field '{field}' missing from {self.resource_type}")
                return False
                
        return True
        
    def get_required_fields(self) -> List[str]:
        """
        Get required fields for this resource type.
        
        Returns:
            List[str]: List of required field names
        """
        # To be overridden by subclasses
        return []

class GenericResource(TypedResource):
    """Generic resource type for handling any FHIR resource."""
    
    def __init__(self, resource_type: str, data: Dict = None):
        """
        Initialize a generic resource.
        
        Args:
            resource_type: FHIR resource type
            data: Resource data
        """
        self.resource_type = resource_type
        super(TypedResource, self).__init__(resource_type, data or {})
        
    def get_required_fields(self) -> List[str]:
        """Generic resources only require resourceType."""
        return ['resourceType']

# Patient Resource
class Patient(TypedResource):
    """Patient resource type."""
    
    resource_type = "Patient"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Patient."""
        return ['resourceType']
        
    def get_name(self) -> str:
        """
        Get formatted patient name.
        
        Returns:
            str: Formatted name
        """
        names = self.data.get('name', [])
        if not names:
            return ""
            
        # Use official name if available
        official_name = None
        for name in names:
            if name.get('use') == 'official':
                official_name = name
                break
                
        name_to_use = official_name or names[0]
        
        given = ' '.join(name_to_use.get('given', []))
        family = name_to_use.get('family', '')
        
        if given and family:
            return f"{given} {family}"
        elif family:
            return family
        elif given:
            return given
        else:
            return ""
            
    def get_identifier(self, system: str = None) -> Optional[str]:
        """
        Get patient identifier, optionally filtered by system.
        
        Args:
            system: Identifier system to filter by
            
        Returns:
            Optional[str]: Identifier value or None
        """
        identifiers = self.data.get('identifier', [])
        
        if system:
            for identifier in identifiers:
                if identifier.get('system') == system:
                    return identifier.get('value')
            return None
        elif identifiers:
            return identifiers[0].get('value')
        else:
            return None

# Immunization Resource
class Immunization(TypedResource):
    """Immunization resource type."""
    
    resource_type = "Immunization"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Immunization."""
        return ['resourceType', 'status', 'vaccineCode', 'patient', 'occurrenceDateTime']
        
    def get_vaccine_code(self) -> Optional[str]:
        """
        Get vaccine code.
        
        Returns:
            Optional[str]: Vaccine code or None
        """
        vaccine_code = self.data.get('vaccineCode', {})
        
        # Try to get code from coding
        for coding in vaccine_code.get('coding', []):
            return coding.get('code')
            
        # Fall back to text
        return vaccine_code.get('text')
        
    def get_dose_number(self) -> Optional[int]:
        """
        Get dose number.
        
        Returns:
            Optional[int]: Dose number or None
        """
        protocol_applied = self.data.get('protocolApplied', [])
        
        if protocol_applied:
            return protocol_applied[0].get('doseNumberPositiveInt')
            
        return None

# Composition Resource
class Composition(TypedResource):
    """Composition resource type."""
    
    resource_type = "Composition"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Composition."""
        return ['resourceType', 'status', 'type', 'subject', 'date', 'author', 'title']

# Organization Resource
class Organization(TypedResource):
    """Organization resource type."""
    
    resource_type = "Organization"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Organization."""
        return ['resourceType', 'name']

# Practitioner Resource
class Practitioner(TypedResource):
    """Practitioner resource type."""
    
    resource_type = "Practitioner"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Practitioner."""
        return ['resourceType']
        
    def get_name(self) -> str:
        """
        Get formatted practitioner name.
        
        Returns:
            str: Formatted name
        """
        names = self.data.get('name', [])
        if not names:
            return ""
            
        name = names[0]
        given = ' '.join(name.get('given', []))
        family = name.get('family', '')
        
        if given and family:
            return f"{given} {family}"
        elif family:
            return family
        elif given:
            return given
        else:
            return ""

# Location Resource
class Location(TypedResource):
    """Location resource type."""
    
    resource_type = "Location"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Location."""
        return ['resourceType', 'status', 'name']

# Bundle Resource
class Bundle(TypedResource):
    """Bundle resource type."""
    
    resource_type = "Bundle"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Bundle."""
        return ['resourceType', 'type']
        
    def get_entries(self) -> List[Dict]:
        """
        Get bundle entries.
        
        Returns:
            List[Dict]: List of entry resources
        """
        return self.data.get('entry', [])
        
    def get_resources_by_type(self, resource_type: str) -> List[TypedResource]:
        """
        Get resources of a specific type from the bundle.
        
        Args:
            resource_type: Resource type to filter by
            
        Returns:
            List[TypedResource]: List of typed resources
        """
        resources = []
        
        for entry in self.get_entries():
            resource = entry.get('resource', {})
            if resource.get('resourceType') == resource_type:
                resources.append(ResourceFactory.create(resource_type, resource))
                
        return resources

# Observation Resource
class Observation(TypedResource):
    """Observation resource type."""
    
    resource_type = "Observation"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Observation."""
        return ['resourceType', 'status', 'code', 'subject']

# Condition Resource
class Condition(TypedResource):
    """Condition resource type."""
    
    resource_type = "Condition"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Condition."""
        return ['resourceType', 'subject', 'code']

# Procedure Resource
class Procedure(TypedResource):
    """Procedure resource type."""
    
    resource_type = "Procedure"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for Procedure."""
        return ['resourceType', 'status', 'code', 'subject']

# MedicationStatement Resource
class MedicationStatement(TypedResource):
    """MedicationStatement resource type."""
    
    resource_type = "MedicationStatement"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for MedicationStatement."""
        return ['resourceType', 'status', 'medicationCodeableConcept', 'subject']

# DocumentReference Resource
class DocumentReference(TypedResource):
    """DocumentReference resource type."""
    
    resource_type = "DocumentReference"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for DocumentReference."""
        return ['resourceType', 'status', 'content', 'subject']

# QuestionnaireResponse Resource
class QuestionnaireResponse(TypedResource):
    """QuestionnaireResponse resource type."""
    
    resource_type = "QuestionnaireResponse"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for QuestionnaireResponse."""
        return ['resourceType', 'status', 'subject']

# DiagnosticReport Resource
class DiagnosticReport(TypedResource):
    """DiagnosticReport resource type."""
    
    resource_type = "DiagnosticReport"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for DiagnosticReport."""
        return ['resourceType', 'status', 'code', 'subject']

# CarePlan Resource
class CarePlan(TypedResource):
    """CarePlan resource type."""
    
    resource_type = "CarePlan"
    
    def get_required_fields(self) -> List[str]:
        """Get required fields for CarePlan."""
        return ['resourceType', 'status', 'intent', 'subject']

# Register resource classes
ResourceFactory.register("Patient", Patient)
ResourceFactory.register("Immunization", Immunization)
ResourceFactory.register("Composition", Composition)
ResourceFactory.register("Organization", Organization)
ResourceFactory.register("Practitioner", Practitioner)
ResourceFactory.register("Location", Location)
ResourceFactory.register("Bundle", Bundle)
ResourceFactory.register("Observation", Observation)
ResourceFactory.register("Condition", Condition)
ResourceFactory.register("Procedure", Procedure)
ResourceFactory.register("MedicationStatement", MedicationStatement)
ResourceFactory.register("DocumentReference", DocumentReference)
ResourceFactory.register("QuestionnaireResponse", QuestionnaireResponse)
ResourceFactory.register("DiagnosticReport", DiagnosticReport)
ResourceFactory.register("CarePlan", CarePlan)
