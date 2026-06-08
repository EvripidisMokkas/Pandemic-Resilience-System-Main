"""
Unit tests for the FHIR validator module.
"""

import unittest
from unittest import mock
import json
import os
from django.test import TestCase

from integration.fhir.validator import FHIRValidator, AdvancedFHIRValidator, ValidationResult
from integration.fhir.core import FHIRResource, FHIRConfiguration


class ValidationResultTests(TestCase):
    """Test the ValidationResult class."""
    
    def test_successful_validation(self):
        """Test a successful validation result."""
        result = ValidationResult(True)
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.errors), 0)
        self.assertTrue(result.success)
        
    def test_failed_validation(self):
        """Test a failed validation result."""
        errors = [
            {"severity": "error", "code": "structure", "message": "Missing required field"},
            {"severity": "warning", "code": "value", "message": "Value out of range"}
        ]
        result = ValidationResult(False, errors)
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 2)
        self.assertFalse(result.success)
        
    def test_add_error(self):
        """Test adding an error to the validation result."""
        result = ValidationResult(True)
        self.assertTrue(result.is_valid)
        
        result.add_error("error", "required", "Missing required field")
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0]["severity"], "error")
        self.assertEqual(result.errors[0]["code"], "required")
        self.assertEqual(result.errors[0]["message"], "Missing required field")
        
    def test_add_warning(self):
        """Test adding a warning to the validation result."""
        result = ValidationResult(True)
        self.assertTrue(result.is_valid)
        
        result.add_warning("value", "Value out of recommended range")
        # Warnings don't invalidate the resource
        self.assertTrue(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        self.assertEqual(result.errors[0]["severity"], "warning")
        
    def test_filter_errors(self):
        """Test filtering errors by severity."""
        result = ValidationResult(False, [
            {"severity": "error", "code": "structure", "message": "Error 1"},
            {"severity": "warning", "code": "value", "message": "Warning 1"},
            {"severity": "error", "code": "required", "message": "Error 2"},
            {"severity": "warning", "code": "value", "message": "Warning 2"}
        ])
        
        errors = result.filter_errors("error")
        self.assertEqual(len(errors), 2)
        self.assertEqual(errors[0]["message"], "Error 1")
        self.assertEqual(errors[1]["message"], "Error 2")
        
        warnings = result.filter_errors("warning")
        self.assertEqual(len(warnings), 2)
        self.assertEqual(warnings[0]["message"], "Warning 1")
        self.assertEqual(warnings[1]["message"], "Warning 2")


class FHIRValidatorTests(TestCase):
    """Test the FHIRValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = FHIRValidator()
        
        # Valid immunization resource
        self.valid_immunization = {
            "resourceType": "Immunization",
            "id": "test-imm-1",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://hl7.org/fhir/sid/cvx",
                        "code": "207",
                        "display": "COVID-19 vaccine, mRNA, LNP-S, PF, 100 mcg/0.5mL dose"
                    }
                ],
                "text": "COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/test-patient-1"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "ABC123",
            "site": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "368208006",
                        "display": "Left upper arm structure"
                    }
                ]
            }
        }
        
        # Invalid immunization resource (missing required fields)
        self.invalid_immunization = {
            "resourceType": "Immunization",
            "id": "test-imm-2",
            # Missing status (required)
            "vaccineCode": {
                "text": "COVID-19 Vaccine"
            }
            # Missing patient (required)
        }
        
    def test_validate_resource_type(self):
        """Test validation of resource type."""
        # Valid resource type
        result = self.validator.validate_resource_type("Immunization")
        self.assertTrue(result.is_valid)
        
        # Invalid resource type
        result = self.validator.validate_resource_type("NonExistentResource")
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.errors), 1)
        
    def test_validate_resource_fields(self):
        """Test validation of resource fields."""
        resource = FHIRResource(self.valid_immunization)
        result = self.validator.validate_resource_fields(resource)
        self.assertTrue(result.is_valid)
        
        # Invalid resource
        resource = FHIRResource(self.invalid_immunization)
        result = self.validator.validate_resource_fields(resource)
        self.assertFalse(result.is_valid)
        
    def test_validate_resource(self):
        """Test validation of complete resource."""
        # Valid resource
        resource = FHIRResource(self.valid_immunization)
        result = self.validator.validate_resource(resource)
        self.assertTrue(result.is_valid)
        
        # Invalid resource
        resource = FHIRResource(self.invalid_immunization)
        result = self.validator.validate_resource(resource)
        self.assertFalse(result.is_valid)
        
    def test_validate_reference(self):
        """Test validation of resource references."""
        # Valid reference
        reference = "Patient/test-patient-1"
        result = self.validator.validate_reference(reference, "Patient")
        self.assertTrue(result.is_valid)
        
        # Invalid reference format
        reference = "invalid-reference"
        result = self.validator.validate_reference(reference, "Patient")
        self.assertFalse(result.is_valid)
        
        # Reference to wrong resource type
        reference = "Encounter/test-encounter-1"
        result = self.validator.validate_reference(reference, "Patient")
        self.assertFalse(result.is_valid)


class AdvancedFHIRValidatorTests(TestCase):
    """Test the AdvancedFHIRValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="http://hl7.org/fhir"
        )
        self.validator = AdvancedFHIRValidator(self.config)
        
        # Valid immunization resource with UK extension
        self.uk_immunization = {
            "resourceType": "Immunization",
            "id": "test-uk-imm-1",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "39114911000001105",
                        "display": "COVID-19 mRNA Vaccine BNT162b2 30micrograms/0.3ml dose"
                    }
                ],
                "text": "Pfizer COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/test-patient-1"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "EX9283",
            "site": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "368208006",
                        "display": "Left upper arm structure"
                    }
                ]
            },
            "extension": [
                {
                    "url": "https://fhir.nhs.uk/StructureDefinition/Extension-Immunization-VaccinationProcedure",
                    "valueCodeableConcept": {
                        "coding": [
                            {
                                "system": "http://snomed.info/sct",
                                "code": "1324681000000101",
                                "display": "Administration of first dose of SARS-CoV-2 (severe acute respiratory syndrome coronavirus 2) vaccine"
                            }
                        ]
                    }
                }
            ]
        }
        
    def test_validate_uk_profile(self):
        """Test validation against UK profile."""
        resource = FHIRResource(self.uk_immunization)
        
        # Mock the profile validation (since actual validation would require external resources)
        with mock.patch.object(self.validator, '_validate_against_profile', return_value=ValidationResult(True)):
            result = self.validator.validate_against_uk_immunization_profile(resource)
            self.assertTrue(result.is_valid)
            
    def test_validate_nhs_number(self):
        """Test validation of NHS number."""
        # Valid NHS number
        result = self.validator.validate_nhs_number("9000000009")
        self.assertTrue(result.is_valid)
        
        # Invalid NHS number (wrong format)
        result = self.validator.validate_nhs_number("1234567890")
        self.assertFalse(result.is_valid)
        
        # Invalid NHS number (wrong checksum)
        result = self.validator.validate_nhs_number("9000000000")
        self.assertFalse(result.is_valid)
        
    def test_validate_uk_extension(self):
        """Test validation of UK FHIR extensions."""
        resource = FHIRResource(self.uk_immunization)
        result = self.validator.validate_uk_extensions(resource)
        self.assertTrue(result.is_valid)
        
        # Resource without UK extension
        basic_resource = FHIRResource({
            "resourceType": "Immunization",
            "id": "test-imm-1",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/test-patient-1"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        
        # Should still be valid, just without extensions
        result = self.validator.validate_uk_extensions(basic_resource)
        self.assertTrue(result.is_valid)
        
    def test_comprehensive_validation(self):
        """Test comprehensive validation."""
        resource = FHIRResource(self.uk_immunization)
        
        # Mock profile validation
        with mock.patch.object(self.validator, '_validate_against_profile', return_value=ValidationResult(True)):
            result = self.validator.validate_resource(resource)
            self.assertTrue(result.is_valid)
        
        # Test with invalid resource
        invalid_resource = FHIRResource({
            "resourceType": "Immunization",
            "id": "test-invalid",
            # Missing required fields
        })
        
        result = self.validator.validate_resource(invalid_resource)
        self.assertFalse(result.is_valid)


if __name__ == '__main__':
    unittest.main()
