"""
Australian My Health Record (MHR) FHIR Integration Module
-------------------------------------------------------
Specialized module for Australian MHR FHIR integration, handling:
- Australia-specific FHIR extensions and profiles
- My Health Record API integration
- Australian Digital Health Agency (ADHA) standards
- Australian Immunisation Register (AIR) data formats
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

class AusMHRFHIRConfig(FHIRConfig):
    """Configuration for Australian MHR FHIR integration."""
    
    def __init__(self, version=FHIRConfig.R4, base_url=None, auth_token=None):
        """
        Initialize Australian MHR FHIR configuration.
        
        Args:
            version (str): FHIR version to use
            base_url (str, optional): Base URL for MHR FHIR server
            auth_token (str, optional): Authentication token for MHR FHIR server
        """
        super().__init__(version, base_url, auth_token)
        self.country_format = "AU"
        
        # MHR-specific settings
        self.au_profile_urls = {
            "Patient": "http://hl7.org.au/fhir/StructureDefinition/au-patient",
            "Immunization": "http://hl7.org.au/fhir/StructureDefinition/au-immunization",
            "Organization": "http://hl7.org.au/fhir/StructureDefinition/au-organization",
        }
        
        # Australian identifier systems
        self.medicare_identifier_system = "http://ns.electronichealth.net.au/id/medicare-number"
        self.ihi_identifier_system = "http://ns.electronichealth.net.au/id/hi/ihi/1.0"
        self.hpii_identifier_system = "http://ns.electronichealth.net.au/id/hi/hpii/1.0"
        
        # Australian Immunisation Register vaccine codes
        self.air_vaccine_codes = {
            "COVID19": "COVID-19 Vaccine",
            "COVAX": "COVID-19 AstraZeneca",
            "COVCM": "COVID-19 Comirnaty (Pfizer)",
            "COVSP": "COVID-19 Spikevax (Moderna)",
            "COVNR": "COVID-19 Nuvaxovid (Novavax)",
            "FLUV4": "Influenza (quadrivalent)",
            "MMR": "Measles, Mumps, Rubella",
            "DTPA": "Diphtheria, Tetanus, Pertussis",
            "MENC": "Meningococcal C",
            "HEPB": "Hepatitis B",
            "HPV": "Human Papillomavirus",
            "PNEUM": "Pneumococcal",
            "ROTA": "Rotavirus",
            "VARI": "Varicella (Chickenpox)",
            "HEPA": "Hepatitis A",
        }
        
        # Australian state/territory codes
        self.state_codes = {
            "ACT": "Australian Capital Territory",
            "NSW": "New South Wales",
            "NT": "Northern Territory",
            "QLD": "Queensland",
            "SA": "South Australia",
            "TAS": "Tasmania",
            "VIC": "Victoria",
            "WA": "Western Australia"
        }

class AusMHRFHIRParser(FHIRParser):
    """Specialized parser for Australian MHR FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize Australian MHR FHIR parser.
        
        Args:
            config (AusMHRFHIRConfig, optional): Parser configuration
        """
        super().__init__(config or AusMHRFHIRConfig())
        
    def parse_mhr_immunization_record(self, content):
        """
        Parse Australian MHR immunization record.
        
        Args:
            content (str): MHR immunization record content
            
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
                
            # Check if this is an Australian MHR record
            if not self._is_aus_mhr_record(data):
                raise FHIRParsingError("Not a valid Australian My Health Record")
                
            # Extract vaccination records
            return self._extract_aus_vaccinations(data)
                
        except Exception as e:
            if not isinstance(e, FHIRIntegrationError):
                e = FHIRParsingError(f"Failed to parse Australian MHR record: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _is_aus_mhr_record(self, data):
        """
        Check if data is an Australian MHR record.
        
        Args:
            data (dict): Parsed data
            
        Returns:
            bool: True if Australian MHR record
        """
        # Check for Bundle with specific profile
        if data.get('resourceType') != 'Bundle':
            return False
            
        # Check for Australian profile references
        for entry in data.get('entry', []):
            resource = entry.get('resource', {})
            meta = resource.get('meta', {})
            profiles = meta.get('profile', [])
            
            for profile in profiles:
                if 'hl7.org.au/fhir' in profile:
                    return True
                    
            # Check for Australian identifiers
            if resource.get('resourceType') == 'Patient':
                for identifier in resource.get('identifier', []):
                    system = identifier.get('system', '')
                    if 'electronichealth.net.au' in system:
                        return True
                    
        return False
        
    def _extract_aus_vaccinations(self, data):
        """
        Extract vaccination records from Australian MHR record.
        
        Args:
            data (dict): Parsed Australian MHR record data
            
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
        
        # Extract Medicare number if available
        for identifier in patient_data.get('identifier', []):
            if identifier.get('system') == self.config.medicare_identifier_system:
                info['medicare_number'] = identifier.get('value', '')
            elif identifier.get('system') == self.config.ihi_identifier_system:
                info['ihi'] = identifier.get('value', '')
                
        # Extract name
        for name in patient_data.get('name', []):
            if name.get('use') == 'official':
                info['given_name'] = ' '.join(name.get('given', []))
                info['family_name'] = name.get('family', '')
                break
                
        # Extract birth date
        info['birth_date'] = patient_data.get('birthDate', '')
        
        # Extract gender
        info['gender'] = patient_data.get('gender', '')
        
        # Extract address
        for address in patient_data.get('address', []):
            if address.get('use') == 'home':
                state_code = address.get('state', '')
                info['address'] = {
                    'line': address.get('line', []),
                    'city': address.get('city', ''),
                    'state': self.config.state_codes.get(state_code, state_code),
                    'postalCode': address.get('postalCode', ''),
                    'country': address.get('country', 'Australia')
                }
                break
                
        return info
        
    def _extract_vaccination_info(self, immunization_data):
        """Extract vaccination information from Immunization resource."""
        vaccination = {
            'source': 'Australian My Health Record',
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
            
            # Prioritize Australian vaccine codes
            if 'electronichealth.net.au' in system or 'pbs.gov.au' in system:
                vaccination['vaccine_code'] = code
                vaccination['vaccine_name'] = display or self.config.air_vaccine_codes.get(code, '')
                
                # Determine vaccine type
                vaccination['vaccine_type'] = self._determine_vaccine_type(display, code)
                break
        
        # If no Australian code found, use any available code
        if 'vaccine_code' not in vaccination:
            coding = vaccine_code.get('coding', [{}])[0]
            vaccination['vaccine_code'] = coding.get('code', '')
            vaccination['vaccine_name'] = coding.get('display', '') or vaccine_code.get('text', '')
            vaccination['vaccine_type'] = self._determine_vaccine_type(vaccination['vaccine_name'], '')
                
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
        vaccination['series_doses'] = protocol_applied.get('seriesDosesPositiveInt')
        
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
            actor_reference = actor.get('reference', '')
            actor_display = actor.get('display', '')
            
            # Try to get practitioner details
            if actor_reference.startswith('Practitioner/'):
                vaccination['administered_by'] = actor_display
                vaccination['practitioner_id'] = actor_reference.replace('Practitioner/', '')
                break
            elif actor_reference.startswith('Organization/'):
                vaccination['administered_by'] = actor_display
                vaccination['organization_id'] = actor_reference.replace('Organization/', '')
                break
            else:
                vaccination['administered_by'] = actor_display
            
        # Extract location
        location = immunization_data.get('location', {})
        vaccination['location'] = location.get('display', '')
        
        # Extract recorded date
        vaccination['recorded_date'] = immunization_data.get('recorded', '')
        
        # Extract Australian Immunisation Register attributes from extension
        for extension in immunization_data.get('extension', []):
            url = extension.get('url', '')
            
            if 'immunizationrecordsource' in url.lower():
                source_value = extension.get('valueCodeableConcept', {}).get('text', '')
                if source_value:
                    vaccination['record_source'] = source_value
                    
            elif 'immunization-air-encounter' in url.lower():
                air_id = extension.get('valueIdentifier', {}).get('value', '')
                if air_id:
                    vaccination['air_encounter_id'] = air_id
        
        return vaccination
        
    def _determine_vaccine_type(self, display, code):
        """Determine vaccine type from vaccine code or display name."""
        if not display and not code:
            return "Unknown"
            
        display_lower = (display or '').lower()
        
        # Check for COVID-19 vaccines
        if code in ['COVID19', 'COVAX', 'COVCM', 'COVSP', 'COVNR'] or 'covid' in display_lower:
            return "COVID-19"
            
        # Check for other common vaccine types
        if 'influenza' in display_lower or 'flu' in display_lower:
            return "Influenza"
        elif 'mmr' in display_lower or any(x in display_lower for x in ['measles', 'mumps', 'rubella']):
            return "MMR"
        elif 'dtpa' in display_lower or 'dtp' in display_lower or any(x in display_lower for x in ['diphtheria', 'tetanus', 'pertussis']):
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
            
        return "Other"

class AusMHRFHIRExporter(FHIRExporter):
    """Specialized exporter for Australian MHR FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize Australian MHR FHIR exporter.
        
        Args:
            config (AusMHRFHIRConfig, optional): Exporter configuration
        """
        super().__init__(config or AusMHRFHIRConfig())
        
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
                    "http://hl7.org.au/fhir/StructureDefinition/au-immunizationrecord"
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
                    "http://hl7.org.au/fhir/StructureDefinition/au-composition"
                ]
            },
            "status": "final",
            "type": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": "11369-6",
                        "display": "Immunization Record"
                    }
                ]
            },
            "subject": {
                "reference": f"Patient/{patient_info.get('patient_id', '')}"
            },
            "date": now_isoformat,
            "author": [
                {
                    "reference": "Organization/example"
                }
            ],
            "title": "Australian Immunisation Record",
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
                    "http://hl7.org.au/fhir/StructureDefinition/au-patient"
                ]
            },
            "id": patient_info.get('patient_id', ''),
            "identifier": []
        }
        
        # Add Medicare number if available
        if 'medicare_number' in patient_info:
            patient["identifier"].append({
                "system": self.config.medicare_identifier_system,
                "value": patient_info['medicare_number']
            })
            
        # Add IHI if available
        if 'ihi' in patient_info:
            patient["identifier"].append({
                "system": self.config.ihi_identifier_system,
                "value": patient_info['ihi']
            })
            
        # Add name
        if 'given_name' in patient_info or 'family_name' in patient_info:
            patient["name"] = [
                {
                    "use": "official",
                    "family": patient_info.get('family_name', ''),
                    "given": [g.strip() for g in patient_info.get('given_name', '').split()]
                }
            ]
            
        # Add birth date
        if 'birth_date' in patient_info:
            patient["birthDate"] = patient_info['birth_date']
            
        # Add gender
        if 'gender' in patient_info:
            patient["gender"] = patient_info['gender']
            
        # Add address if available
        if 'address' in patient_info:
            address = patient_info['address']
            
            # Convert full state name to code if needed
            state = address.get('state', '')
            state_code = state
            
            for code, name in self.config.state_codes.items():
                if name.lower() == state.lower():
                    state_code = code
                    break
                    
            patient["address"] = [
                {
                    "use": "home",
                    "line": address.get('line', []),
                    "city": address.get('city', ''),
                    "state": state_code,
                    "postalCode": address.get('postalCode', ''),
                    "country": address.get('country', 'Australia')
                }
            ]
            
        return patient
        
    def _create_immunization_resource(self, vaccination, patient_info):
        """Create FHIR Immunization resource for vaccination record."""
        immunization = {
            "resourceType": "Immunization",
            "meta": {
                "profile": [
                    "http://hl7.org.au/fhir/StructureDefinition/au-immunization"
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
                        "system": "http://pbs.gov.au/code/item",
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
            
            if 'series_doses' in vaccination:
                immunization["protocolApplied"][0]["seriesDosesPositiveInt"] = vaccination['series_doses']
            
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
                        "system": "http://terminology.hl7.org/CodeSystem/v3-ActSite",
                        "display": vaccination['site']
                    }
                ],
                "text": vaccination['site']
            }
            
        # Add performer if available
        if 'administered_by' in vaccination:
            performer = {
                "actor": {
                    "display": vaccination['administered_by']
                }
            }
            
            # Add reference if available
            if 'practitioner_id' in vaccination:
                performer["actor"]["reference"] = f"Practitioner/{vaccination['practitioner_id']}"
            elif 'organization_id' in vaccination:
                performer["actor"]["reference"] = f"Organization/{vaccination['organization_id']}"
                
            immunization["performer"] = [performer]
            
        # Add location if available
        if 'location' in vaccination:
            immunization["location"] = {
                "display": vaccination['location']
            }
            
        # Add recorded date if available
        if 'recorded_date' in vaccination:
            immunization["recorded"] = vaccination['recorded_date']
            
        # Add Australian Immunisation Register extensions if available
        extensions = []
        
        if 'record_source' in vaccination:
            extensions.append({
                "url": "http://hl7.org.au/fhir/StructureDefinition/immunizationrecordsource",
                "valueCodeableConcept": {
                    "text": vaccination['record_source']
                }
            })
            
        if 'air_encounter_id' in vaccination:
            extensions.append({
                "url": "http://hl7.org.au/fhir/StructureDefinition/immunization-air-encounter",
                "valueIdentifier": {
                    "system": "http://ns.electronichealth.net.au/id/air-encounter",
                    "value": vaccination['air_encounter_id']
                }
            })
            
        if extensions:
            immunization["extension"] = extensions
            
        return immunization

class AusMHRFHIRValidator(FHIRValidator):
    """Specialized validator for Australian MHR FHIR resources."""
    
    def __init__(self, config=None):
        """
        Initialize Australian MHR FHIR validator.
        
        Args:
            config (AusMHRFHIRConfig, optional): Validator configuration
        """
        super().__init__(config or AusMHRFHIRConfig())
        
    def validate_au_profile(self, resource):
        """
        Validate resource against Australian profile.
        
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
            
        # Then check for Australian profile compliance
        resource_type = resource.resource_type
        
        # Check if there's an Australian profile for this resource type
        au_profile = self.config.au_profile_urls.get(resource_type)
        if not au_profile:
            logger.warning(f"No Australian profile defined for resource type {resource_type}")
            return True
            
        # Check if the resource conforms to the Australian profile
        # This would typically involve more complex validation against the profile
        # For simplicity, we just check if required Australian fields are present
        
        if resource_type == "Patient":
            return self._validate_au_patient(resource.data)
        elif resource_type == "Immunization":
            return self._validate_au_immunization(resource.data)
            
        return True
        
    def _validate_au_patient(self, data):
        """Validate Australian Patient resource."""
        # Check for required fields
        required_fields = ['name']
        for field in required_fields:
            if field not in data or not data[field]:
                logger.warning(f"Australian Patient resource missing required field: {field}")
                
                if self.config.validation_level == "strict":
                    raise FHIRValidationError(f"Australian Patient resource must have a {field}")
                    
                return False
                
        # Check for IHI or Medicare identifier
        has_au_identifier = False
        
        for identifier in data.get('identifier', []):
            system = identifier.get('system', '')
            if system == self.config.ihi_identifier_system or system == self.config.medicare_identifier_system:
                has_au_identifier = True
                break
                
        if not has_au_identifier:
            logger.warning("Australian Patient resource should have an IHI or Medicare identifier")
            
            if self.config.validation_level == "strict":
                raise FHIRValidationError("Australian Patient resource should have an IHI or Medicare identifier")
                
            return False
                
        return True
        
    def _validate_au_immunization(self, data):
        """Validate Australian Immunization resource."""
        # Check for required fields
        required_fields = ['status', 'vaccineCode', 'patient', 'occurrenceDateTime']
        for field in required_fields:
            if field not in data or not data[field]:
                logger.warning(f"Australian Immunization resource missing required field: {field}")
                
                if self.config.validation_level == "strict":
                    raise FHIRValidationError(f"Australian Immunization resource must have a {field}")
                    
                return False
                
        return True
