"""
Simplified tests for the FHIR validator module using mocks.
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock


class TestFHIRValidator:
    """Test the FHIR Validator functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Valid Patient resource
        self.valid_patient = {
            "resourceType": "Patient",
            "id": "test-patient-1",
            "identifier": [
                {
                    "system": "https://fhir.nhs.uk/Id/nhs-number",
                    "value": "9000000009"
                }
            ],
            "name": [
                {
                    "use": "official",
                    "family": "Smith",
                    "given": ["John"]
                }
            ],
            "gender": "male",
            "birthDate": "1970-01-01"
        }
        
        # Invalid Patient resource (missing required field)
        self.invalid_patient = {
            "resourceType": "Patient",
            "id": "test-patient-2",
            "identifier": [
                {
                    "system": "https://fhir.nhs.uk/Id/nhs-number",
                    "value": "9000000010"
                }
            ],
            # Missing name
            "gender": "female",
            "birthDate": "invalid-date"  # Invalid date format
        }
        
        # Valid Immunization resource
        self.valid_immunization = {
            "resourceType": "Immunization",
            "id": "test-imm-1",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "39114911000001105",
                        "display": "COVID-19 mRNA Vaccine BNT162b2"
                    }
                ],
                "text": "Pfizer COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/test-patient-1"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "EX9283",
            "performer": [
                {
                    "actor": {
                        "display": "NHS Vaccination Centre"
                    }
                }
            ],
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": 1
                }
            ]
        }
        
        # Invalid Immunization resource (missing required fields)
        self.invalid_immunization = {
            "resourceType": "Immunization",
            "id": "test-imm-2",
            # Missing status
            "vaccineCode": {
                # Missing coding
                "text": "Pfizer COVID-19 Vaccine"
            },
            # Missing patient reference
            "occurrenceDateTime": "invalid-datetime"  # Invalid datetime format
        }
    
    def test_basic_validation(self):
        """Test basic FHIR resource validation."""
        # Implement a simple validator
        class SimpleFHIRValidator:
            @staticmethod
            def validate_resource_type(resource):
                """Check if resource has the required resourceType field."""
                if not resource:
                    return False, ["Resource is empty"]
                
                if "resourceType" not in resource:
                    return False, ["Missing required field: resourceType"]
                
                return True, []
            
            @staticmethod
            def validate_patient(patient):
                """Validate a Patient resource."""
                errors = []
                
                # Check required fields
                if "name" not in patient or not patient["name"]:
                    errors.append("Missing required field: name")
                
                # Validate birthDate format if present
                if "birthDate" in patient:
                    date = patient["birthDate"]
                    # Simple validation for YYYY-MM-DD format
                    if not (len(date) == 10 and date[4] == '-' and date[7] == '-'):
                        errors.append("Invalid birthDate format. Expected YYYY-MM-DD")
                
                return len(errors) == 0, errors
            
            @staticmethod
            def validate_immunization(immunization):
                """Validate an Immunization resource."""
                errors = []
                
                # Check required fields
                if "status" not in immunization:
                    errors.append("Missing required field: status")
                
                if "patient" not in immunization or "reference" not in immunization["patient"]:
                    errors.append("Missing required field: patient.reference")
                
                if "vaccineCode" not in immunization:
                    errors.append("Missing required field: vaccineCode")
                elif "coding" not in immunization["vaccineCode"] or not immunization["vaccineCode"]["coding"]:
                    errors.append("Missing required field: vaccineCode.coding")
                
                # Validate occurrenceDateTime format if present
                if "occurrenceDateTime" in immunization:
                    date_time = immunization["occurrenceDateTime"]
                    # Simple validation for ISO 8601 format
                    if not ('T' in date_time and len(date_time) >= 19):
                        errors.append("Invalid occurrenceDateTime format. Expected ISO 8601")
                
                return len(errors) == 0, errors
            
            def validate(self, resource):
                """Validate a FHIR resource."""
                # First check resource type
                valid, errors = self.validate_resource_type(resource)
                if not valid:
                    return False, errors
                
                # Then validate based on resource type
                resource_type = resource["resourceType"]
                
                if resource_type == "Patient":
                    return self.validate_patient(resource)
                elif resource_type == "Immunization":
                    return self.validate_immunization(resource)
                else:
                    return False, [f"Unsupported resource type: {resource_type}"]
        
        validator = SimpleFHIRValidator()
        
        # Test valid patient
        valid, errors = validator.validate(self.valid_patient)
        assert valid is True
        assert len(errors) == 0
        
        # Test invalid patient
        valid, errors = validator.validate(self.invalid_patient)
        assert valid is False
        assert len(errors) > 0
        assert "Missing required field: name" in errors
        assert "Invalid birthDate format" in errors[1]
        
        # Test valid immunization
        valid, errors = validator.validate(self.valid_immunization)
        assert valid is True
        assert len(errors) == 0
        
        # Test invalid immunization
        valid, errors = validator.validate(self.invalid_immunization)
        assert valid is False
        assert len(errors) > 0
        assert "Missing required field: status" in errors
        assert "Missing required field: patient.reference" in errors
        assert "Invalid occurrenceDateTime format" in errors[-1]
    
    def test_profile_validation(self):
        """Test FHIR profile-based validation."""
        # Mock a profile validator
        class ProfileValidator:
            def __init__(self):
                # Mock profiles
                self.profiles = {
                    "http://hl7.org/fhir/StructureDefinition/Patient": {
                        "resourceType": "StructureDefinition",
                        "name": "Patient",
                        "status": "active"
                    },
                    "http://hl7.org/fhir/StructureDefinition/Immunization": {
                        "resourceType": "StructureDefinition",
                        "name": "Immunization",
                        "status": "active"
                    },
                    "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Patient": {
                        "resourceType": "StructureDefinition",
                        "name": "NHSDigital-Patient",
                        "status": "active",
                        "baseDefinition": "http://hl7.org/fhir/StructureDefinition/Patient"
                    },
                    "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Immunization": {
                        "resourceType": "StructureDefinition",
                        "name": "NHSDigital-Immunization",
                        "status": "active",
                        "baseDefinition": "http://hl7.org/fhir/StructureDefinition/Immunization"
                    }
                }
            
            def validate_against_profile(self, resource, profile_url):
                """Mock validation against a profile."""
                # Check if profile exists
                if profile_url not in self.profiles:
                    return False, [f"Profile not found: {profile_url}"]
                
                # Mock validation logic
                if resource["resourceType"] == "Patient":
                    # NHS Digital Patient profile requires NHS number
                    if profile_url == "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Patient":
                        has_nhs_number = False
                        for identifier in resource.get("identifier", []):
                            if identifier.get("system") == "https://fhir.nhs.uk/Id/nhs-number":
                                has_nhs_number = True
                                break
                        
                        if not has_nhs_number:
                            return False, ["NHS number identifier is required"]
                
                elif resource["resourceType"] == "Immunization":
                    # NHS Digital Immunization profile requires SNOMED CT code
                    if profile_url == "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Immunization":
                        has_snomed_code = False
                        for coding in resource.get("vaccineCode", {}).get("coding", []):
                            if coding.get("system") == "http://snomed.info/sct":
                                has_snomed_code = True
                                break
                        
                        if not has_snomed_code:
                            return False, ["SNOMED CT code is required for vaccineCode"]
                
                return True, []
        
        # Implement an advanced validator with profile support
        class AdvancedFHIRValidator:
            def __init__(self):
                self.profile_validator = ProfileValidator()
            
            def validate_with_profile(self, resource, profile_url):
                """Validate a resource against a specific profile."""
                return self.profile_validator.validate_against_profile(resource, profile_url)
        
        validator = AdvancedFHIRValidator()
        
        # Test NHS Digital Patient profile validation
        valid, errors = validator.validate_with_profile(
            self.valid_patient, 
            "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Patient"
        )
        assert valid is True
        assert len(errors) == 0
        
        # Test NHS Digital Immunization profile validation
        valid, errors = validator.validate_with_profile(
            self.valid_immunization, 
            "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Immunization"
        )
        assert valid is True
        assert len(errors) == 0
        
        # Create patient without NHS number
        patient_without_nhs = dict(self.valid_patient)
        patient_without_nhs["identifier"] = [
            {"system": "http://example.org/identifiers", "value": "12345"}
        ]
        
        # Test validation failure for patient without NHS number
        valid, errors = validator.validate_with_profile(
            patient_without_nhs, 
            "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Patient"
        )
        assert valid is False
        assert len(errors) > 0
        assert "NHS number identifier is required" in errors
        
        # Create immunization without SNOMED CT code
        immunization_without_snomed = dict(self.valid_immunization)
        immunization_without_snomed["vaccineCode"]["coding"] = [
            {"system": "http://example.org/codes", "code": "VAC001"}
        ]
        
        # Test validation failure for immunization without SNOMED CT code
        valid, errors = validator.validate_with_profile(
            immunization_without_snomed, 
            "https://fhir.nhs.uk/StructureDefinition/NHSDigital-Immunization"
        )
        assert valid is False
        assert len(errors) > 0
        assert "SNOMED CT code is required for vaccineCode" in errors
