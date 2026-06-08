"""
EU Digital COVID Certificate Integration Module
--------------------------------------------
Specialized module for EU Digital COVID Certificate (DCC) integration, handling:
- Conversion between EU DCC and FHIR formats
- EU DCC validation
- QR code parsing for EU DCC
- Support for all EU member states
"""

import json
import logging
import base64
import re
import zlib
from datetime import datetime
from typing import Dict, List, Any, Optional, Union

from .core import (
    FHIRConfig, FHIRResource, FHIRParser, FHIRExporter,
    FHIRValidator, FHIRIntegrationError, FHIRParsingError
)

# Setup logging
logger = logging.getLogger(__name__)

class EUDCCIntegrationError(FHIRIntegrationError):
    """Exception raised for EU DCC integration errors."""
    pass

class EUDCCConfig(FHIRConfig):
    """Configuration for EU Digital COVID Certificate integration."""
    
    def __init__(self, version=FHIRConfig.R4, base_url=None, auth_token=None):
        """
        Initialize EU DCC configuration.
        
        Args:
            version (str): FHIR version to use
            base_url (str, optional): Base URL for EU DCC gateway
            auth_token (str, optional): Authentication token for EU DCC gateway
        """
        super().__init__(version, base_url, auth_token)
        self.country_format = "EU"
        
        # EU DCC-specific settings
        self.dcc_schema_version = "1.3.0"
        self.dcc_schema_url = "https://raw.githubusercontent.com/ehn-dcc-development/ehn-dcc-schema/release/1.3.0/DCC.combined-schema.json"
        
        # EU vaccination product and manufacturer codes
        self.vaccine_products = {
            "EU/1/20/1528": "Comirnaty (Pfizer/BioNTech)",
            "EU/1/20/1507": "COVID-19 Vaccine Moderna",
            "EU/1/21/1529": "Vaxzevria (AstraZeneca)",
            "EU/1/20/1525": "COVID-19 Vaccine Janssen",
            "Covishield": "Covishield (SII)",
            "CVnCoV": "CVnCoV (CureVac)",
            "Sputnik-V": "Sputnik V",
            "Convidecia": "Convidecia",
            "EpiVacCorona": "EpiVacCorona",
            "BBIBP-CorV": "BBIBP-CorV",
            "Inactivated-SARS-CoV-2-Vero-Cell": "Inactivated SARS-CoV-2 (Vero Cell)",
            "CoronaVac": "CoronaVac",
            "Covaxin": "Covaxin (Bharat Biotech)",
        }
        
        self.vaccine_manufacturers = {
            "ORG-100001699": "AstraZeneca AB",
            "ORG-100030215": "Biontech Manufacturing GmbH",
            "ORG-100001417": "Janssen-Cilag International",
            "ORG-100031184": "Moderna Biotech Spain S.L.",
            "ORG-100006270": "Curevac AG",
            "ORG-100013793": "CanSino Biologics",
            "ORG-100020693": "China Sinopharm International Corp.",
            "ORG-100010771": "Sinopharm Weiqida Europe Pharmaceutical s.r.o.",
            "ORG-100024420": "Sinopharm Zhijun (Shenzhen) Pharmaceutical Co. Ltd.",
            "ORG-100032020": "Novavax CZ AS",
            "Gamaleya-Research-Institute": "Gamaleya Research Institute",
            "Vector-Institute": "Vector Institute",
            "Sinovac-Biotech": "Sinovac Biotech",
            "Bharat-Biotech": "Bharat Biotech",
            "ORG-100007893": "Serum Institute of India",
            "ORG-100023050": "Covid-19 Prevent",
        }
        
        # EU country codes
        self.eu_country_codes = {
            "AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "HR": "Croatia", 
            "CY": "Cyprus", "CZ": "Czech Republic", "DK": "Denmark", "EE": "Estonia", 
            "FI": "Finland", "FR": "France", "DE": "Germany", "GR": "Greece", 
            "HU": "Hungary", "IE": "Ireland", "IT": "Italy", "LV": "Latvia", 
            "LT": "Lithuania", "LU": "Luxembourg", "MT": "Malta", "NL": "Netherlands", 
            "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SK": "Slovakia", 
            "SI": "Slovenia", "ES": "Spain", "SE": "Sweden"
        }

class EUDCCParser:
    """Parser for EU Digital COVID Certificate."""
    
    def __init__(self, config=None):
        """
        Initialize EU DCC parser.
        
        Args:
            config (EUDCCConfig, optional): Parser configuration
        """
        self.config = config or EUDCCConfig()
        self.fhir_parser = FHIRParser(self.config)
        
    def parse_qr_code(self, qr_code_data):
        """
        Parse EU DCC QR code data.
        
        Args:
            qr_code_data (str): QR code data string starting with 'HC1:'
            
        Returns:
            dict: Parsed EU DCC data
            
        Raises:
            EUDCCIntegrationError: If parsing fails
        """
        try:
            # Check if this is an EU DCC QR code
            if not qr_code_data.startswith('HC1:'):
                raise EUDCCIntegrationError("Not a valid EU Digital COVID Certificate QR code")
                
            # Remove the prefix
            data = qr_code_data[4:]
            
            # Base45 decode
            try:
                import base45
                decoded = base45.b45decode(data)
            except ImportError:
                # Simple base45 decoding if library is not available
                decoded = self._base45_decode(data)
                
            # Decompress with zlib
            try:
                decompressed = zlib.decompress(decoded)
            except Exception as e:
                raise EUDCCIntegrationError(f"Failed to decompress EU DCC data: {str(e)}")
                
            # Handle COSE structure
            # In a real implementation, this would properly parse and verify the COSE signature
            # For simplicity, we assume the payload is at a fixed position
            if decompressed[0] == 0xD2:  # COSE Sign1 tag
                # Extract the payload - this is a simplified approach
                # A real implementation would properly parse the CBOR structure
                cbor_data = decompressed
                
                # Use a library like cbor2 to properly decode
                try:
                    import cbor2
                    cose = cbor2.loads(cbor_data)
                    payload = cose[2]  # Payload is typically in position 2
                    decoded_json = cbor2.loads(payload)
                except ImportError:
                    # Fallback to a very simplified extraction (not recommended for production)
                    # This assumes a specific COSE structure and is only for demonstration
                    logger.warning("CBOR library not available, using simplified extraction")
                    # Find the payload by looking for a CBOR map that contains typical EU DCC fields
                    try:
                        import re
                        json_regex = rb'{"ver":.*?"nam":.*?"dob":.*?}'
                        match = re.search(json_regex, decompressed)
                        if match:
                            decoded_json = json.loads(match.group(0))
                        else:
                            raise EUDCCIntegrationError("Failed to extract EU DCC payload")
                    except Exception as e:
                        raise EUDCCIntegrationError(f"Failed to extract EU DCC payload: {str(e)}")
            else:
                raise EUDCCIntegrationError("Unexpected COSE format in EU DCC")
                
            return decoded_json
                
        except Exception as e:
            if not isinstance(e, EUDCCIntegrationError):
                e = EUDCCIntegrationError(f"Failed to parse EU DCC QR code: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _base45_decode(self, data):
        """
        Simple Base45 decoder implementation.
        
        Args:
            data (str): Base45 encoded data
            
        Returns:
            bytes: Decoded data
        """
        charset = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
        decoded = []
        i = 0
        
        while i < len(data):
            if i + 1 < len(data):
                x = charset.index(data[i])
                y = charset.index(data[i + 1])
                decoded.append(x + y * 45)
                i += 2
            else:
                x = charset.index(data[i])
                decoded.append(x)
                i += 1
                
        return bytes(decoded)
        
    def parse_dcc_json(self, dcc_json):
        """
        Parse EU DCC JSON data.
        
        Args:
            dcc_json (str or dict): EU DCC JSON data
            
        Returns:
            dict: Standardized vaccination record
            
        Raises:
            EUDCCIntegrationError: If parsing fails
        """
        try:
            # Convert string to dict if needed
            if isinstance(dcc_json, str):
                dcc_data = json.loads(dcc_json)
            else:
                dcc_data = dcc_json
                
            # Validate DCC data
            self._validate_dcc_data(dcc_data)
            
            # Extract personal information
            person_info = self._extract_person_info(dcc_data)
            
            # Extract vaccination records
            if 'v' in dcc_data.get('hcert', {}).get('1', {}):
                vaccinations = self._extract_vaccination_records(dcc_data, person_info)
            else:
                # Handle test results and recovery statements if needed
                vaccinations = []
                
            return vaccinations
                
        except Exception as e:
            if not isinstance(e, EUDCCIntegrationError):
                e = EUDCCIntegrationError(f"Failed to parse EU DCC JSON: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _validate_dcc_data(self, dcc_data):
        """
        Validate EU DCC data structure.
        
        Args:
            dcc_data (dict): EU DCC data
            
        Raises:
            EUDCCIntegrationError: If validation fails
        """
        # Check for required fields
        if not dcc_data.get('ver'):
            raise EUDCCIntegrationError("Missing required field 'ver' in EU DCC")
            
        if not dcc_data.get('hcert', {}).get('1'):
            raise EUDCCIntegrationError("Missing required health certificate data in EU DCC")
            
        # Check if it's a vaccination, test, or recovery certificate
        hcert_data = dcc_data.get('hcert', {}).get('1', {})
        if not any(k in hcert_data for k in ['v', 't', 'r']):
            raise EUDCCIntegrationError("EU DCC must contain vaccination, test, or recovery data")
            
        # Validate person information
        if not hcert_data.get('nam'):
            raise EUDCCIntegrationError("Missing required person name in EU DCC")
            
        if not hcert_data.get('dob'):
            raise EUDCCIntegrationError("Missing required date of birth in EU DCC")
            
    def _extract_person_info(self, dcc_data):
        """
        Extract person information from EU DCC.
        
        Args:
            dcc_data (dict): EU DCC data
            
        Returns:
            dict: Person information
        """
        hcert_data = dcc_data.get('hcert', {}).get('1', {})
        nam = hcert_data.get('nam', {})
        
        person_info = {
            'family_name': nam.get('fn', ''),
            'standardized_family_name': nam.get('fnt', ''),
            'given_name': nam.get('gn', ''),
            'standardized_given_name': nam.get('gnt', ''),
            'birth_date': hcert_data.get('dob', ''),
            'source': 'EU Digital COVID Certificate'
        }
        
        return person_info
        
    def _extract_vaccination_records(self, dcc_data, person_info):
        """
        Extract vaccination records from EU DCC.
        
        Args:
            dcc_data (dict): EU DCC data
            person_info (dict): Person information
            
        Returns:
            List[dict]: List of vaccination records
        """
        hcert_data = dcc_data.get('hcert', {}).get('1', {})
        vaccinations = []
        
        for v_entry in hcert_data.get('v', []):
            vaccination = {
                'source': 'EU Digital COVID Certificate',
                'source_type': 'EU DCC',
            }
            
            # Add person info
            vaccination.update(person_info)
            
            # Add vaccination info
            vaccination.update({
                'disease': self._get_disease_name(v_entry.get('tg', '')),
                'vaccine_type': self._get_vaccine_type(v_entry.get('vp', '')),
                'vaccine_code': v_entry.get('mp', ''),
                'vaccine_name': self.config.vaccine_products.get(v_entry.get('mp', ''), 'Unknown Vaccine'),
                'manufacturer': self.config.vaccine_manufacturers.get(v_entry.get('ma', ''), 'Unknown Manufacturer'),
                'dose_number': v_entry.get('dn', 1),
                'total_doses': v_entry.get('sd', 2),
                'date_administered': v_entry.get('dt', ''),
                'country': self.config.eu_country_codes.get(v_entry.get('co', ''), v_entry.get('co', '')),
                'issuer': v_entry.get('is', ''),
                'certificate_id': v_entry.get('ci', '')
            })
            
            vaccinations.append(vaccination)
            
        return vaccinations
        
    def _get_disease_name(self, disease_code):
        """Get disease name from code."""
        disease_map = {
            "840539006": "COVID-19"
        }
        return disease_map.get(disease_code, "Unknown Disease")
        
    def _get_vaccine_type(self, vaccine_type_code):
        """Get vaccine type from code."""
        vaccine_type_map = {
            "1119349007": "COVID-19 mRNA vaccine",
            "1119305005": "COVID-19 antigen vaccine",
            "J07BX03": "COVID-19 vaccine"
        }
        return vaccine_type_map.get(vaccine_type_code, "COVID-19 vaccine")
        
    def convert_to_fhir(self, dcc_data):
        """
        Convert EU DCC data to FHIR format.
        
        Args:
            dcc_data (dict): EU DCC data
            
        Returns:
            List[FHIRResource]: List of FHIR resources
            
        Raises:
            EUDCCIntegrationError: If conversion fails
        """
        try:
            # Parse DCC data to standardized format
            vaccinations = self.parse_dcc_json(dcc_data)
            
            # Create FHIR resources
            resources = []
            
            for vaccination in vaccinations:
                # Create Patient resource
                patient_data = {
                    "resourceType": "Patient",
                    "name": [
                        {
                            "family": vaccination.get('family_name', ''),
                            "given": [vaccination.get('given_name', '')]
                        }
                    ],
                    "birthDate": vaccination.get('birth_date', '')
                }
                patient = FHIRResource("Patient", patient_data)
                resources.append(patient)
                
                # Create Immunization resource
                immunization_data = {
                    "resourceType": "Immunization",
                    "status": "completed",
                    "vaccineCode": {
                        "coding": [
                            {
                                "system": "http://snomed.info/sct",
                                "code": "1119305005",
                                "display": vaccination.get('vaccine_name', '')
                            }
                        ],
                        "text": vaccination.get('vaccine_name', '')
                    },
                    "patient": {
                        "reference": "Patient/example"
                    },
                    "occurrenceDateTime": vaccination.get('date_administered', ''),
                    "manufacturer": {
                        "display": vaccination.get('manufacturer', '')
                    },
                    "protocolApplied": [
                        {
                            "doseNumberPositiveInt": vaccination.get('dose_number', 1),
                            "seriesDosesPositiveInt": vaccination.get('total_doses', 2)
                        }
                    ]
                }
                immunization = FHIRResource("Immunization", immunization_data)
                resources.append(immunization)
                
            return resources
                
        except Exception as e:
            if not isinstance(e, EUDCCIntegrationError):
                e = EUDCCIntegrationError(f"Failed to convert EU DCC to FHIR: {str(e)}")
            logger.error(str(e))
            raise e

class EUDCCExporter:
    """Exporter for EU Digital COVID Certificate."""
    
    def __init__(self, config=None):
        """
        Initialize EU DCC exporter.
        
        Args:
            config (EUDCCConfig, optional): Exporter configuration
        """
        self.config = config or EUDCCConfig()
        self.fhir_exporter = FHIRExporter(self.config)
        
    def convert_from_fhir(self, resources):
        """
        Convert FHIR resources to EU DCC format.
        
        Args:
            resources (List[FHIRResource]): List of FHIR resources
            
        Returns:
            dict: EU DCC data
            
        Raises:
            EUDCCIntegrationError: If conversion fails
        """
        try:
            # Extract patient and immunization resources
            patient = None
            immunizations = []
            
            for resource in resources:
                if resource.resource_type == "Patient":
                    patient = resource
                elif resource.resource_type == "Immunization":
                    immunizations.append(resource)
                    
            if not patient:
                raise EUDCCIntegrationError("Missing Patient resource for EU DCC conversion")
                
            if not immunizations:
                raise EUDCCIntegrationError("Missing Immunization resource for EU DCC conversion")
                
            # Create EU DCC structure
            dcc_data = {
                "ver": self.config.dcc_schema_version,
                "hcert": {
                    "1": self._create_hcert_data(patient, immunizations)
                }
            }
            
            return dcc_data
                
        except Exception as e:
            if not isinstance(e, EUDCCIntegrationError):
                e = EUDCCIntegrationError(f"Failed to convert FHIR to EU DCC: {str(e)}")
            logger.error(str(e))
            raise e
            
    def _create_hcert_data(self, patient, immunizations):
        """
        Create health certificate data for EU DCC.
        
        Args:
            patient (FHIRResource): Patient resource
            immunizations (List[FHIRResource]): Immunization resources
            
        Returns:
            dict: Health certificate data
        """
        # Extract patient information
        patient_data = patient.data
        name = patient_data.get('name', [{}])[0]
        
        nam = {
            "fn": name.get('family', ''),
            "fnt": self._standardize_name(name.get('family', '')),
            "gn": ' '.join(name.get('given', [])),
            "gnt": self._standardize_name(' '.join(name.get('given', [])))
        }
        
        dob = patient_data.get('birthDate', '')
        
        # Create vaccinations
        vaccinations = []
        
        for immunization in immunizations:
            imm_data = immunization.data
            
            # Extract vaccine information
            vaccine_code = imm_data.get('vaccineCode', {})
            vaccine_name = vaccine_code.get('text', '')
            
            # Find matching EU vaccine product
            mp = None
            for code, name in self.config.vaccine_products.items():
                if vaccine_name.lower() in name.lower():
                    mp = code
                    break
                    
            # Find matching EU manufacturer
            ma = None
            manufacturer = imm_data.get('manufacturer', {}).get('display', '')
            
            for code, name in self.config.vaccine_manufacturers.items():
                if manufacturer.lower() in name.lower():
                    ma = code
                    break
                    
            # Create vaccination entry
            vaccination = {
                "tg": "840539006",  # COVID-19
                "vp": "1119305005",  # COVID-19 antigen vaccine
                "mp": mp or "EU/1/20/1528",  # Default to Pfizer
                "ma": ma or "ORG-100030215",  # Default to BioNTech
                "dn": imm_data.get('protocolApplied', [{}])[0].get('doseNumberPositiveInt', 1),
                "sd": imm_data.get('protocolApplied', [{}])[0].get('seriesDosesPositiveInt', 2),
                "dt": imm_data.get('occurrenceDateTime', ''),
                "co": "EU",  # Default to EU
                "is": "Ministry of Health",
                "ci": f"URN:UVCI:{self._generate_uvci()}"
            }
            
            vaccinations.append(vaccination)
            
        # Create health certificate data
        hcert_data = {
            "nam": nam,
            "dob": dob,
            "v": vaccinations
        }
        
        return hcert_data
        
    def _standardize_name(self, name):
        """
        Standardize name according to EU DCC rules.
        
        Args:
            name (str): Name to standardize
            
        Returns:
            str: Standardized name
        """
        # Convert to uppercase
        name = name.upper()
        
        # Replace non-ASCII characters
        replacements = {
            'Ä': 'AE', 'Ö': 'OE', 'Ü': 'UE', 'ß': 'SS',
            'É': 'E', 'È': 'E', 'Ê': 'E', 'Ë': 'E',
            'Á': 'A', 'À': 'A', 'Â': 'A', 'Ã': 'A',
            'Í': 'I', 'Ì': 'I', 'Î': 'I', 'Ï': 'I',
            'Ó': 'O', 'Ò': 'O', 'Ô': 'O', 'Õ': 'O',
            'Ú': 'U', 'Ù': 'U', 'Û': 'U', 'Ü': 'U',
            'Ñ': 'N', 'Ç': 'C'
        }
        
        for char, replacement in replacements.items():
            name = name.replace(char, replacement)
            
        # Remove non-alphanumeric characters
        name = re.sub(r'[^A-Z0-9<]', '<', name)
        
        return name
        
    def _generate_uvci(self):
        """
        Generate a unique vaccination certificate identifier.
        
        Returns:
            str: UVCI
        """
        import uuid
        return str(uuid.uuid4()).upper()
