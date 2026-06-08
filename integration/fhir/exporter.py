"""
FHIR Exporter Module
------------------
Standardized export functionality for FHIR resources:
- Multi-format export (JSON, XML)
- Country-specific export templates
- Transformation between FHIR versions
- Support for different healthcare system standards
"""

import json
import logging
import xml.dom.minidom
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, List, Any, Optional, Union, Tuple, Set

from .core import (
    FHIRConfig, FHIRResource, FHIRExporter,
    FHIRIntegrationError, FHIRExportError
)
from .resources import ResourceFactory

# Setup logging
logger = logging.getLogger(__name__)

class FormatExporter:
    """Base exporter for different output formats."""
    
    def export(self, resource) -> str:
        """
        Export resource to a specific format.
        
        Args:
            resource: Resource to export
            
        Returns:
            str: Exported resource in specific format
            
        Raises:
            NotImplementedError: Must be implemented by subclasses
        """
        raise NotImplementedError("Subclasses must implement export method")

class JSONExporter(FormatExporter):
    """Exporter for JSON format."""
    
    def __init__(self, pretty=True):
        """
        Initialize JSON exporter.
        
        Args:
            pretty (bool): Whether to pretty-print the output
        """
        self.pretty = pretty
        
    def export(self, resource) -> str:
        """
        Export resource to JSON.
        
        Args:
            resource: Resource to export
            
        Returns:
            str: JSON string
        """
        data = resource.data if hasattr(resource, 'data') else resource
        
        if self.pretty:
            return json.dumps(data, indent=2)
        else:
            return json.dumps(data)

class XMLExporter(FormatExporter):
    """Exporter for XML format."""
    
    def __init__(self, pretty=True):
        """
        Initialize XML exporter.
        
        Args:
            pretty (bool): Whether to pretty-print the output
        """
        self.pretty = pretty
        
    def export(self, resource) -> str:
        """
        Export resource to XML.
        
        Args:
            resource: Resource to export
            
        Returns:
            str: XML string
        """
        data = resource.data if hasattr(resource, 'data') else resource
        
        # Convert JSON to XML
        root = self._json_to_xml(data)
        
        # Convert to string
        xml_str = ET.tostring(root, encoding='unicode')
        
        # Pretty-print if requested
        if self.pretty:
            dom = xml.dom.minidom.parseString(xml_str)
            return dom.toprettyxml(indent='  ')
        else:
            return xml_str
            
    def _json_to_xml(self, data, root_name=None) -> ET.Element:
        """
        Convert JSON data to XML Element.
        
        Args:
            data: JSON data to convert
            root_name: Name for the root element
            
        Returns:
            ET.Element: XML element
        """
        if root_name is None:
            if isinstance(data, dict) and 'resourceType' in data:
                root_name = data['resourceType']
            else:
                root_name = 'root'
                
        if isinstance(data, dict):
            root = ET.Element(root_name)
            
            for key, value in data.items():
                # Skip resourceType if it's already the root element name
                if key == 'resourceType' and value == root_name:
                    continue
                    
                if isinstance(value, (dict, list)):
                    child = self._json_to_xml(value, key)
                    root.append(child)
                else:
                    child = ET.SubElement(root, key)
                    if value is not None:
                        child.text = str(value)
                        
            return root
            
        elif isinstance(data, list):
            root = ET.Element(root_name)
            
            for item in data:
                # Use a generic element name for list items
                item_name = self._get_singular_name(root_name)
                child = self._json_to_xml(item, item_name)
                root.append(child)
                
            return root
            
        else:
            root = ET.Element(root_name)
            if data is not None:
                root.text = str(data)
                
            return root
            
    def _get_singular_name(self, plural_name):
        """
        Get singular form of a plural name.
        
        Args:
            plural_name: Plural name
            
        Returns:
            str: Singular form
        """
        # Simple English pluralization rules
        if plural_name.endswith('ies'):
            return plural_name[:-3] + 'y'
        elif plural_name.endswith('ses'):
            return plural_name[:-2]
        elif plural_name.endswith('s'):
            return plural_name[:-1]
        else:
            return plural_name + 'Item'

class AdvancedFHIRExporter(FHIRExporter):
    """Advanced FHIR exporter with multi-format support."""
    
    FORMATS = {
        'json': JSONExporter,
        'xml': XMLExporter
    }
    
    def __init__(self, config=None):
        """
        Initialize advanced FHIR exporter.
        
        Args:
            config (FHIRConfig, optional): Exporter configuration
        """
        super().__init__(config)
        
    def export_resource(self, resource, format_type='json', pretty=True) -> str:
        """
        Export a resource to a specific format.
        
        Args:
            resource: Resource to export
            format_type: Output format ('json' or 'xml')
            pretty: Whether to pretty-print the output
            
        Returns:
            str: Exported resource
            
        Raises:
            FHIRExportError: If export fails
        """
        try:
            if format_type not in self.FORMATS:
                raise FHIRExportError(f"Unsupported format: {format_type}")
                
            exporter_class = self.FORMATS[format_type]
            exporter = exporter_class(pretty=pretty)
            
            return exporter.export(resource)
            
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRExportError(f"Failed to export resource: {str(e)}")
            logger.error(str(e))
            raise e
            
    def export_bundle(self, resources, bundle_type='transaction', format_type='json', pretty=True) -> str:
        """
        Export a list of resources as a Bundle.
        
        Args:
            resources: List of resources to export
            bundle_type: Bundle type
            format_type: Output format
            pretty: Whether to pretty-print the output
            
        Returns:
            str: Exported Bundle
        """
        # Create Bundle resource
        bundle_data = {
            "resourceType": "Bundle",
            "type": bundle_type,
            "entry": []
        }
        
        # Add resources to Bundle
        for resource in resources:
            data = resource.data if hasattr(resource, 'data') else resource
            
            entry = {
                "resource": data
            }
            
            bundle_data["entry"].append(entry)
            
        # Create Bundle resource
        bundle = ResourceFactory.create("Bundle", bundle_data)
        
        # Export Bundle
        return self.export_resource(bundle, format_type, pretty)
    
    def export_vaccination_record(self, patient_data, immunizations, 
                                 format_type='json', country_format=None) -> str:
        """
        Export a vaccination record as a Bundle.
        
        Args:
            patient_data: Patient data
            immunizations: List of immunization data
            format_type: Output format
            country_format: Country-specific format
            
        Returns:
            str: Exported vaccination record
        """
        # Create Patient resource
        patient = ResourceFactory.create("Patient", patient_data)
        
        # Create Immunization resources
        immunization_resources = []
        
        for imm_data in immunizations:
            immunization = ResourceFactory.create("Immunization", imm_data)
            immunization_resources.append(immunization)
            
        # Create Composition resource
        composition_data = self._create_composition(patient, immunization_resources)
        composition = ResourceFactory.create("Composition", composition_data)
        
        # Bundle resources
        resources = [composition, patient] + immunization_resources
        
        # Apply country-specific formatting if needed
        if country_format:
            resources = self._apply_country_format(resources, country_format)
            
        # Export as Bundle
        return self.export_bundle(resources, 'document', format_type)
        
    def _create_composition(self, patient, immunizations) -> Dict:
        """
        Create a Composition resource for a vaccination record.
        
        Args:
            patient: Patient resource
            immunizations: List of Immunization resources
            
        Returns:
            Dict: Composition data
        """
        now_isoformat = datetime.utcnow().isoformat() + "Z"
        
        # Create Composition
        composition = {
            "resourceType": "Composition",
            "status": "final",
            "type": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": "82593-5",
                        "display": "Immunization summary report"
                    }
                ]
            },
            "subject": {
                "reference": f"Patient/{patient.data.get('id', 'example')}"
            },
            "date": now_isoformat,
            "title": "Immunization Record",
            "section": [
                {
                    "title": "Immunizations",
                    "code": {
                        "coding": [
                            {
                                "system": "http://loinc.org",
                                "code": "11369-6",
                                "display": "History of Immunization"
                            }
                        ]
                    },
                    "entry": []
                }
            ]
        }
        
        # Add immunization references
        for immunization in immunizations:
            composition["section"][0]["entry"].append({
                "reference": f"Immunization/{immunization.data.get('id', 'example')}"
            })
            
        return composition
        
    def _apply_country_format(self, resources, country_format) -> List:
        """
        Apply country-specific formatting to resources.
        
        Args:
            resources: List of resources
            country_format: Country format code
            
        Returns:
            List: Formatted resources
        """
        if country_format == 'UK':
            return self._apply_uk_format(resources)
        elif country_format == 'US':
            return self._apply_us_format(resources)
        elif country_format == 'EU':
            return self._apply_eu_format(resources)
        elif country_format == 'AU':
            return self._apply_au_format(resources)
        else:
            return resources
            
    def _apply_uk_format(self, resources) -> List:
        """Apply UK-specific formatting."""
        # Add UK Core profiles
        for resource in resources:
            data = resource.data
            
            # Add meta if not present
            if 'meta' not in data:
                data['meta'] = {}
                
            # Add profile if not present
            if 'profile' not in data['meta']:
                data['meta']['profile'] = []
                
            # Add UK Core profile based on resource type
            resource_type = data['resourceType']
            
            if resource_type == 'Patient':
                data['meta']['profile'].append("https://fhir.hl7.org.uk/StructureDefinition/UKCore-Patient")
            elif resource_type == 'Immunization':
                data['meta']['profile'].append("https://fhir.hl7.org.uk/StructureDefinition/UKCore-Immunization")
            elif resource_type == 'Composition':
                data['meta']['profile'].append("https://fhir.hl7.org.uk/StructureDefinition/UKCore-Composition")
                
        return resources
        
    def _apply_us_format(self, resources) -> List:
        """Apply US-specific formatting."""
        # Add US Core profiles
        for resource in resources:
            data = resource.data
            
            # Add meta if not present
            if 'meta' not in data:
                data['meta'] = {}
                
            # Add profile if not present
            if 'profile' not in data['meta']:
                data['meta']['profile'] = []
                
            # Add US Core profile based on resource type
            resource_type = data['resourceType']
            
            if resource_type == 'Patient':
                data['meta']['profile'].append("http://hl7.org/fhir/us/core/StructureDefinition/us-core-patient")
            elif resource_type == 'Immunization':
                data['meta']['profile'].append("http://hl7.org/fhir/us/core/StructureDefinition/us-core-immunization")
            elif resource_type == 'Composition':
                data['meta']['profile'].append("http://hl7.org/fhir/us/core/StructureDefinition/us-core-composition")
                
        return resources
        
    def _apply_eu_format(self, resources) -> List:
        """Apply EU-specific formatting."""
        # No specific EU FHIR profiles, but we can add DCC-related extensions
        for resource in resources:
            data = resource.data
            resource_type = data['resourceType']
            
            if resource_type == 'Immunization':
                # Add EU DCC extensions
                if 'extension' not in data:
                    data['extension'] = []
                    
                # Add EU DCC issuer extension
                data['extension'].append({
                    "url": "https://ec.europa.eu/health/eu_dcc/issuer",
                    "valueString": "Ministry of Health"
                })
                
        return resources
        
    def _apply_au_format(self, resources) -> List:
        """Apply Australian-specific formatting."""
        # Add Australian profiles
        for resource in resources:
            data = resource.data
            
            # Add meta if not present
            if 'meta' not in data:
                data['meta'] = {}
                
            # Add profile if not present
            if 'profile' not in data['meta']:
                data['meta']['profile'] = []
                
            # Add Australian profile based on resource type
            resource_type = data['resourceType']
            
            if resource_type == 'Patient':
                data['meta']['profile'].append("http://hl7.org.au/fhir/StructureDefinition/au-patient")
            elif resource_type == 'Immunization':
                data['meta']['profile'].append("http://hl7.org.au/fhir/StructureDefinition/au-immunization")
            elif resource_type == 'Composition':
                data['meta']['profile'].append("http://hl7.org.au/fhir/StructureDefinition/au-composition")
                
        return resources
