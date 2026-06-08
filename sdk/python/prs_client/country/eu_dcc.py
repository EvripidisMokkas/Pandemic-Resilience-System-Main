"""
EU Digital COVID Certificate specific client for the Pandemic Resilience System SDK.

This module provides functionality for handling EU Digital COVID Certificate (DCC)
vaccination records and integrating with EU Gateway and data formats.
"""

import json
import logging
import re
import base64
from typing import Dict, List, Optional, Union, Any
from datetime import datetime, date

from ..exceptions import PRSValidationError, PRSApiError

logger = logging.getLogger("prs_client.country.eu_dcc")

class EUDCCClient:
    """
    Client for handling EU Digital COVID Certificate formats and APIs.
    
    This client provides methods for parsing, validating, and converting
    EU DCC vaccination records to and from FHIR format, as well as integrating
    with the EU Gateway.
    """
    
    # UVCI (Unique Vaccination Certificate Identifier) regex pattern
    UVCI_PATTERN = re.compile(r'^URN:UVCI:([A-Z0-9]{1}[A-Z0-9\-/:]{1,30})$')
    
    def __init__(self, parent_client):
        """
        Initialize the EU DCC client.
        
        Args:
            parent_client: The parent PRSClient instance
        """
        self.client = parent_client
        
    def validate_uvci(self, uvci: str) -> bool:
        """
        Validate a UVCI (Unique Vaccination Certificate Identifier).
        
        Args:
            uvci: UVCI to validate
            
        Returns:
            True if the UVCI is valid
            
        Raises:
            PRSValidationError: If the UVCI is invalid
        """
        if not isinstance(uvci, str):
            raise PRSValidationError("UVCI must be a string")
            
        # Check format using regex
        if not self.UVCI_PATTERN.match(uvci):
            raise PRSValidationError(
                "UVCI must match the pattern URN:UVCI:<identifier>, "
                "where identifier is 1-30 alphanumeric characters with optional -/:"
            )
            
        return True
        
    def parse_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse an EU DCC vaccination record.
        
        Args:
            data: EU DCC vaccination record data
            
        Returns:
            Dict containing normalized vaccination record data
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be parsed
        """
        if not isinstance(data, dict):
            raise PRSValidationError("EU DCC record must be a dictionary")
            
        # Check for the expected structure of an EU DCC
        if "ver" not in data or "nam" not in data or "v" not in data:
            raise PRSValidationError("Invalid EU DCC structure")
            
        # Extract vaccination data
        if not isinstance(data["v"], list) or len(data["v"]) == 0:
            raise PRSValidationError("EU DCC missing vaccination entries")
            
        # Get the first vaccination entry
        v = data["v"][0]
        
        # Check for required fields in EU DCC format
        required_fields = ["tg", "vp", "mp", "dt"]
        missing_fields = [field for field in required_fields if field not in v]
        
        if missing_fields:
            raise PRSValidationError(
                f"Missing required fields in EU DCC vaccination entry: {', '.join(missing_fields)}"
            )
            
        # Map disease, vaccine product, and manufacturer codes to human-readable names
        disease = self._get_disease_name(v.get("tg", ""))
        vaccine_product = self._get_vaccine_product_name(v.get("mp", ""))
        vaccine_type = self._get_vaccine_type_name(v.get("vp", ""))
        manufacturer = self._get_manufacturer_name(v.get("ma", ""))
        
        # Convert to normalized format
        record = {
            "vaccine_name": vaccine_product or vaccine_type,
            "date_administered": self._parse_eu_date(v["dt"])
        }
        
        # Add UVCI if present
        if "ci" in v:
            uvci = v["ci"]
            try:
                self.validate_uvci(uvci)
                record["uvci"] = uvci
            except PRSValidationError:
                # If UVCI is invalid, still keep it but don't validate
                record["uvci"] = uvci
            
        # Add optional fields if present
        if "dn" in v and "sd" in v:
            try:
                dose_number = int(v["dn"])
                series_doses = int(v["sd"])
                record["dose_number"] = dose_number
                record["series_doses"] = series_doses
            except (ValueError, TypeError):
                pass
            
        if "co" in v:
            record["country"] = v["co"]
            
        if "is" in v:
            record["issuer"] = v["is"]
            
        # Add specific fields
        if disease:
            record["disease"] = disease
            
        if manufacturer:
            record["manufacturer"] = manufacturer
            
        # Add patient name from 'nam' field
        if isinstance(data.get("nam"), dict):
            nam = data["nam"]
            name_parts = []
            
            if "fn" in nam:
                record["last_name"] = nam["fn"]
                name_parts.append(nam["fn"])
                
            if "gn" in nam:
                record["first_name"] = nam["gn"]
                name_parts.append(nam["gn"])
                
            if name_parts:
                record["patient_name"] = " ".join(name_parts)
                
        # Add date of birth if present
        if "dob" in data:
            record["date_of_birth"] = self._parse_eu_date(data["dob"])
            
        return record
        
    def to_eu_dcc_format(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a normalized vaccination record to EU DCC format.
        
        Args:
            record: Normalized vaccination record data
            
        Returns:
            Dict containing EU DCC-formatted vaccination record
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be converted
        """
        if not isinstance(record, dict):
            raise PRSValidationError("Vaccination record must be a dictionary")
            
        # Check for required fields
        required_fields = ["vaccine_name", "date_administered"]
        missing_fields = [field for field in required_fields if field not in record]
        
        if missing_fields:
            raise PRSValidationError(
                f"Missing required fields in vaccination record: {', '.join(missing_fields)}"
            )
            
        # Map vaccine name to EU DCC codes
        vaccine_data = self._get_vaccine_data(record["vaccine_name"])
        
        # Create the EU DCC structure
        dcc = {
            "ver": "1.3.0",
            "v": [
                {
                    "tg": vaccine_data.get("disease_code", "840539006"),  # Default to COVID-19
                    "vp": vaccine_data.get("vaccine_type_code", "1119349007"),  # Default to COVID-19 vaccine
                    "mp": vaccine_data.get("product_code", "EU/1/20/1528"),  # Default to Comirnaty
                    "ma": vaccine_data.get("manufacturer_code", "ORG-100030215"),  # Default to Pfizer/BioNTech
                    "dt": record["date_administered"]
                }
            ]
        }
        
        # Add patient name if present
        if "last_name" in record or "first_name" in record:
            dcc["nam"] = {}
            
            if "last_name" in record:
                dcc["nam"]["fn"] = record["last_name"]
                
            if "first_name" in record:
                dcc["nam"]["gn"] = record["first_name"]
                
        # Add date of birth if present
        if "date_of_birth" in record:
            dcc["dob"] = record["date_of_birth"]
            
        # Add dose information if present
        v_entry = dcc["v"][0]
        
        if "dose_number" in record:
            v_entry["dn"] = str(record["dose_number"])
            
        if "series_doses" in record:
            v_entry["sd"] = str(record["series_doses"])
        elif "dose_number" in record:
            # If series_doses is not provided but dose_number is, assume a default series of doses
            v_entry["sd"] = "2"  # Default to 2 doses for most COVID-19 vaccines
            
        # Add country and issuer if present
        if "country" in record:
            v_entry["co"] = record["country"]
        else:
            v_entry["co"] = "EU"  # Default to EU
            
        if "issuer" in record:
            v_entry["is"] = record["issuer"]
            
        # Add UVCI if present
        if "uvci" in record:
            uvci = record["uvci"]
            try:
                self.validate_uvci(uvci)
                v_entry["ci"] = uvci
            except PRSValidationError:
                # If not a valid UVCI, create one
                v_entry["ci"] = f"URN:UVCI:{self._generate_uvci_identifier(record)}"
                
        return dcc
        
    def to_fhir(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert an EU DCC vaccination record to FHIR format.
        
        Args:
            record: EU DCC vaccination record data
            
        Returns:
            Dict containing FHIR Immunization resource
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be converted
        """
        # Parse the EU DCC record first to normalize it
        if "v" in record:
            normalized_record = self.parse_record(record)
        else:
            # Assume it's already normalized
            normalized_record = record
            
        # Use the parent client's FHIR converter
        fhir_record = self.client.fhir.converter.convert_record_to_immunization(normalized_record)
        
        # Add EU DCC-specific extensions and codes
        if "uvci" in normalized_record:
            # Add UVCI as an identifier
            if "identifier" not in fhir_record:
                fhir_record["identifier"] = []
                
            fhir_record["identifier"].append({
                "system": "https://ec.europa.eu/vaccination-proof/uvci",
                "value": normalized_record["uvci"]
            })
            
        # Add disease as a targetDisease extension
        if "disease" in normalized_record:
            if "extension" not in fhir_record:
                fhir_record["extension"] = []
                
            fhir_record["extension"].append({
                "url": "http://hl7.org/fhir/StructureDefinition/immunization-targetDisease",
                "valueCodeableConcept": {
                    "text": normalized_record["disease"]
                }
            })
            
        # Add country as a location reference
        if "country" in normalized_record:
            fhir_record["location"] = {
                "display": normalized_record["country"]
            }
            
        # Add protocol applied information
        if "dose_number" in normalized_record or "series_doses" in normalized_record:
            protocol_applied = {}
            
            if "dose_number" in normalized_record:
                protocol_applied["doseNumber"] = str(normalized_record["dose_number"])
                
            if "series_doses" in normalized_record:
                protocol_applied["seriesDoses"] = str(normalized_record["series_doses"])
                
            if protocol_applied:
                if "protocolApplied" not in fhir_record:
                    fhir_record["protocolApplied"] = []
                    
                fhir_record["protocolApplied"].append(protocol_applied)
                
        return fhir_record
        
    def from_fhir(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Immunization resource to EU DCC format.
        
        Args:
            resource: FHIR Immunization resource
            
        Returns:
            Dict containing EU DCC-formatted vaccination record
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        # Convert FHIR to normalized record
        normalized_record = self.client.fhir.converter.convert_immunization_to_record(resource)
        
        # Extract UVCI from FHIR identifier
        identifiers = resource.get("identifier", [])
        for identifier in identifiers:
            if identifier.get("system") == "https://ec.europa.eu/vaccination-proof/uvci":
                normalized_record["uvci"] = identifier.get("value")
                break
                
        # Extract disease from FHIR extension
        extensions = resource.get("extension", [])
        for extension in extensions:
            if extension.get("url") == "http://hl7.org/fhir/StructureDefinition/immunization-targetDisease":
                value = extension.get("valueCodeableConcept", {})
                normalized_record["disease"] = value.get("text")
                break
                
        # Extract country from FHIR location
        location = resource.get("location", {})
        if "display" in location:
            normalized_record["country"] = location["display"]
            
        # Extract protocol applied information
        protocol_applied = resource.get("protocolApplied", [])
        if protocol_applied and isinstance(protocol_applied, list) and len(protocol_applied) > 0:
            protocol = protocol_applied[0]
            
            if "doseNumber" in protocol:
                try:
                    normalized_record["dose_number"] = int(protocol["doseNumber"])
                except (ValueError, TypeError):
                    normalized_record["dose_number"] = protocol["doseNumber"]
                    
            if "seriesDoses" in protocol:
                try:
                    normalized_record["series_doses"] = int(protocol["seriesDoses"])
                except (ValueError, TypeError):
                    normalized_record["series_doses"] = protocol["seriesDoses"]
        
        # Convert normalized record to EU DCC format
        return self.to_eu_dcc_format(normalized_record)
        
    def verify_dcc(self, qr_data: str) -> Dict[str, Any]:
        """
        Verify an EU Digital COVID Certificate from QR code data.
        
        Args:
            qr_data: QR code data
            
        Returns:
            Dict containing verification results
            
        Raises:
            PRSValidationError: If the DCC is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        data = {"qr_data": qr_data}
        return self.client._post("/api/eu-dcc/verify", data=data)
        
    def get_trusted_issuers(self) -> List[Dict[str, Any]]:
        """
        Get the list of trusted issuers from the EU Gateway.
        
        Returns:
            List of trusted issuers
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get("/api/eu-dcc/trusted-issuers")
        
    def _parse_eu_date(self, date_str: str) -> str:
        """
        Parse an EU date string to ISO format.
        
        Args:
            date_str: EU date string
            
        Returns:
            ISO formatted date string
            
        Raises:
            PRSValidationError: If the date is invalid
        """
        # EU DCC dates can be in various formats, try to handle common ones
        formats = [
            "%Y-%m-%d",  # ISO format
            "%d/%m/%Y",  # European format
            "%d-%m-%Y",  # European format with dashes
            "%Y-%m-%dT%H:%M:%S",  # ISO with time
            "%Y-%m-%dT%H:%M:%S.%fZ",  # ISO with time and microseconds
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(date_str, fmt)
                
                # If there's no time component in the original string, return date only
                if "T" not in date_str and ":" not in date_str:
                    return dt.date().isoformat()
                else:
                    # Return with time component
                    return dt.isoformat()
            except ValueError:
                continue
                
        # If no format matched, raise an error
        raise PRSValidationError(f"Invalid date format: {date_str}")
        
    def _get_disease_name(self, disease_code: str) -> str:
        """
        Get disease name from EU DCC disease code.
        
        Args:
            disease_code: EU DCC disease code
            
        Returns:
            Human-readable disease name
        """
        diseases = {
            "840539006": "COVID-19"
        }
        return diseases.get(disease_code, "Unknown Disease")
        
    def _get_vaccine_type_name(self, vaccine_type_code: str) -> str:
        """
        Get vaccine type name from EU DCC vaccine type code.
        
        Args:
            vaccine_type_code: EU DCC vaccine type code
            
        Returns:
            Human-readable vaccine type name
        """
        vaccine_types = {
            "1119349007": "COVID-19 vaccine",
            "J07BX03": "COVID-19 vaccine"
        }
        return vaccine_types.get(vaccine_type_code, "Unknown Vaccine Type")
        
    def _get_vaccine_product_name(self, product_code: str) -> str:
        """
        Get vaccine product name from EU DCC product code.
        
        Args:
            product_code: EU DCC product code
            
        Returns:
            Human-readable vaccine product name
        """
        products = {
            "EU/1/20/1528": "Comirnaty (Pfizer/BioNTech)",
            "EU/1/20/1507": "Spikevax (Moderna)",
            "EU/1/21/1529": "Vaxzevria (AstraZeneca)",
            "EU/1/20/1525": "Janssen COVID-19 Vaccine",
            "Covishield": "Covishield (Serum Institute of India)",
            "NVX-CoV2373": "Novavax COVID-19 Vaccine",
            "CVnCoV": "CureVac COVID-19 Vaccine",
            "Sputnik-V": "Sputnik V (Gamaleya)",
            "Convidecia": "Convidecia (CanSino)",
            "CoronaVac": "CoronaVac (Sinovac)",
            "BBIBP-CorV": "BBIBP-CorV (Sinopharm)",
            "Covaxin": "Covaxin (Bharat Biotech)"
        }
        return products.get(product_code, "")
        
    def _get_manufacturer_name(self, manufacturer_code: str) -> str:
        """
        Get manufacturer name from EU DCC manufacturer code.
        
        Args:
            manufacturer_code: EU DCC manufacturer code
            
        Returns:
            Human-readable manufacturer name
        """
        manufacturers = {
            "ORG-100001699": "AstraZeneca",
            "ORG-100030215": "Pfizer/BioNTech",
            "ORG-100001417": "Janssen-Cilag (Johnson & Johnson)",
            "ORG-100031184": "Moderna",
            "ORG-100006270": "Serum Institute of India",
            "ORG-100013793": "Novavax",
            "ORG-100020693": "CureVac",
            "ORG-100024420": "Gamaleya Research Institute",
            "ORG-100032020": "CanSino Biologics",
            "ORG-100010771": "Sinovac",
            "ORG-100002261": "Sinopharm",
            "ORG-100009587": "Bharat Biotech"
        }
        return manufacturers.get(manufacturer_code, "Unknown Manufacturer")
        
    def _get_vaccine_data(self, vaccine_name: str) -> Dict[str, str]:
        """
        Get EU DCC codes for a vaccine name.
        
        Args:
            vaccine_name: Vaccine name
            
        Returns:
            Dict containing EU DCC codes
        """
        # Mapping of vaccine names to EU DCC codes
        vaccine_mapping = {
            "Comirnaty": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1528",
                "manufacturer_code": "ORG-100030215"
            },
            "Pfizer": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1528",
                "manufacturer_code": "ORG-100030215"
            },
            "BioNTech": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1528",
                "manufacturer_code": "ORG-100030215"
            },
            "Spikevax": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1507",
                "manufacturer_code": "ORG-100031184"
            },
            "Moderna": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1507",
                "manufacturer_code": "ORG-100031184"
            },
            "Vaxzevria": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/21/1529",
                "manufacturer_code": "ORG-100001699"
            },
            "AstraZeneca": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/21/1529",
                "manufacturer_code": "ORG-100001699"
            },
            "Janssen": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1525",
                "manufacturer_code": "ORG-100001417"
            },
            "Johnson & Johnson": {
                "disease_code": "840539006",
                "vaccine_type_code": "1119349007",
                "product_code": "EU/1/20/1525",
                "manufacturer_code": "ORG-100001417"
            }
        }
        
        # Check for exact matches
        if vaccine_name in vaccine_mapping:
            return vaccine_mapping[vaccine_name]
            
        # Check for partial matches
        for key, value in vaccine_mapping.items():
            if key.lower() in vaccine_name.lower():
                return value
                
        # Default to Comirnaty (most common)
        return vaccine_mapping["Comirnaty"]
        
    def _generate_uvci_identifier(self, record: Dict[str, Any]) -> str:
        """
        Generate a UVCI identifier for a vaccination record.
        
        Args:
            record: Vaccination record data
            
        Returns:
            UVCI identifier
        """
        # Use a combination of data to create a unique identifier
        components = []
        
        if "id" in record:
            components.append(str(record["id"]))
            
        if "user_id" in record:
            components.append(str(record["user_id"]))
            
        if "date_administered" in record:
            components.append(record["date_administered"].replace("-", "").replace(":", "").replace("T", ""))
            
        if "country" in record:
            components.append(record["country"])
            
        if not components:
            # If no components, use a random string
            import uuid
            components.append(str(uuid.uuid4()))
            
        # Join components and create a base64 string (limit to 30 chars)
        identifier = "-".join(components)
        identifier = identifier[:30]
        
        return identifier
