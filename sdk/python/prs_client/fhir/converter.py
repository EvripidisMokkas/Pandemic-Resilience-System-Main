"""
FHIR Converter implementation for the Pandemic Resilience System SDK.

This module provides functionality for converting between vaccination records
and FHIR resources, particularly focusing on Immunization resources.
"""

import json
import logging
from typing import Dict, List, Optional, Union, Any
from datetime import datetime

from ..exceptions import PRSValidationError

logger = logging.getLogger("prs_client.fhir.converter")

class FHIRConverter:
    """
    Converter for transforming between vaccination records and FHIR resources.
    
    This class provides methods for converting vaccination records to FHIR
    Immunization resources and vice versa, supporting the full FHIR standard.
    """
    
    def convert_record_to_immunization(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a vaccination record to a FHIR Immunization resource.
        
        Args:
            record: Vaccination record data
            
        Returns:
            Dict containing FHIR Immunization resource
            
        Raises:
            PRSValidationError: If the record is invalid or cannot be converted
        """
        if not isinstance(record, dict):
            raise PRSValidationError("Vaccination record must be a dictionary")
            
        # Required fields
        if "vaccine_name" not in record:
            raise PRSValidationError("Vaccination record must have a vaccine_name")
            
        if "date_administered" not in record:
            raise PRSValidationError("Vaccination record must have a date_administered")
            
        # Create the Immunization resource
        immunization = {
            "resourceType": "Immunization",
            "status": "completed",
            "vaccineCode": {
                "text": record["vaccine_name"]
            },
            "patient": {
                "reference": f"Patient/{record.get('user_id', 'unknown')}"
            },
            "occurrenceDateTime": record["date_administered"]
        }
        
        # Add the resource ID if present
        if "id" in record:
            immunization["id"] = str(record["id"])
            
        # Add recorded date if present
        if "created_at" in record:
            immunization["recorded"] = record["created_at"]
            
        # Add lot number if present
        if "lot_number" in record and record["lot_number"]:
            immunization["lotNumber"] = record["lot_number"]
            
        # Add site if present
        if "site" in record and record["site"]:
            immunization["site"] = {
                "text": record["site"]
            }
            
        # Add practitioner if present
        if "administered_by" in record and record["administered_by"]:
            immunization["performer"] = [
                {
                    "actor": {
                        "display": record["administered_by"]
                    }
                }
            ]
            
        # Add notes if present
        if "notes" in record and record["notes"]:
            immunization["note"] = [
                {
                    "text": record["notes"]
                }
            ]
            
        # Add dose number if present
        if "dose_number" in record and record["dose_number"]:
            immunization["protocolApplied"] = [
                {
                    "doseNumber": str(record["dose_number"])
                }
            ]
            
        # Add manufacturer if present
        if "manufacturer" in record and record["manufacturer"]:
            immunization["manufacturer"] = {
                "display": record["manufacturer"]
            }
            
        # Add expiration date if present
        if "expiration_date" in record and record["expiration_date"]:
            immunization["expirationDate"] = record["expiration_date"]
            
        # Add NHS-specific extensions if present
        if "nhs_number" in record and record["nhs_number"]:
            if "extension" not in immunization:
                immunization["extension"] = []
                
            immunization["extension"].append({
                "url": "https://fhir.nhs.uk/StructureDefinition/Extension-UKCore-NHSNumber",
                "valueIdentifier": {
                    "system": "https://fhir.nhs.uk/Id/nhs-number",
                    "value": record["nhs_number"]
                }
            })
            
        return immunization
        
    def convert_immunization_to_record(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Immunization resource to a vaccination record.
        
        Args:
            resource: FHIR Immunization resource
            
        Returns:
            Dict containing vaccination record data
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        if not isinstance(resource, dict):
            raise PRSValidationError("FHIR resource must be a dictionary")
            
        if resource.get("resourceType") != "Immunization":
            raise PRSValidationError(
                f"Expected resourceType 'Immunization', got '{resource.get('resourceType')}'"
            )
            
        # Create the vaccination record
        record = {}
        
        # Add ID if present
        if "id" in resource:
            record["id"] = resource["id"]
            
        # Add vaccine name
        vaccine_code = resource.get("vaccineCode", {})
        if isinstance(vaccine_code, dict):
            record["vaccine_name"] = vaccine_code.get("text", "")
            
            # If text is not available, try coding
            if not record["vaccine_name"] and "coding" in vaccine_code:
                codings = vaccine_code["coding"]
                if isinstance(codings, list) and len(codings) > 0:
                    record["vaccine_name"] = codings[0].get("display", "")
        
        # Add date administered
        record["date_administered"] = resource.get("occurrenceDateTime", "")
        
        # Add user ID from patient reference
        patient = resource.get("patient", {})
        if isinstance(patient, dict) and "reference" in patient:
            reference = patient["reference"]
            if reference.startswith("Patient/"):
                record["user_id"] = reference[8:]  # Remove "Patient/" prefix
                
        # Add created date
        record["created_at"] = resource.get("recorded", "")
        
        # Add lot number
        record["lot_number"] = resource.get("lotNumber", "")
        
        # Add site
        site = resource.get("site", {})
        if isinstance(site, dict):
            record["site"] = site.get("text", "")
            
        # Add administered by
        performers = resource.get("performer", [])
        if isinstance(performers, list) and len(performers) > 0:
            performer = performers[0]
            if isinstance(performer, dict) and "actor" in performer:
                actor = performer["actor"]
                if isinstance(actor, dict):
                    record["administered_by"] = actor.get("display", "")
                    
        # Add notes
        notes = resource.get("note", [])
        if isinstance(notes, list) and len(notes) > 0:
            note = notes[0]
            if isinstance(note, dict):
                record["notes"] = note.get("text", "")
                
        # Add dose number
        protocol_applied = resource.get("protocolApplied", [])
        if isinstance(protocol_applied, list) and len(protocol_applied) > 0:
            protocol = protocol_applied[0]
            if isinstance(protocol, dict) and "doseNumber" in protocol:
                try:
                    record["dose_number"] = int(protocol["doseNumber"])
                except (ValueError, TypeError):
                    record["dose_number"] = str(protocol["doseNumber"])
                    
        # Add manufacturer
        manufacturer = resource.get("manufacturer", {})
        if isinstance(manufacturer, dict):
            record["manufacturer"] = manufacturer.get("display", "")
            
        # Add expiration date
        record["expiration_date"] = resource.get("expirationDate", "")
        
        # Add NHS-specific fields
        extensions = resource.get("extension", [])
        for extension in extensions:
            if isinstance(extension, dict) and "url" in extension:
                url = extension["url"]
                
                # Extract NHS Number
                if url == "https://fhir.nhs.uk/StructureDefinition/Extension-UKCore-NHSNumber":
                    value_identifier = extension.get("valueIdentifier", {})
                    if isinstance(value_identifier, dict) and "value" in value_identifier:
                        record["nhs_number"] = value_identifier["value"]
                        
        return record
        
    def convert_record_to_patient(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert user data to a FHIR Patient resource.
        
        Args:
            user_data: User data
            
        Returns:
            Dict containing FHIR Patient resource
            
        Raises:
            PRSValidationError: If the user data is invalid or cannot be converted
        """
        if not isinstance(user_data, dict):
            raise PRSValidationError("User data must be a dictionary")
            
        # Create the Patient resource
        patient = {
            "resourceType": "Patient",
        }
        
        # Add ID if present
        if "id" in user_data:
            patient["id"] = str(user_data["id"])
            
        # Add name
        name_parts = []
        if "first_name" in user_data and user_data["first_name"]:
            name_parts.append(user_data["first_name"])
            
        if "last_name" in user_data and user_data["last_name"]:
            name_parts.append(user_data["last_name"])
            
        if name_parts:
            patient["name"] = [
                {
                    "use": "official",
                    "text": " ".join(name_parts),
                    "family": user_data.get("last_name", ""),
                    "given": [user_data.get("first_name", "")]
                }
            ]
            
        # Add contact information
        telecom = []
        
        if "email" in user_data and user_data["email"]:
            telecom.append({
                "system": "email",
                "value": user_data["email"]
            })
            
        if "phone" in user_data and user_data["phone"]:
            telecom.append({
                "system": "phone",
                "value": user_data["phone"]
            })
            
        if telecom:
            patient["telecom"] = telecom
            
        # Add address
        if "address" in user_data and user_data["address"]:
            patient["address"] = [
                {
                    "use": "home",
                    "text": user_data["address"]
                }
            ]
            
        # Add date of birth
        if "date_of_birth" in user_data and user_data["date_of_birth"]:
            patient["birthDate"] = user_data["date_of_birth"]
            
        # Add gender
        if "gender" in user_data and user_data["gender"]:
            # Map gender values
            gender_map = {
                "male": "male",
                "female": "female",
                "other": "other",
                "unknown": "unknown"
            }
            
            gender = user_data["gender"].lower()
            patient["gender"] = gender_map.get(gender, "unknown")
            
        # Add NHS-specific extensions
        if "nhs_number" in user_data and user_data["nhs_number"]:
            if "extension" not in patient:
                patient["extension"] = []
                
            patient["extension"].append({
                "url": "https://fhir.nhs.uk/StructureDefinition/Extension-UKCore-NHSNumber",
                "valueIdentifier": {
                    "system": "https://fhir.nhs.uk/Id/nhs-number",
                    "value": user_data["nhs_number"]
                }
            })
            
            # Also add as an identifier
            if "identifier" not in patient:
                patient["identifier"] = []
                
            patient["identifier"].append({
                "system": "https://fhir.nhs.uk/Id/nhs-number",
                "value": user_data["nhs_number"]
            })
            
        return patient
        
    def convert_patient_to_user_data(self, resource: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert a FHIR Patient resource to user data.
        
        Args:
            resource: FHIR Patient resource
            
        Returns:
            Dict containing user data
            
        Raises:
            PRSValidationError: If the resource is invalid or cannot be converted
        """
        if not isinstance(resource, dict):
            raise PRSValidationError("FHIR resource must be a dictionary")
            
        if resource.get("resourceType") != "Patient":
            raise PRSValidationError(
                f"Expected resourceType 'Patient', got '{resource.get('resourceType')}'"
            )
            
        # Create the user data
        user_data = {}
        
        # Add ID if present
        if "id" in resource:
            user_data["id"] = resource["id"]
            
        # Extract name
        names = resource.get("name", [])
        if isinstance(names, list) and len(names) > 0:
            name = names[0]
            if isinstance(name, dict):
                user_data["first_name"] = name.get("given", [""])[0] if "given" in name and len(name["given"]) > 0 else ""
                user_data["last_name"] = name.get("family", "")
                
        # Extract contact information
        telecom = resource.get("telecom", [])
        if isinstance(telecom, list):
            for contact in telecom:
                if isinstance(contact, dict):
                    system = contact.get("system", "")
                    value = contact.get("value", "")
                    
                    if system == "email":
                        user_data["email"] = value
                    elif system == "phone":
                        user_data["phone"] = value
                        
        # Extract address
        addresses = resource.get("address", [])
        if isinstance(addresses, list) and len(addresses) > 0:
            address = addresses[0]
            if isinstance(address, dict):
                user_data["address"] = address.get("text", "")
                
        # Extract date of birth
        user_data["date_of_birth"] = resource.get("birthDate", "")
        
        # Extract gender
        user_data["gender"] = resource.get("gender", "")
        
        # Extract NHS-specific fields
        # First check extensions
        extensions = resource.get("extension", [])
        for extension in extensions:
            if isinstance(extension, dict) and "url" in extension:
                url = extension["url"]
                
                # Extract NHS Number
                if url == "https://fhir.nhs.uk/StructureDefinition/Extension-UKCore-NHSNumber":
                    value_identifier = extension.get("valueIdentifier", {})
                    if isinstance(value_identifier, dict) and "value" in value_identifier:
                        user_data["nhs_number"] = value_identifier["value"]
        
        # Also check identifiers
        identifiers = resource.get("identifier", [])
        for identifier in identifiers:
            if isinstance(identifier, dict) and "system" in identifier:
                system = identifier["system"]
                
                # Extract NHS Number
                if system == "https://fhir.nhs.uk/Id/nhs-number" and "value" in identifier:
                    user_data["nhs_number"] = identifier["value"]
                    
        return user_data
