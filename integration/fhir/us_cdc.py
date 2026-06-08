"""
US CDC FHIR Integration Module
-----------------------------
Specialized module for US CDC FHIR integration, handling:
- US-specific FHIR extensions and profiles
- CDC FHIR API integration
- US-specific vaccination records parsing
- COVID-19 Vaccination Record Card integration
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

class USCDCFHIRConfig(FHIRConfig):
    """Configuration for US CDC FHIR integration."""
    
    def __init__(self, version=FHIRConfig.R4, base_url=None, auth_token=None):
        """
        Initialize US CDC FHIR configuration.
        
        Args:
            version (str): FHIR version to use
            base_url (str, optional): Base URL for CDC FHIR server
            auth_token (str, optional): Authentication token for CDC FHIR server
        """
        super().__init__(version, base_url, auth_token)
        self.country_format = "US"
        
        # CDC-specific settings
        self.cdc_profile_urls = {
            "Patient": "http://hl7.org/fhir/us/core/StructureDefinition/us-core-patient",
            "Immunization": "http://hl7.org/fhir/us/core/StructureDefinition/us-core-immunization",
            "Organization": "http://hl7.org/fhir/us/core/StructureDefinition/us-core-organization",
        }
        
        # US-specific system URLs
        self.ssn_identifier_system = "http://hl7.org/fhir/sid/us-ssn"
        self.cvx_system = "http://hl7.org/fhir/sid/cvx"
        self.ndc_system = "http://hl7.org/fhir/sid/ndc"
        
        # US COVID-19 specific settings
        self.covid_vaccines = {
            "207": "COVID-19 mRNA, LNP-S, PF, 100 mcg/0.5 mL dose",  # Moderna
            "208": "COVID-19 mRNA, LNP-S, PF, 30 mcg/0.3 mL dose",   # Pfizer
            "210": "COVID-19 vaccine, vector-nr, rS-ChAdOx1, PF, 0.5 mL", # AstraZeneca
            "212": "COVID-19 vaccine, vector-nr, rS-Ad26, PF, 0.5 mL", # Janssen
            "213": "SARS-COV-2 (COVID-19) vaccine, UNSPECIFIED"      # Unspecified
        }

class USCDCFHIRParser(FHIRParser):
    """Specialized parser for US CDC FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize US CDC FHIR parser.
        
        Args:
            config (USCDCFHIRConfig, optional): Parser configuration
        """
        super().__init__(config or USCDCFHIRConfig())
        
    def parse_cdc_vaccination_record(self, content):
        """
        Parse CDC vaccination record.
        
        Args:
            content (str): CDC vaccination record content
            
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
                
            # Check if this is a CDC vaccination record
            if not self._is_cdc_vaccination_record(data):
                raise FHIRParsingError("Not a valid CDC vaccination record")
                
            # Extract vaccination records
            return self._extract_cdc_vaccinations(data)
                
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRParsingError(f"Failed to parse CDC vaccination record: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _is_cdc_vaccination_record(self, data):
        """
        Check if data is a CDC vaccination record.
        
        Args:
            data (dict): Parsed data
            
        Returns:
            bool: True if CDC vaccination record
        """
        # Check for Bundle with specific profile
        if data.get('resourceType') != 'Bundle':
            return False
            
        # Check for US Core profile references
        for entry in data.get('entry', []):
            resource = entry.get('resource', {})
            meta = resource.get('meta', {})
            profiles = meta.get('profile', [])
            
            for profile in profiles:
                if 'hl7.org/fhir/us/core' in profile:
                    return True
                    
        return False
        
    def _extract_cdc_vaccinations(self, data):
        """
        Extract vaccination records from CDC vaccination record.
        
        Args:
            data (dict): Parsed CDC vaccination record data
            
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
                # Extract vaccination info
                vaccination = self._extract_vaccination_info(resource)
                
                # Add patient info
                vaccination.update(patient_info)
                
                vaccinations.append(vaccination)
                    
        return vaccinations
        
    def _extract_patient_info(self, patient_data):
        """Extract patient information from Patient resource."""
        info = {"patient_id": patient_data.get('id', '')}
        
        # Extract SSN if available
        for identifier in patient_data.get('identifier', []):
            if identifier.get('system') == self.config.ssn_identifier_system:
                info['ssn'] = identifier.get('value', '')
                break
                
        # Extract name
        for name in patient_data.get('name', []):
            if name.get('use') == 'official':
                info['given_name'] = ' '.join(name.get('given', []))
                info['family_name'] = name.get('family', '')
                break
                
        # Extract birth date
        info['birth_date'] = patient_data.get('birthDate', '')
        
        # Extract address
        for address in patient_data.get('address', []):
            if address.get('use') == 'home':
                info['address'] = {
                    'line': address.get('line', []),
                    'city': address.get('city', ''),
                    'state': address.get('state', ''),
                    'postalCode': address.get('postalCode', ''),
                    'country': address.get('country', 'US')
                }
                break
                
        return info
        
    def _extract_vaccination_info(self, immunization_data):
        """Extract vaccination information from Immunization resource."""
        vaccination = {
            'source': 'US CDC',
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
            
            if system == self.config.cvx_system:
                vaccination['vaccine_code'] = code
                vaccination['vaccine_name'] = display or self.config.covid_vaccines.get(code, '')
                
                # Determine vaccine type
                vaccination['vaccine_type'] = self._determine_vaccine_type(display, code)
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
        
        # Extract performer (healthcare provider)
        for performer in immunization_data.get('performer', []):
            actor = performer.get('actor', {})
            vaccination['administered_by'] = actor.get('display', '')
            break
            
        # Extract location
        location = immunization_data.get('location', {})
        vaccination['location'] = location.get('display', '')
        
        return vaccination
        
    def _determine_vaccine_type(self, display, code):
        """Determine vaccine type from CVX code or display name."""
        if not display and not code:
            return "Unknown"
            
        display_lower = (display or '').lower()
        
        # Check for COVID-19 vaccines
        if code in self.config.covid_vaccines or 'covid' in display_lower or 'sars-cov-2' in display_lower:
            return "COVID-19"
            
        # Check for other common vaccine types
        if 'influenza' in display_lower or 'flu' in display_lower:
            return "Influenza"
        elif 'mmr' in display_lower or any(x in display_lower for x in ['measles', 'mumps', 'rubella']):
            return "MMR"
        elif 'dtap' in display_lower or 'tdap' in display_lower or any(x in display_lower for x in ['diphtheria', 'tetanus', 'pertussis']):
            return "DTaP/Tdap"
        elif 'hpv' in display_lower or 'papillomavirus' in display_lower:
            return "HPV"
        elif 'hepatitis a' in display_lower or 'hep a' in display_lower:
            return "Hepatitis A"
        elif 'hepatitis b' in display_lower or 'hep b' in display_lower:
            return "Hepatitis B"
        elif 'polio' in display_lower or 'ipv' in display_lower:
            return "Polio"
        elif 'pneumo' in display_lower:
            return "Pneumococcal"
        elif 'rotavirus' in display_lower or 'rota' in display_lower:
            return "Rotavirus"
        elif 'varicella' in display_lower or 'chicken pox' in display_lower:
            return "Varicella"
        elif 'zoster' in display_lower or 'shingles' in display_lower:
            return "Zoster"
            
        return "Other"

class USCDCFHIRExporter(FHIRExporter):
    """Specialized exporter for US CDC FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize US CDC FHIR exporter.
        
        Args:
            config (USCDCFHIRConfig, optional): Exporter configuration
        """
        super().__init__(config or USCDCFHIRConfig())
        
    def export_vaccination_record(self, vaccinations, patient_info):
        """
        Export vaccination record Bundle.
        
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
                    "http://hl7.org/fhir/us/core/StructureDefinition/us-core-documentreference"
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
        """Create FHIR Composition resource for vaccination record."""
        now_isoformat = datetime.utcnow().isoformat() + "Z"
        
        return {
            "resourceType": "Composition",
            "meta": {
                "profile": [
                    "http://hl7.org/fhir/us/core/StructureDefinition/us-core-composition"
                ]
            },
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
                "reference": f"Patient/{patient_info.get('patient_id', '')}"
            },
            "date": now_isoformat,
            "author": [
                {
                    "reference": "Organization/CDC"
                }
            ],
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
                    "entry": [
                        {
                            "reference": "Immunization/example"
                        }
                    ]
                }
            ]
        }
        
    def _create_patient_resource(self, patient_info):
        """Create FHIR Patient resource for vaccination record."""
        patient = {
            "resourceType": "Patient",
            "meta": {
                "profile": [
                    "http://hl7.org/fhir/us/core/StructureDefinition/us-core-patient"
                ]
            },
            "id": patient_info.get('patient_id', ''),
            "identifier": []
        }
        
        # Add SSN if available
        if 'ssn' in patient_info:
            patient["identifier"].append({
                "system": self.config.ssn_identifier_system,
                "value": patient_info['ssn']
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
            
        # Add address if available
        if 'address' in patient_info:
            address = patient_info['address']
            patient["address"] = [
                {
                    "use": "home",
                    "line": address.get('line', []),
                    "city": address.get('city', ''),
                    "state": address.get('state', ''),
                    "postalCode": address.get('postalCode', ''),
                    "country": address.get('country', 'US')
                }
            ]
            
        return patient
        
    def _create_immunization_resource(self, vaccination, patient_info):
        """Create FHIR Immunization resource for vaccination record."""
        immunization = {
            "resourceType": "Immunization",
            "meta": {
                "profile": [
                    "http://hl7.org/fhir/us/core/StructureDefinition/us-core-immunization"
                ]
            },
            "status": vaccination.get('status', 'completed'),
            "patient": {
                "reference": f"Patient/{patient_info.get('patient_id', '')}"
            },
            "occurrenceDateTime": vaccination.get('date_administered', ''),
            "primarySource": True,
            "vaccineCode": {
                "coding": [
                    {
                        "system": self.config.cvx_system,
                        "code": vaccination.get('vaccine_code', ''),
                        "display": vaccination.get('vaccine_name', '')
                    }
                ],
                "text": vaccination.get('vaccine_name', '')
            }
        }
        
        # Add protocol applied if dose number is available
        if 'dose_number' in vaccination:
            immunization["protocolApplied"] = [
                {
                    "doseNumberPositiveInt": vaccination['dose_number']
                }
            ]
            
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
                ],
                "text": vaccination['site']
            }
            
        # Add performer if available
        if 'administered_by' in vaccination:
            immunization["performer"] = [
                {
                    "actor": {
                        "display": vaccination['administered_by']
                    }
                }
            ]
            
        # Add location if available
        if 'location' in vaccination:
            immunization["location"] = {
                "display": vaccination['location']
            }
            
        return immunization

class USCDCFHIRValidator(FHIRValidator):
    """Specialized validator for US CDC FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize US CDC FHIR validator.
        
        Args:
            config (USCDCFHIRConfig, optional): Validator configuration
        """
        super().__init__(config or USCDCFHIRConfig())
        
    def validate_us_core_profile(self, resource):
        """
        Validate resource against US Core profile.
        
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
            
        # Then check for US Core profile compliance
        resource_type = resource.resource_type
        
        # Check if there's a US Core profile for this resource type
        us_core_profile = self.config.cdc_profile_urls.get(resource_type)
        if not us_core_profile:
            logger.warning(f"No US Core profile defined for resource type {resource_type}")
            return True
            
        # Check if the resource conforms to the US Core profile
        # This would typically involve more complex validation against the profile
        # For simplicity, we just check if required US Core fields are present
        
        if resource_type == "Patient":
            return self._validate_us_core_patient(resource.data)
        elif resource_type == "Immunization":
            return self._validate_us_core_immunization(resource.data)
            
        return True
        
    def _validate_us_core_patient(self, data):
        """Validate US Core Patient resource."""
        # Check for required fields
        required_fields = ['name', 'gender']
        for field in required_fields:
            if field not in data or not data[field]:
                logger.warning(f"US Core Patient resource missing required field: {field}")
                
                if self.config.validation_level == "strict":
                    raise FHIRValidationError(f"US Core Patient resource must have a {field}")
                    
                return False
                
        return True
        
    def _validate_us_core_immunization(self, data):
        """Validate US Core Immunization resource."""
        # Check for required fields
        required_fields = ['status', 'vaccineCode', 'patient', 'occurrenceDateTime', 'primarySource']
        for field in required_fields:
            if field not in data or not data[field]:
                logger.warning(f"US Core Immunization resource missing required field: {field}")
                
                if self.config.validation_level == "strict":
                    raise FHIRValidationError(f"US Core Immunization resource must have a {field}")
                    
                return False
                
        # Check for CVX coding
        has_cvx_coding = False
        
        for coding in data.get('vaccineCode', {}).get('coding', []):
            if coding.get('system') == self.config.cvx_system:
                has_cvx_coding = True
                break
                
        if not has_cvx_coding:
            logger.warning("US Core Immunization resource missing CVX vaccine coding")
            
            if self.config.validation_level == "strict":
                raise FHIRValidationError("US Core Immunization resource should have a CVX vaccine coding")
                
            return False
            
        return True
