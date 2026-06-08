"""
US CDC specific client for the Pandemic Resilience System SDK.

This module provides functionality for handling US CDC vaccination records
and integrating with CDC APIs and data formats.
"""

import json
import logging
import re
from typing import Dict, List, Optional, Union, Any
from datetime import datetime, date

from ..exceptions import PRSValidationError, PRSApiError

logger = logging.getLogger("prs_client.country.us_cdc")

class USCDCClient:
    """
    Client for handling US CDC vaccination record formats and APIs.
    
    This client provides methods for parsing, validating, and converting
    US CDC vaccination records to and from FHIR format, as well as integrating
    with the CDC APIs.
    """
    
    # CVX code regex pattern
    CVX_CODE_PATTERN = re.compile(r'^\d{1,3}$')
    
    def __init__(self, parent_client):
        """
        Initialize the US CDC client.
        
        Args:
            parent_client: The parent PRSClient instance
        """
        self.client = parent_client
        
    def validate_cvx_code(self, cvx_code: str) -> bool:
        """
        Validate a CVX code (CDC vaccine administered code).
        
        Args:
            cvx_code: CVX code to validate
            
        Returns:
            True if the CVX code is valid
            
        Raises:
            PRSValidationError: If the CVX code is invalid
        """
        if not isinstance(cvx_code, str):
            raise PRSValidationError("CVX code must be a string")
            
        # Check format (numeric code)
        if not self.CVX_CODE_PATTERN.match(cvx_code):
            raise PRSValidationError("CVX code must be a numeric string")
            
        # TODO: Validate against the official CVX code list
        # For now, we just validate the format
        
        return True
        
    def parse_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse a US CDC vaccination record.
        
        Args:
            data: US CDC vaccination record data
            
        Returns:
            Dict containing normalized vaccination record data
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be parsed
        """
        if not isinstance(data, dict):
            raise PRSValidationError("US CDC record must be a dictionary")
            
        # Check for required fields in US CDC format
        required_fields = ["vaccineType", "administrationDate"]
        missing_fields = [field for field in required_fields if field not in data]
        
        if missing_fields:
            raise PRSValidationError(
                f"Missing required fields in US CDC record: {', '.join(missing_fields)}"
            )
            
        # Convert to normalized format
        record = {
            "vaccine_name": data["vaccineType"],
            "date_administered": self._parse_cdc_date(data["administrationDate"])
        }
        
        # Add CVX code if present
        if "cvxCode" in data:
            cvx_code = data["cvxCode"]
            # Validate CVX code
            self.validate_cvx_code(cvx_code)
            record["cvx_code"] = cvx_code
            
        # Add optional fields if present
        if "doseNumber" in data:
            record["dose_number"] = int(data["doseNumber"])
            
        if "lotNumber" in data:
            record["lot_number"] = data["lotNumber"]
            
        if "administrationSite" in data:
            record["site"] = data["administrationSite"]
            
        if "administeredBy" in data:
            record["administered_by"] = data["administeredBy"]
            
        if "notes" in data:
            record["notes"] = data["notes"]
            
        if "manufacturer" in data:
            record["manufacturer"] = data["manufacturer"]
            
        if "expirationDate" in data:
            record["expiration_date"] = self._parse_cdc_date(data["expirationDate"])
            
        # Add additional US CDC-specific fields
        if "mvxCode" in data:
            record["mvx_code"] = data["mvxCode"]
            
        if "administeredAtLocation" in data:
            record["administered_at_location"] = data["administeredAtLocation"]
            
        if "completionStatus" in data:
            record["completion_status"] = data["completionStatus"]
            
        if "patientId" in data:
            record["patient_id"] = data["patientId"]
            
        return record
        
    def to_cdc_format(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a normalized vaccination record to US CDC format.
        
        Args:
            record: Normalized vaccination record data
            
        Returns:
            Dict containing US CDC-formatted vaccination record
            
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
            
        # Convert to US CDC format
        cdc_record = {
            "vaccineType": record["vaccine_name"],
            "administrationDate": record["date_administered"]
        }
        
        # Add CVX code if present
        if "cvx_code" in record:
            cvx_code = record["cvx_code"]
            # Validate CVX code
            self.validate_cvx_code(cvx_code)
            cdc_record["cvxCode"] = cvx_code
            
        # Add optional fields if present
        if "dose_number" in record:
            cdc_record["doseNumber"] = str(record["dose_number"])
            
        if "lot_number" in record:
            cdc_record["lotNumber"] = record["lot_number"]
            
        if "site" in record:
            cdc_record["administrationSite"] = record["site"]
            
        if "administered_by" in record:
            cdc_record["administeredBy"] = record["administered_by"]
            
        if "notes" in record:
            cdc_record["notes"] = record["notes"]
            
        if "manufacturer" in record:
            cdc_record["manufacturer"] = record["manufacturer"]
            
        if "expiration_date" in record:
            cdc_record["expirationDate"] = record["expiration_date"]
            
        # Add US CDC-specific fields if present
        if "mvx_code" in record:
            cdc_record["mvxCode"] = record["mvx_code"]
            
        if "administered_at_location" in record:
            cdc_record["administeredAtLocation"] = record["administered_at_location"]
            
        if "completion_status" in record:
            cdc_record["completionStatus"] = record["completion_status"]
            
        if "patient_id" in record:
            cdc_record["patientId"] = record["patient_id"]
            
        return cdc_record
        
    def to_fhir(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a US CDC vaccination record to FHIR format.
        
        Args:
            record: US CDC vaccination record data
            
        Returns:
            Dict containing FHIR Immunization resource
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be converted
        """
        # Parse the US CDC record first to normalize it
        if "vaccineType" in record:
            normalized_record = self.parse_record(record)
        else:
            # Assume it's already normalized
            normalized_record = record
            
        # Use the parent client's FHIR converter
        fhir_record = self.client.fhir.converter.convert_record_to_immunization(normalized_record)
        
        # Add US CDC-specific extensions and codes
        if "cvx_code" in normalized_record:
            # Add CVX code as a coding
            vaccineCode = fhir_record.get("vaccineCode", {})
            if "coding" not in vaccineCode:
                vaccineCode["coding"] = []
                
            vaccineCode["coding"].append({
                "system": "http://hl7.org/fhir/sid/cvx",
                "code": normalized_record["cvx_code"]
            })
            
            fhir_record["vaccineCode"] = vaccineCode
            
        if "mvx_code" in normalized_record:
            # Add MVX code as an extension
            if "extension" not in fhir_record:
                fhir_record["extension"] = []
                
            fhir_record["extension"].append({
                "url": "http://hl7.org/fhir/StructureDefinition/immunization-manufacturer-code",
                "valueCodeableConcept": {
                    "coding": [
                        {
                            "system": "http://hl7.org/fhir/sid/mvx",
                            "code": normalized_record["mvx_code"]
                        }
                    ]
                }
            })
            
        return fhir_record
        
    def from_fhir(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Immunization resource to US CDC format.
        
        Args:
            resource: FHIR Immunization resource
            
        Returns:
            Dict containing US CDC-formatted vaccination record
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        # Convert FHIR to normalized record
        normalized_record = self.client.fhir.converter.convert_immunization_to_record(resource)
        
        # Extract CVX code from FHIR coding
        vaccineCode = resource.get("vaccineCode", {})
        if "coding" in vaccineCode:
            for coding in vaccineCode["coding"]:
                if coding.get("system") == "http://hl7.org/fhir/sid/cvx":
                    normalized_record["cvx_code"] = coding.get("code")
                    break
                    
        # Extract MVX code from FHIR extension
        extensions = resource.get("extension", [])
        for extension in extensions:
            if extension.get("url") == "http://hl7.org/fhir/StructureDefinition/immunization-manufacturer-code":
                value = extension.get("valueCodeableConcept", {})
                if "coding" in value:
                    for coding in value["coding"]:
                        if coding.get("system") == "http://hl7.org/fhir/sid/mvx":
                            normalized_record["mvx_code"] = coding.get("code")
                            break
        
        # Convert normalized record to US CDC format
        return self.to_cdc_format(normalized_record)
        
    def get_cvx_codes(self) -> List[Dict[str, Any]]:
        """
        Get the list of CVX codes from the CDC.
        
        Returns:
            List of CVX codes
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get("/api/us-cdc/cvx-codes")
        
    def get_mvx_codes(self) -> List[Dict[str, Any]]:
        """
        Get the list of MVX codes (manufacturers) from the CDC.
        
        Returns:
            List of MVX codes
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        return self.client._get("/api/us-cdc/mvx-codes")
        
    def _parse_cdc_date(self, date_str: str) -> str:
        """
        Parse a US CDC date string to ISO format.
        
        Args:
            date_str: US CDC date string
            
        Returns:
            ISO formatted date string
            
        Raises:
            PRSValidationError: If the date is invalid
        """
        # US CDC dates can be in various formats, try to handle common ones
        formats = [
            "%Y-%m-%d",  # ISO format
            "%m/%d/%Y",  # US format
            "%m-%d-%Y",  # US format with dashes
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
        
    def search_vaccines(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for US CDC vaccine products.
        
        Args:
            query: Search query
            
        Returns:
            List of vaccine products
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        params = {"query": query}
        return self.client._get("/api/us-cdc/vaccines", params=params)
        
    def verify_vci(self, qr_data: str) -> Dict[str, Any]:
        """
        Verify a VCI (Vaccination Credential Initiative) SMART Health Card.
        
        Args:
            qr_data: QR code data
            
        Returns:
            Dict containing verification results
            
        Raises:
            PRSValidationError: If the SMART Health Card is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        data = {"qr_data": qr_data}
        return self.client._post("/api/us-cdc/verify-vci", data=data)
