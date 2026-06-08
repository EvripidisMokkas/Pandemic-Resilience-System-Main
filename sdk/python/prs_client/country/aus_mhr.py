"""
Australian My Health Record specific client for the Pandemic Resilience System SDK.

This module provides functionality for handling Australian My Health Record
vaccination records and integrating with Australian Healthcare APIs.
"""

import json
import logging
import re
from typing import Dict, List, Optional, Union, Any
from datetime import datetime, date

from ..exceptions import PRSValidationError, PRSApiError

logger = logging.getLogger("prs_client.country.aus_mhr")

class AusMHRClient:
    """
    Client for handling Australian My Health Record formats and APIs.
    
    This client provides methods for parsing, validating, and converting
    Australian My Health Record vaccination records to and from FHIR format,
    as well as integrating with the Australian Healthcare API.
    """
    
    # IHI (Individual Healthcare Identifier) regex pattern (16 digits)
    IHI_PATTERN = re.compile(r'^\d{16}$')
    
    def __init__(self, parent_client):
        """
        Initialize the Australian My Health Record client.
        
        Args:
            parent_client: The parent PRSClient instance
        """
        self.client = parent_client
        
    def validate_ihi(self, ihi: str) -> bool:
        """
        Validate an IHI (Individual Healthcare Identifier).
        
        Args:
            ihi: IHI to validate
            
        Returns:
            True if the IHI is valid
            
        Raises:
            PRSValidationError: If the IHI is invalid
        """
        if not isinstance(ihi, str):
            raise PRSValidationError("IHI must be a string")
            
        # Check format (16 digits)
        if not self.IHI_PATTERN.match(ihi):
            raise PRSValidationError("IHI must be a 16-digit string")
            
        # Validate using the check digit algorithm (simplified version)
        try:
            digits = [int(d) for d in ihi]
            check_digit = digits[-1]
            
            # Australian healthcare identifiers use a variant of the Luhn algorithm
            # This is a simplified implementation
            total = 0
            for i in range(15):  # Exclude the check digit
                if i % 2 == 0:
                    value = digits[i] * 2
                    if value > 9:
                        value = value - 9
                    total += value
                else:
                    total += digits[i]
                    
            expected_check = (10 - (total % 10)) % 10
            
            if check_digit != expected_check:
                raise PRSValidationError(f"Invalid IHI checksum: {ihi}")
                
            return True
        except (ValueError, IndexError) as e:
            raise PRSValidationError(f"Invalid IHI format: {ihi}") from e
            
    def parse_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse an Australian My Health Record vaccination record.
        
        Args:
            data: Australian My Health Record vaccination record data
            
        Returns:
            Dict containing normalized vaccination record data
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be parsed
        """
        if not isinstance(data, dict):
            raise PRSValidationError("Australian MHR record must be a dictionary")
            
        # Check for required fields in Australian MHR format
        required_fields = ["vaccineName", "dateAdministered"]
        missing_fields = [field for field in required_fields if field not in data]
        
        if missing_fields:
            raise PRSValidationError(
                f"Missing required fields in Australian MHR record: {', '.join(missing_fields)}"
            )
            
        # Convert to normalized format
        record = {
            "vaccine_name": data["vaccineName"],
            "date_administered": self._parse_aus_date(data["dateAdministered"])
        }
        
        # Add IHI if present
        if "ihi" in data:
            ihi = data["ihi"]
            try:
                self.validate_ihi(ihi)
                record["ihi"] = ihi
            except PRSValidationError:
                # If IHI is invalid, still keep it but don't validate
                record["ihi"] = ihi
            
        # Add optional fields if present
        if "doseNumber" in data:
            record["dose_number"] = int(data["doseNumber"])
            
        if "batchNumber" in data:
            record["lot_number"] = data["batchNumber"]
            
        if "administrationSite" in data:
            record["site"] = data["administrationSite"]
            
        if "administeredBy" in data:
            record["administered_by"] = data["administeredBy"]
            
        if "notes" in data:
            record["notes"] = data["notes"]
            
        if "manufacturer" in data:
            record["manufacturer"] = data["manufacturer"]
            
        if "expiryDate" in data:
            record["expiration_date"] = self._parse_aus_date(data["expiryDate"])
            
        # Add additional Australian MHR-specific fields
        if "providerNumber" in data:
            record["provider_number"] = data["providerNumber"]
            
        if "medicareNumber" in data:
            record["medicare_number"] = data["medicareNumber"]
            
        if "practiceId" in data:
            record["practice_id"] = data["practiceId"]
            
        if "immunisationRegisterNumber" in data:
            record["immunisation_register_number"] = data["immunisationRegisterNumber"]
            
        return record
        
    def to_aus_mhr_format(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a normalized vaccination record to Australian MHR format.
        
        Args:
            record: Normalized vaccination record data
            
        Returns:
            Dict containing Australian MHR-formatted vaccination record
            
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
            
        # Convert to Australian MHR format
        aus_record = {
            "vaccineName": record["vaccine_name"],
            "dateAdministered": record["date_administered"]
        }
        
        # Add IHI if present
        if "ihi" in record:
            ihi = record["ihi"]
            try:
                self.validate_ihi(ihi)
                aus_record["ihi"] = ihi
            except PRSValidationError:
                # If not a valid IHI, still include it
                aus_record["ihi"] = ihi
            
        # Add optional fields if present
        if "dose_number" in record:
            aus_record["doseNumber"] = str(record["dose_number"])
            
        if "lot_number" in record:
            aus_record["batchNumber"] = record["lot_number"]
            
        if "site" in record:
            aus_record["administrationSite"] = record["site"]
            
        if "administered_by" in record:
            aus_record["administeredBy"] = record["administered_by"]
            
        if "notes" in record:
            aus_record["notes"] = record["notes"]
            
        if "manufacturer" in record:
            aus_record["manufacturer"] = record["manufacturer"]
            
        if "expiration_date" in record:
            aus_record["expiryDate"] = record["expiration_date"]
            
        # Add Australian MHR-specific fields if present
        if "provider_number" in record:
            aus_record["providerNumber"] = record["provider_number"]
            
        if "medicare_number" in record:
            aus_record["medicareNumber"] = record["medicare_number"]
            
        if "practice_id" in record:
            aus_record["practiceId"] = record["practice_id"]
            
        if "immunisation_register_number" in record:
            aus_record["immunisationRegisterNumber"] = record["immunisation_register_number"]
            
        return aus_record
        
    def to_fhir(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert an Australian MHR vaccination record to FHIR format.
        
        Args:
            record: Australian MHR vaccination record data
            
        Returns:
            Dict containing FHIR Immunization resource
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be converted
        """
        # Parse the Australian MHR record first to normalize it
        if "vaccineName" in record:
            normalized_record = self.parse_record(record)
        else:
            # Assume it's already normalized
            normalized_record = record
            
        # Use the parent client's FHIR converter
        fhir_record = self.client.fhir.converter.convert_record_to_immunization(normalized_record)
        
        # Add Australian MHR-specific extensions and identifiers
        if "ihi" in normalized_record:
            # Add IHI as an identifier
            if "identifier" not in fhir_record:
                fhir_record["identifier"] = []
                
            fhir_record["identifier"].append({
                "system": "http://ns.electronichealth.net.au/id/hi/ihi/1.0",
                "value": normalized_record["ihi"]
            })
            
        if "medicare_number" in normalized_record:
            # Add Medicare Number as an identifier
            if "identifier" not in fhir_record:
                fhir_record["identifier"] = []
                
            fhir_record["identifier"].append({
                "system": "http://ns.electronichealth.net.au/id/medicare-number",
                "value": normalized_record["medicare_number"]
            })
            
        if "provider_number" in normalized_record:
            # Add Provider Number as an extension
            if "extension" not in fhir_record:
                fhir_record["extension"] = []
                
            fhir_record["extension"].append({
                "url": "http://ns.electronichealth.net.au/id/provider-number",
                "valueString": normalized_record["provider_number"]
            })
            
        if "immunisation_register_number" in normalized_record:
            # Add Immunisation Register Number as an extension
            if "extension" not in fhir_record:
                fhir_record["extension"] = []
                
            fhir_record["extension"].append({
                "url": "http://ns.electronichealth.net.au/id/air-submission-number",
                "valueString": normalized_record["immunisation_register_number"]
            })
            
        return fhir_record
        
    def from_fhir(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Immunization resource to Australian MHR format.
        
        Args:
            resource: FHIR Immunization resource
            
        Returns:
            Dict containing Australian MHR-formatted vaccination record
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        # Convert FHIR to normalized record
        normalized_record = self.client.fhir.converter.convert_immunization_to_record(resource)
        
        # Extract IHI from FHIR identifier
        identifiers = resource.get("identifier", [])
        for identifier in identifiers:
            if identifier.get("system") == "http://ns.electronichealth.net.au/id/hi/ihi/1.0":
                normalized_record["ihi"] = identifier.get("value")
            elif identifier.get("system") == "http://ns.electronichealth.net.au/id/medicare-number":
                normalized_record["medicare_number"] = identifier.get("value")
                
        # Extract Australian-specific extensions
        extensions = resource.get("extension", [])
        for extension in extensions:
            url = extension.get("url", "")
            
            if url == "http://ns.electronichealth.net.au/id/provider-number":
                normalized_record["provider_number"] = extension.get("valueString")
            elif url == "http://ns.electronichealth.net.au/id/air-submission-number":
                normalized_record["immunisation_register_number"] = extension.get("valueString")
        
        # Convert normalized record to Australian MHR format
        return self.to_aus_mhr_format(normalized_record)
        
    def get_immunisation_history(self, ihi: str) -> Dict[str, Any]:
        """
        Get immunisation history for a patient from the Australian Immunisation Register.
        
        Args:
            ihi: IHI of the patient
            
        Returns:
            Dict containing immunisation history
            
        Raises:
            PRSValidationError: If the IHI is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        # Validate IHI
        self.validate_ihi(ihi)
        
        # Call the Australian Immunisation Register API via the PRS API
        try:
            return self.client._get(f"/api/aus-mhr/immunisation-history/{ihi}")
        except PRSApiError as e:
            # Add more context to the error
            if e.status_code == 404:
                raise PRSApiError(f"No immunisation records found for IHI: {ihi}", response=e.response)
            raise
            
    def _parse_aus_date(self, date_str: str) -> str:
        """
        Parse an Australian date string to ISO format.
        
        Args:
            date_str: Australian date string
            
        Returns:
            ISO formatted date string
            
        Raises:
            PRSValidationError: If the date is invalid
        """
        # Australian dates can be in various formats, try to handle common ones
        formats = [
            "%Y-%m-%d",  # ISO format
            "%d/%m/%Y",  # Australian format
            "%d-%m-%Y",  # Australian format with dashes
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
        
    def verify_digital_certificate(self, certificate_data: str) -> Dict[str, Any]:
        """
        Verify an Australian COVID-19 Digital Certificate.
        
        Args:
            certificate_data: Certificate data
            
        Returns:
            Dict containing verification results
            
        Raises:
            PRSValidationError: If the certificate is invalid
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        data = {"certificate_data": certificate_data}
        return self.client._post("/api/aus-mhr/verify-certificate", data=data)
        
    def search_air_products(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for vaccine products in the Australian Immunisation Register.
        
        Args:
            query: Search query
            
        Returns:
            List of vaccine products
            
        Raises:
            PRSApiError: If the API returns an error
            PRSConnectionError: If connection to the API fails
        """
        params = {"query": query}
        return self.client._get("/api/aus-mhr/air-products", params=params)
