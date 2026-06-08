"""
NHS (UK) specific client for the Pandemic Resilience System SDK.

This module provides functionality for handling NHS vaccination records
and integrating with NHS Digital APIs and data formats.
"""

import json
import logging
import re
from typing import Dict, List, Optional, Union, Any
from datetime import datetime, date

from ..exceptions import PRSValidationError, PRSApiError

logger = logging.getLogger("prs_client.country.nhs")

class NHSClient:
    """
    Client for handling NHS-specific vaccination record formats and APIs.
    
    This client provides methods for parsing, validating, and converting
    NHS vaccination records to and from FHIR format, as well as integrating
    with the NHS Digital API.
    """
    
    # NHS Number regex pattern (10 digits)
    NHS_NUMBER_PATTERN = re.compile(r'^\d{10}$')
    
    def __init__(self, parent_client):
        """
        Initialize the NHS client.
        
        Args:
            parent_client: The parent PRSClient instance
        """
        self.client = parent_client
        
    def validate_nhs_number(self, nhs_number: str) -> bool:
        """
        Validate an NHS Number using the official check digit algorithm.
        
        Args:
            nhs_number: NHS Number to validate (10 digits)
            
        Returns:
            True if the NHS Number is valid
            
        Raises:
            PRSValidationError: If the NHS Number is invalid
        """
        if not isinstance(nhs_number, str):
            raise PRSValidationError("NHS Number must be a string")
            
        # Check format (10 digits)
        if not self.NHS_NUMBER_PATTERN.match(nhs_number):
            raise PRSValidationError("NHS Number must be a 10-digit string")
            
        # Validate using the check digit algorithm
        try:
            # Calculate the check digit
            check_digit = int(nhs_number[9])
            weights = [10, 9, 8, 7, 6, 5, 4, 3, 2]
            total = sum(int(nhs_number[i]) * weights[i] for i in range(9))
            check_value = 11 - (total % 11)
            
            if check_value == 11:
                check_value = 0
                
            if check_digit != check_value:
                raise PRSValidationError(f"Invalid NHS Number checksum: {nhs_number}")
                
            return True
        except (ValueError, IndexError) as e:
            raise PRSValidationError(f"Invalid NHS Number format: {nhs_number}") from e
            
    def parse_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse an NHS vaccination record.
        
        Args:
            data: NHS vaccination record data
            
        Returns:
            Dict containing normalized vaccination record data
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be parsed
        """
        if not isinstance(data, dict):
            raise PRSValidationError("NHS record must be a dictionary")
            
        # Check for required fields in NHS format
        required_fields = ["nhsNumber", "vaccineName", "vaccinationDate"]
        missing_fields = [field for field in required_fields if field not in data]
        
        if missing_fields:
            raise PRSValidationError(
                f"Missing required fields in NHS record: {', '.join(missing_fields)}"
            )
            
        # Validate NHS Number
        self.validate_nhs_number(data["nhsNumber"])
        
        # Convert to normalized format
        record = {
            "nhs_number": data["nhsNumber"],
            "vaccine_name": data["vaccineName"],
            "date_administered": self._parse_nhs_date(data["vaccinationDate"])
        }
        
        # Add optional fields if present
        if "doseNumber" in data:
            record["dose_number"] = int(data["doseNumber"])
            
        if "batchNumber" in data:
            record["lot_number"] = data["batchNumber"]
            
        if "vaccinationSite" in data:
            record["site"] = data["vaccinationSite"]
            
        if "administeredBy" in data:
            record["administered_by"] = data["administeredBy"]
            
        if "notes" in data:
            record["notes"] = data["notes"]
            
        if "manufacturer" in data:
            record["manufacturer"] = data["manufacturer"]
            
        if "expiryDate" in data:
            record["expiration_date"] = self._parse_nhs_date(data["expiryDate"])
            
        # Add additional NHS-specific fields
        if "nhsProductCode" in data:
            record["nhs_product_code"] = data["nhsProductCode"]
            
        if "snomedCode" in data:
            record["snomed_code"] = data["snomedCode"]
            
        if "organisationCode" in data:
            record["organisation_code"] = data["organisationCode"]
            
        return record
        
    def to_nhs_format(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a normalized vaccination record to NHS format.
        
        Args:
            record: Normalized vaccination record data
            
        Returns:
            Dict containing NHS-formatted vaccination record
            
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
            
        # Convert to NHS format
        nhs_record = {
            "vaccineName": record["vaccine_name"],
            "vaccinationDate": record["date_administered"]
        }
        
        # Add NHS Number if present
        if "nhs_number" in record:
            nhs_number = record["nhs_number"]
            # Validate NHS Number
            self.validate_nhs_number(nhs_number)
            nhs_record["nhsNumber"] = nhs_number
            
        # Add optional fields if present
        if "dose_number" in record:
            nhs_record["doseNumber"] = str(record["dose_number"])
            
        if "lot_number" in record:
            nhs_record["batchNumber"] = record["lot_number"]
            
        if "site" in record:
            nhs_record["vaccinationSite"] = record["site"]
            
        if "administered_by" in record:
            nhs_record["administeredBy"] = record["administered_by"]
            
        if "notes" in record:
            nhs_record["notes"] = record["notes"]
            
        if "manufacturer" in record:
            nhs_record["manufacturer"] = record["manufacturer"]
            
        if "expiration_date" in record:
            nhs_record["expiryDate"] = record["expiration_date"]
            
        # Add NHS-specific fields if present
        if "nhs_product_code" in record:
            nhs_record["nhsProductCode"] = record["nhs_product_code"]
            
        if "snomed_code" in record:
            nhs_record["snomedCode"] = record["snomed_code"]
            
        if "organisation_code" in record:
            nhs_record["organisationCode"] = record["organisation_code"]
            
        return nhs_record
        
    def to_fhir(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert an NHS vaccination record to FHIR format.
        
        Args:
            record: NHS vaccination record data
            
        Returns:
            Dict containing FHIR Immunization resource
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be converted
        """
        # Parse the NHS record first to normalize it
        if "nhsNumber" in record:
            normalized_record = self.parse_record(record)
        else:
            # Assume it's already normalized
            normalized_record = record
            
        # Use the parent client's FHIR converter
        return self.client.fhir.converter.convert_record_to_immunization(normalized_record)
        
    def from_fhir(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Immunization resource to NHS format.
        
        Args:
            resource: FHIR Immunization resource
            
        Returns:
            Dict containing NHS-formatted vaccination record
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        # Convert FHIR to normalized record
        normalized_record = self.client.fhir.converter.convert_immunization_to_record(resource)
        
        # Convert normalized record to NHS format
        return self.to_nhs_format(normalized_record)
        
    def get_vaccination_summary(self, nhs_number: str) -> Dict[str, Any]:
        """
        Get a vaccination summary for a patient from the NHS Digital API.
        
        Args:
            nhs_number: NHS Number of the patient
            
        Returns:
            Dict containing vaccination summary
            
        Raises:
            PRSValidationError: If the NHS Number is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        # Validate NHS Number
        self.validate_nhs_number(nhs_number)
        
        # Call the NHS Digital API via the PRS API
        try:
            return self.client._get(f"/api/nhs/vaccination-summary/{nhs_number}")
        except PRSApiError as e:
            # Add more context to the error
            if e.status_code == 404:
                raise PRSApiError(f"No vaccination records found for NHS Number: {nhs_number}", response=e.response)
            raise
            
    def _parse_nhs_date(self, date_str: str) -> str:
        """
        Parse an NHS date string to ISO format.
        
        Args:
            date_str: NHS date string
            
        Returns:
            ISO formatted date string
            
        Raises:
            PRSValidationError: If the date is invalid
        """
        # NHS dates can be in various formats, try to handle common ones
        formats = [
            "%Y-%m-%d",  # ISO format
            "%d/%m/%Y",  # UK format
            "%d-%m-%Y",  # UK format with dashes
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
        
    def search_nhs_products(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for NHS vaccine products.
        
        Args:
            query: Search query
            
        Returns:
            List of vaccine products
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        params = {"query": query}
        return self.client._get("/api/nhs/products", params=params)
        
    def verify_covid_pass(self, qr_data: str) -> Dict[str, Any]:
        """
        Verify an NHS COVID Pass from QR code data.
        
        Args:
            qr_data: QR code data
            
        Returns:
            Dict containing verification results
            
        Raises:
            PRSValidationError: If the COVID Pass is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        data = {"qr_data": qr_data}
        return self.client._post("/api/nhs/verify-covid-pass", data=data)
