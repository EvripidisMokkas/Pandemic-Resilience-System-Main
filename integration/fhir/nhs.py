"""
NHS FHIR Integration Module
---------------------------
Specialized module for NHS (UK) FHIR integration, handling:
- UK-specific FHIR extensions and profiles
- NHS Digital API integration
- UK-specific vaccination records parsing
- NHS COVID Pass integration
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Union

from .core import (
    FHIRConfig, FHIRResource, FHIRParser, FHIRExporter,
    FHIRValidator, FHIRIntegrationError, FHIRParsingError
)

# Setup logging
logger = logging.getLogger(__name__)

class NHSFHIRConfig(FHIRConfig):
    """Configuration for NHS FHIR integration."""
    
    def __init__(self, version=FHIRConfig.R4, base_url=None, auth_token=None):
        """
        Initialize NHS FHIR configuration.
        
        Args:
            version (str): FHIR version to use
            base_url (str, optional): Base URL for NHS FHIR server
            auth_token (str, optional): Authentication token for NHS FHIR server
        """
        super().__init__(version, base_url, auth_token)
        self.country_format = "UK"
        
        # NHS-specific settings
        self.nhs_profile_urls = {
            "Patient": "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Patient",
            "Immunization": "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Immunization",
            "Organization": "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Organization",
        }
        
        # NHS system URLs
        self.nhs_identifier_system = "https://fhir.nhs.uk/Id/nhs-number"
        self.snomed_system = "http://snomed.info/sct"
        
        # NHS COVID Pass specific settings
        self.covid_pass_enabled = True
        self.covid_vaccines = {
            "1119349007": "COVID-19 mRNA Vaccine",  # Pfizer
            "1119305005": "COVID-19 Vaccine",       # AstraZeneca
            "1119348009": "COVID-19 mRNA Vaccine",  # Moderna
            "1162643001": "COVID-19 Vaccine",       # Janssen
        }

class NHSFHIRParser(FHIRParser):
    """Specialized parser for NHS FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize NHS FHIR parser.
        
        Args:
            config (NHSFHIRConfig, optional): Parser configuration
        """
        super().__init__(config or NHSFHIRConfig())
        
    def parse_nhs_covid_pass(self, content):
        """
        Parse NHS COVID Pass data.
        
        Args:
            content (str): NHS COVID Pass content
            
        Returns:
            List[Dict]: List of extracted vaccination records
            
        Raises:
            FHIRParsingError: If parsing fails
        """
        try:
            # Detect and parse content
            content_type = self._detect_content_type(content)
            
            if content_type == 'json':
                data = json.loads(content)
            else:
                # Convert XML to JSON first
                resource = self._parse_xml(content)
                data = resource.data
                
            # Check if this is an NHS COVID Pass
            if not self._is_nhs_covid_pass(data):
                raise FHIRParsingError("Not a valid NHS COVID Pass")
                
            # Extract vaccination records
            return self._extract_covid_pass_vaccinations(data)
                
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRParsingError(f"Failed to parse NHS COVID Pass: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _is_nhs_covid_pass(self, data):
        """
        Check if data is an NHS COVID Pass.
        
        Args:
            data (dict): Parsed data
            
        Returns:
            bool: True if NHS COVID Pass
        """
        # Check for Bundle with specific profile
        if data.get('resourceType') != 'Bundle':
            return False
            
        # Check for NHS profile references
        for entry in data.get('entry', []):
            resource = entry.get('resource', {})
            meta = resource.get('meta', {})
            profiles = meta.get('profile', [])
            
            for profile in profiles:
                if 'fhir.nhs.uk' in profile and 'covid-19' in profile.lower():
                    return True
                    
        return False
        
    def _extract_covid_pass_vaccinations(self, data):
        """
        Extract vaccination records from NHS COVID Pass.
        
        Args:
            data (dict): Parsed NHS COVID Pass data
            
        Returns:
            List[Dict]: List of extracted vaccination records
        """
        vaccinations = []
        
        # Find patient information
        patient_info = {}
        
        for entry in data.get('entry', []):
            resource = entry.get('resource', {})
            
            if resource.get('resourceType') == 'Patient':
                # Extract patient info
                patient_info = self._extract_patient_info(resource)
                
            elif resource.get('resourceType') == 'Immunization':
                # Check if it's a COVID-19 vaccination
                if self._is_covid_vaccination(resource):
                    vaccination = self._extract_vaccination_info(resource)
                    
                    # Add patient info
                    vaccination.update(patient_info)
                    
                    vaccinations.append(vaccination)
                    
        return vaccinations
        
    def _extract_patient_info(self, patient_data):
        """Extract patient information from Patient resource."""
        info = {"patient_id": patient_data.get('id', '')}
        
        # Extract NHS Number
        for identifier in patient_data.get('identifier', []):
            if identifier.get('system') == self.config.nhs_identifier_system:
                info['nhs_number'] = identifier.get('value', '')
                break
                
        # Extract name
        for name in patient_data.get('name', []):
            if name.get('use') == 'official':
                info['given_name'] = ' '.join(name.get('given', []))
                info['family_name'] = name.get('family', '')
                break
                
        # Extract birth date
        info['birth_date'] = patient_data.get('birthDate', '')
        
        return info
        
    def _is_covid_vaccination(self, immunization_data):
        """Check if immunization is a COVID-19 vaccination."""
        # Check vaccine coding
        vaccine_code = immunization_data.get('vaccineCode', {})
        
        for coding in vaccine_code.get('coding', []):
            code = coding.get('code', '')
            system = coding.get('system', '')
            
            # Check for SNOMED CT COVID-19 vaccine codes
            if system == self.config.snomed_system:
                if code in self.config.covid_vaccines:
                    return True
                    
            # Check for display text containing COVID
            display = coding.get('display', '').lower()
            if 'covid' in display or 'sars-cov-2' in display:
                return True
                
        return False
        
    def _extract_vaccination_info(self, immunization_data):
        """Extract vaccination information from Immunization resource."""
        vaccination = {
            'source': 'NHS COVID Pass',
            'source_type': 'FHIR'
        }
        
        # Extract status
        vaccination['status'] = immunization_data.get('status', '')
        
        # Extract vaccine details
        vaccine_code = immunization_data.get('vaccineCode', {})
        for coding in vaccine_code.get('coding', []):
            code = coding.get('code', '')
            system = coding.get('system', '')
            display = coding.get('display', '')
            
            if system == self.config.snomed_system:
                vaccination['vaccine_code'] = code
                vaccination['vaccine_name'] = display or self.config.covid_vaccines.get(code, 'COVID-19 Vaccine')
                vaccination['vaccine_type'] = 'COVID-19'
                break
                
        # Extract date administered
        date_administered = immunization_data.get('occurrenceDateTime', '')
        if date_administered:
            try:
                vaccination['date_administered'] = datetime.fromisoformat(
                    date_administered.replace('Z', '+00:00')
                )
            except ValueError:
                vaccination['date_administered'] = date_administered
                
        # Extract dose information
        protocol_applied = immunization_data.get('protocolApplied', [{}])[0]
        vaccination['dose_number'] = protocol_applied.get('doseNumberPositiveInt', 1)
        
        # Extract manufacturer
        manufacturer = immunization_data.get('manufacturer', {})
        vaccination['manufacturer'] = manufacturer.get('display', '')
        
        # Extract lot number
        vaccination['lot_number'] = immunization_data.get('lotNumber', '')
        
        # Extract site
        site = immunization_data.get('site', {})
        vaccination['site'] = site.get('text', '') or site.get('coding', [{}])[0].get('display', '')
        
        return vaccination

class NHSFHIRExporter(FHIRExporter):
    """Specialized exporter for NHS FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize NHS FHIR exporter.
        
        Args:
            config (NHSFHIRConfig, optional): Exporter configuration
        """
        super().__init__(config or NHSFHIRConfig())
        
    def export_covid_pass(self, vaccinations, patient_info):
        """
        Export COVID Pass Bundle with vaccination records.
        
        Args:
            vaccinations (List[Dict]): List of vaccination records
            patient_info (Dict): Patient information
            
        Returns:
            str: FHIR Bundle in JSON format
            
        Raises:
            FHIRExportError: If export fails
        """
        # Create Bundle resource
        bundle_data = {
            "resourceType": "Bundle",
            "type": "document",
            "meta": {
                "profile": [
                    "https://fhir.nhs.uk/StructureDefinition/NHSDigital-COVID-Pass"
                ]
            },
            "entry": []
        }
        
        # Add composition resource
        composition = self._create_composition_resource(patient_info)
        bundle_data["entry"].append({
            "resource": composition
        })
        
        # Add patient resource
        patient = self._create_patient_resource(patient_info)
        bundle_data["entry"].append({
            "resource": patient
        })
        
        # Add immunization resources
        for vaccination in vaccinations:
            immunization = self._create_immunization_resource(vaccination, patient_info)
            bundle_data["entry"].append({
                "resource": immunization
            })
            
        # Create Bundle resource and export to JSON
        bundle = FHIRResource("Bundle", bundle_data)
        return bundle.to_json()
        
    def _create_composition_resource(self, patient_info):
        """Create FHIR Composition resource for COVID Pass."""
        now_isoformat = datetime.utcnow().isoformat() + "Z"
        
        return {
            "resourceType": "Composition",
            "meta": {
                "profile": [
                    "https://fhir.nhs.uk/StructureDefinition/NHSDigital-COVID-Pass-Composition"
                ]
            },
            "status": "final",
            "type": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "41000179103",
                        "display": "COVID-19 Immunization Record"
                    }
                ]
            },
            "subject": {
                "reference": f"Patient/{patient_info.get('patient_id', '')}"
            },
            "date": now_isoformat,
            "author": [
                {
                    "reference": "Organization/NHS-Digital"
                }
            ],
            "title": "COVID-19 Immunization Record",
            "section": [
                {
                    "title": "Immunizations",
                    "code": {
                        "coding": [
                            {
                                "system": "http://snomed.info/sct",
                                "code": "1102181000000102",
                                "display": "Immunization record"
                            }
                        ]
                    },
                    "entry": [
                        {
                            "reference": "Immunization/example"
                        }
                    ]
                }
            ]
        }
        
    def _create_patient_resource(self, patient_info):
        """Create FHIR Patient resource for COVID Pass."""
        patient = {
            "resourceType": "Patient",
            "meta": {
                "profile": [
                    "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Patient"
                ]
            },
            "id": patient_info.get('patient_id', ''),
            "identifier": []
        }
        
        # Add NHS Number if available
        if 'nhs_number' in patient_info:
            patient["identifier"].append({
                "system": self.config.nhs_identifier_system,
                "value": patient_info['nhs_number']
            })
            
        # Add name
        if 'given_name' in patient_info or 'family_name' in patient_info:
            patient["name"] = [
                {
                    "use": "official",
                    "family": patient_info.get('family_name', ''),
                    "given": [patient_info.get('given_name', '')]
                }
            ]
            
        # Add birth date
        if 'birth_date' in patient_info:
            patient["birthDate"] = patient_info['birth_date']
            
        return patient
        
    def _create_immunization_resource(self, vaccination, patient_info):
        """Create FHIR Immunization resource for COVID Pass."""
        immunization = {
            "resourceType": "Immunization",
            "meta": {
                "profile": [
                    "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Immunization"
                ]
            },
            "status": vaccination.get('status', 'completed'),
            "vaccineCode": {
                "coding": [
                    {
                        "system": self.config.snomed_system,
                        "code": vaccination.get('vaccine_code', ''),
                        "display": vaccination.get('vaccine_name', 'COVID-19 Vaccine')
                    }
                ]
            },
            "patient": {
                "reference": f"Patient/{patient_info.get('patient_id', '')}"
            },
            "occurrenceDateTime": vaccination.get('date_administered', ''),
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": vaccination.get('dose_number', 1)
                }
            ]
        }
        
        # Add manufacturer if available
        if 'manufacturer' in vaccination:
            immunization["manufacturer"] = {
                "display": vaccination['manufacturer']
            }
            
        # Add lot number if available
        if 'lot_number' in vaccination:
            immunization["lotNumber"] = vaccination['lot_number']
            
        # Add site if available
        if 'site' in vaccination:
            immunization["site"] = {
                "coding": [
                    {
                        "display": vaccination['site']
                    }
                ]
            }
            
        return immunization

class NHSFHIRValidator(FHIRValidator):
    """Specialized validator for NHS FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize NHS FHIR validator.
        
        Args:
            config (NHSFHIRConfig, optional): Validator configuration
        """
        super().__init__(config or NHSFHIRConfig())
        
    def validate_nhs_profile(self, resource):
        """
        Validate resource against NHS profile.
        
        Args:
            resource (FHIRResource): Resource to validate
            
        Returns:
            bool: True if valid
            
        Raises:
            FHIRValidationError: If validation fails
        """
        # First perform basic FHIR validation
        if not super().validate(resource):
            return False
            
        # Then check for NHS profile compliance
        resource_type = resource.resource_type
        
        # Check if there's an NHS profile for this resource type
        nhs_profile = self.config.nhs_profile_urls.get(resource_type)
        if not nhs_profile:
            logger.warning(f"No NHS profile defined for resource type {resource_type}")
            return True
            
        # Check if the resource conforms to the NHS profile
        # This would typically involve more complex validation against the profile
        # For simplicity, we just check if required NHS fields are present
        
        if resource_type == "Patient":
            return self._validate_nhs_patient(resource.data)
        elif resource_type == "Immunization":
            return self._validate_nhs_immunization(resource.data)
            
        return True
        
    def _validate_nhs_patient(self, data):
        """Validate NHS Patient resource."""
        # Check for NHS Number identifier
        has_nhs_number = False
        
        for identifier in data.get('identifier', []):
            if identifier.get('system') == self.config.nhs_identifier_system:
                has_nhs_number = True
                break
                
        if not has_nhs_number:
            logger.warning("NHS Patient resource missing NHS Number identifier")
            
            if self.config.validation_level == "strict":
                raise FHIRValidationError("NHS Patient resource must have an NHS Number identifier")
                
            return False
            
        return True
        
    def _validate_nhs_immunization(self, data):
        """Validate NHS Immunization resource."""
        # Check for SNOMED CT vaccine coding
        has_snomed_coding = False
        
        for coding in data.get('vaccineCode', {}).get('coding', []):
            if coding.get('system') == self.config.snomed_system:
                has_snomed_coding = True
                break
                
        if not has_snomed_coding:
            logger.warning("NHS Immunization resource missing SNOMED CT vaccine coding")
            
            if self.config.validation_level == "strict":
                raise FHIRValidationError("NHS Immunization resource must have a SNOMED CT vaccine coding")
                
            return False
            
        return True
