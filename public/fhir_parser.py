"""
FHIR Parser Module for Vaccination Records
Handles parsing and extraction of vaccination data from FHIR-formatted records
"""

import json
import xml.etree.ElementTree as ET
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class FHIRParsingError(Exception):
    """Exception raised for errors during FHIR parsing."""
    pass

class FHIRParser:
    """
    Parser for FHIR-formatted vaccination records.
    Supports both JSON and XML formats following FHIR R4 standards.
    """
    
    def __init__(self, content, content_type=None):
        """
        Initialize the FHIR parser with content and optional content type.
        
        Args:
            content (str): The FHIR document content as string
            content_type (str, optional): Content type ('json' or 'xml'). If None, will attempt to detect.
        """
        self.content = content
        self.content_type = content_type or self._detect_content_type(content)
        self.parsed_data = None
        
    def _detect_content_type(self, content):
        """
        Attempt to detect if content is JSON or XML.
        
        Args:
            content (str): The content to analyze
            
        Returns:
            str: 'json' or 'xml'
            
        Raises:
            FHIRParsingError: If content type cannot be determined
        """
        content = content.strip()
        if content.startswith('{') and content.endswith('}'):
            return 'json'
        elif (content.startswith('<') and content.endswith('>')) or content.startswith('<?xml'):
            return 'xml'
        else:
            raise FHIRParsingError("Could not determine FHIR content type (not valid JSON or XML)")
    
    def parse(self):
        """
        Parse the FHIR document based on its content type.
        
        Returns:
            dict: A standardized dictionary of vaccination information
            
        Raises:
            FHIRParsingError: If parsing fails
        """
        try:
            if self.content_type == 'json':
                self.parsed_data = self._parse_json()
            elif self.content_type == 'xml':
                self.parsed_data = self._parse_xml()
            else:
                raise FHIRParsingError(f"Unsupported content type: {self.content_type}")
                
            return self.parsed_data
        except Exception as e:
            logger.error(f"Error parsing FHIR document: {str(e)}")
            raise FHIRParsingError(f"Failed to parse FHIR document: {str(e)}")
    
    def _parse_json(self):
        """
        Parse FHIR document in JSON format.
        
        Returns:
            dict: Extracted vaccination information
        """
        try:
            data = json.loads(self.content)
            
            # Check if this is a FHIR document
            resource_type = data.get('resourceType')
            if not resource_type:
                raise FHIRParsingError("Not a valid FHIR document: missing resourceType")
                
            # Handle different resource types
            if resource_type == 'Bundle':
                return self._process_bundle(data)
            elif resource_type == 'Immunization':
                return [self._process_immunization(data)]
            elif resource_type == 'Patient':
                return self._process_patient(data)
            else:
                raise FHIRParsingError(f"Unsupported FHIR resource type: {resource_type}")
                
        except json.JSONDecodeError as e:
            raise FHIRParsingError(f"Invalid JSON format: {str(e)}")
    
    def _parse_xml(self):
        """
        Parse FHIR document in XML format.
        
        Returns:
            dict: Extracted vaccination information
        """
        try:
            root = ET.fromstring(self.content)
            
            # Extract namespace if present
            ns = {'fhir': root.tag.split('}')[0].strip('{')} if '}' in root.tag else {}
            
            # Check resource type
            resource_type = root.tag.split('}')[-1] if '}' in root.tag else root.tag
            
            if resource_type == 'Bundle':
                return self._process_xml_bundle(root, ns)
            elif resource_type == 'Immunization':
                return [self._process_xml_immunization(root, ns)]
            elif resource_type == 'Patient':
                return self._process_xml_patient(root, ns)
            else:
                raise FHIRParsingError(f"Unsupported FHIR XML resource type: {resource_type}")
                
        except ET.ParseError as e:
            raise FHIRParsingError(f"Invalid XML format: {str(e)}")
    
    def _process_bundle(self, bundle_data):
        """Process a FHIR Bundle resource in JSON format."""
        results = []
        
        # Process each entry in the bundle
        for entry in bundle_data.get('entry', []):
            resource = entry.get('resource', {})
            resource_type = resource.get('resourceType')
            
            if resource_type == 'Immunization':
                results.append(self._process_immunization(resource))
        
        return results
    
    def _process_immunization(self, immunization_data):
        """Extract vaccination information from a FHIR Immunization resource in JSON."""
        # Extract basic information
        status = immunization_data.get('status')
        if status != 'completed':
            logger.info(f"Skipping immunization with status: {status}")
            return None
            
        # Extract vaccine details
        vaccine_code = immunization_data.get('vaccineCode', {})
        coding = vaccine_code.get('coding', [{}])[0]
        vaccine_name = coding.get('display', 'Unknown Vaccine')
        vaccine_code_value = coding.get('code', '')
        
        # Extract date administered
        date_administered = immunization_data.get('occurrenceDateTime', '')
        if date_administered:
            try:
                # Convert FHIR date format to datetime
                date_administered = datetime.fromisoformat(date_administered.replace('Z', '+00:00'))
            except ValueError:
                date_administered = None
        
        # Extract dose information
        dose_sequence = immunization_data.get('protocolApplied', [{}])[0].get('doseNumberPositiveInt', 1)
        
        # Extract provider information
        performer = immunization_data.get('performer', [{}])[0].get('actor', {})
        administered_by = performer.get('display', 'Unknown Provider')
        
        # Extract patient information
        patient_reference = immunization_data.get('patient', {}).get('reference', '')
        patient_id = patient_reference.split('/')[-1] if '/' in patient_reference else patient_reference
        
        # Extract manufacturer information
        manufacturer = immunization_data.get('manufacturer', {}).get('display', 'Unknown Manufacturer')
        
        # Extract lot number
        lot_number = immunization_data.get('lotNumber', '')
        
        # Extract site
        site_coding = immunization_data.get('site', {}).get('coding', [{}])[0]
        site = site_coding.get('display', '')
        
        # Extract route
        route_coding = immunization_data.get('route', {}).get('coding', [{}])[0]
        route = route_coding.get('display', '')
        
        # Determine vaccine type (basic categorization)
        vaccine_type = self._determine_vaccine_type(vaccine_name, coding.get('system', ''), vaccine_code_value)
        
        # Build standardized output
        return {
            'vaccine_name': vaccine_name,
            'vaccine_type': vaccine_type,
            'vaccine_code': vaccine_code_value,
            'date_administered': date_administered,
            'dose_number': dose_sequence,
            'administered_by': administered_by,
            'healthcare_provider': administered_by,  # Default to same as administered_by unless specified separately
            'manufacturer': manufacturer,
            'lot_number': lot_number,
            'site': site,
            'route': route,
            'patient_id': patient_id,
            'source': 'FHIR',
            'source_type': 'json'
        }
    
    def _process_xml_bundle(self, bundle_element, namespace):
        """Process a FHIR Bundle resource in XML format."""
        results = []
        
        # Define namespace prefix for XPath
        ns_prefix = f"{{{namespace['fhir']}}}" if namespace else ""
        
        # Find all Immunization resources
        for entry in bundle_element.findall(f".//{ns_prefix}entry", namespace):
            resource = entry.find(f".//{ns_prefix}resource", namespace)
            if resource is None:
                continue
                
            immunization = resource.find(f".//{ns_prefix}Immunization", namespace)
            if immunization is not None:
                result = self._process_xml_immunization(immunization, namespace)
                if result:
                    results.append(result)
        
        return results
    
    def _process_xml_immunization(self, immunization_element, namespace):
        """Extract vaccination information from a FHIR Immunization resource in XML."""
        ns_prefix = f"{{{namespace['fhir']}}}" if namespace else ""
        
        # Extract status
        status_elem = immunization_element.find(f".//{ns_prefix}status", namespace)
        status = status_elem.text if status_elem is not None else None
        
        if status != 'completed':
            return None
            
        # Extract vaccine details
        vaccine_code = immunization_element.find(f".//{ns_prefix}vaccineCode", namespace)
        coding = vaccine_code.find(f".//{ns_prefix}coding", namespace) if vaccine_code is not None else None
        
        vaccine_name_elem = coding.find(f".//{ns_prefix}display", namespace) if coding is not None else None
        vaccine_name = vaccine_name_elem.text if vaccine_name_elem is not None else 'Unknown Vaccine'
        
        vaccine_code_elem = coding.find(f".//{ns_prefix}code", namespace) if coding is not None else None
        vaccine_code_value = vaccine_code_elem.text if vaccine_code_elem is not None else ''
        
        # Extract date administered
        date_elem = immunization_element.find(f".//{ns_prefix}occurrenceDateTime", namespace)
        date_administered = date_elem.text if date_elem is not None else ''
        
        if date_administered:
            try:
                date_administered = datetime.fromisoformat(date_administered.replace('Z', '+00:00'))
            except ValueError:
                date_administered = None
        
        # Extract other fields (similar to JSON processing)
        # This would be expanded for a complete implementation
        
        # Determine vaccine type
        system_elem = coding.find(f".//{ns_prefix}system", namespace) if coding is not None else None
        system = system_elem.text if system_elem is not None else ''
        
        vaccine_type = self._determine_vaccine_type(vaccine_name, system, vaccine_code_value)
        
        # Build standardized output with basic information
        return {
            'vaccine_name': vaccine_name,
            'vaccine_type': vaccine_type,
            'vaccine_code': vaccine_code_value,
            'date_administered': date_administered,
            'dose_number': 1,  # Default, would extract properly in full implementation
            'administered_by': 'Unknown Provider',  # Would extract properly in full implementation
            'healthcare_provider': 'Unknown Provider',
            'source': 'FHIR',
            'source_type': 'xml'
        }
    
    def _process_patient(self, patient_data):
        """Extract patient information from a FHIR Patient resource."""
        # Basic patient information extraction
        # This would be expanded in a full implementation
        patient_id = patient_data.get('id', '')
        
        name = patient_data.get('name', [{}])[0]
        given = name.get('given', [''])[0]
        family = name.get('family', '')
        full_name = f"{given} {family}".strip()
        
        birth_date = patient_data.get('birthDate', '')
        
        return {
            'patient_id': patient_id,
            'name': full_name,
            'birth_date': birth_date,
            'source': 'FHIR',
            'source_type': 'json'
        }
    
    def _process_xml_patient(self, patient_element, namespace):
        """Extract patient information from a FHIR Patient resource in XML."""
        # This would be implemented similar to the JSON version
        # Basic implementation for demonstration
        return {
            'patient_id': 'unknown',
            'name': 'Unknown Patient',
            'birth_date': '',
            'source': 'FHIR',
            'source_type': 'xml'
        }
    
    def _determine_vaccine_type(self, vaccine_name, coding_system, vaccine_code):
        """
        Determine the vaccine type based on name and coding.
        
        Args:
            vaccine_name (str): The name of the vaccine
            coding_system (str): The coding system URI
            vaccine_code (str): The vaccine code
            
        Returns:
            str: Determined vaccine type
        """
        # Convert to lowercase for comparison
        name_lower = vaccine_name.lower()
        
        # Common vaccine types classification
        if any(term in name_lower for term in ['covid', 'sars-cov-2', 'moderna', 'pfizer', 'biontech', 'astrazeneca', 'janssen']):
            return 'COVID-19'
        elif any(term in name_lower for term in ['influenza', 'flu']):
            return 'Influenza'
        elif any(term in name_lower for term in ['mmr', 'measles', 'mumps', 'rubella']):
            return 'MMR'
        elif any(term in name_lower for term in ['dtap', 'tdap', 'diphtheria', 'tetanus', 'pertussis']):
            return 'DTaP/Tdap'
        elif any(term in name_lower for term in ['hpv', 'human papillomavirus', 'gardasil']):
            return 'HPV'
        elif any(term in name_lower for term in ['hepatitis a', 'hep a']):
            return 'Hepatitis A'
        elif any(term in name_lower for term in ['hepatitis b', 'hep b']):
            return 'Hepatitis B'
        elif any(term in name_lower for term in ['polio', 'ipv', 'opv']):
            return 'Polio'
        elif any(term in name_lower for term in ['pneumo', 'pneumococcal']):
            return 'Pneumococcal'
        elif any(term in name_lower for term in ['varicella', 'chickenpox']):
            return 'Varicella'
        elif any(term in name_lower for term in ['zoster', 'shingles']):
            return 'Zoster'
        elif any(term in name_lower for term in ['meningococcal']):
            return 'Meningococcal'
        elif any(term in name_lower for term in ['rotavirus']):
            return 'Rotavirus'
        
        # If no match found, use a generic type
        return 'Other'


def process_fhir_file(file_path):
    """
    Process a FHIR file and extract vaccination records.
    
    Args:
        file_path (str): Path to the FHIR file
        
    Returns:
        list: List of extracted vaccination records
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            content = file.read()
            
        parser = FHIRParser(content)
        return parser.parse()
    
    except Exception as e:
        logger.error(f"Error processing FHIR file {file_path}: {str(e)}")
        raise FHIRParsingError(f"Failed to process FHIR file: {str(e)}")
