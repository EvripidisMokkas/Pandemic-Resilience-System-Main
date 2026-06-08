"""
Unit tests for the NHS FHIR integration module.
"""

import unittest
from unittest import mock
import json
from django.test import TestCase

from integration.fhir.nhs import NHSFHIRClient, NHSVaccinationConverter, NHSNumberValidator
from integration.fhir.core import FHIRResource, FHIRConfiguration


class NHSNumberValidatorTests(TestCase):
    """Test the NHSNumberValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = NHSNumberValidator()
        
    def test_valid_nhs_number(self):
        """Test valid NHS numbers."""
        # Test cases with valid NHS numbers
        valid_numbers = [
            "4010232137",  # Real format NHS number
            "9434765919",  # Real format NHS number
            "9434765870",  # Real format NHS number
            "9000000009"   # Test NHS number
        ]
        
        for number in valid_numbers:
            self.assertTrue(self.validator.is_valid(number), f"Should validate NHS number: {number}")
            
    def test_invalid_nhs_number(self):
        """Test invalid NHS numbers."""
        # Test cases with invalid NHS numbers
        invalid_numbers = [
            "1234567890",  # Invalid checksum
            "12345",       # Too short
            "12345678901", # Too long
            "ABCDEFGHIJ",  # Non-numeric
            "900000000A",  # Mixed characters
            "900000000",   # Too short
            "9000000000"   # Invalid checksum
        ]
        
        for number in invalid_numbers:
            self.assertFalse(self.validator.is_valid(number), f"Should reject invalid NHS number: {number}")
            
    def test_format_nhs_number(self):
        """Test formatting NHS numbers."""
        # Test formatting with spaces
        formatted = self.validator.format(
            "9434765919", 
            separator=" ", 
            groups=[3, 3, 4]
        )
        self.assertEqual(formatted, "943 476 5919")
        
        # Test formatting with dashes
        formatted = self.validator.format(
            "9000000009", 
            separator="-", 
            groups=[3, 3, 4]
        )
        self.assertEqual(formatted, "900-000-0009")
        
        # Test invalid inputs
        with self.assertRaises(ValueError):
            self.validator.format("invalid", separator=" ")
            
    def test_calculate_checksum(self):
        """Test NHS number checksum calculation."""
        # Valid NHS number with known checksum
        nhs_number = "943476591"  # Without checksum digit
        checksum = self.validator.calculate_checksum(nhs_number)
        self.assertEqual(checksum, 9)
        
        # Test another valid case
        nhs_number = "401023213"  # Without checksum digit
        checksum = self.validator.calculate_checksum(nhs_number)
        self.assertEqual(checksum, 7)
        
        # Test invalid input
        with self.assertRaises(ValueError):
            self.validator.calculate_checksum("ABC")
            
    def test_normalize_nhs_number(self):
        """Test normalization of NHS numbers."""
        # Test removing spaces
        normalized = self.validator.normalize("943 476 5919")
        self.assertEqual(normalized, "9434765919")
        
        # Test removing dashes
        normalized = self.validator.normalize("943-476-5919")
        self.assertEqual(normalized, "9434765919")
        
        # Test removing mixed separators
        normalized = self.validator.normalize("943 476-5919")
        self.assertEqual(normalized, "9434765919")
        
        # Test already normalized
        normalized = self.validator.normalize("9434765919")
        self.assertEqual(normalized, "9434765919")


class NHSFHIRClientTests(TestCase):
    """Test the NHSFHIRClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="https://fhir.nhs.uk/R4"
        )
        self.api_key = "test-api-key-123"
        self.client = NHSFHIRClient(self.config, self.api_key)
        
    def test_initialization(self):
        """Test client initialization."""
        self.assertEqual(self.client.config.base_url, "https://fhir.nhs.uk/R4")
        self.assertEqual(self.client.api_key, self.api_key)
        self.assertIn("NHS Digital", self.client.headers["User-Agent"])
        self.assertEqual(self.client.headers["x-api-key"], self.api_key)
        
    @mock.patch('integration.fhir.nhs.requests.get')
    def test_get_patient_by_nhs_number(self, mock_get):
        """Test retrieving a patient by NHS number."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 1,
            "entry": [
                {
                    "resource": {
                        "resourceType": "Patient",
                        "id": "p-123456",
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
                        ]
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        nhs_number = "9000000009"
        patient = self.client.get_patient_by_nhs_number(nhs_number)
        
        # Verify result
        self.assertEqual(patient.resource_type, "Patient")
        self.assertEqual(patient.id, "p-123456")
        self.assertEqual(
            patient.get_value("identifier.0.value"), 
            nhs_number
        )
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://fhir.nhs.uk/R4/Patient",
            headers=mock.ANY,
            params={"identifier": f"https://fhir.nhs.uk/Id/nhs-number|{nhs_number}"},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.nhs.requests.get')
    def test_get_patient_by_nhs_number_not_found(self, mock_get):
        """Test retrieving a non-existent patient."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 0,
            "entry": []
        }
        mock_get.return_value = mock_response
        
        # Test
        nhs_number = "9000000017"  # Non-existent
        patient = self.client.get_patient_by_nhs_number(nhs_number)
        
        # Verify result
        self.assertIsNone(patient)
        
    @mock.patch('integration.fhir.nhs.requests.get')
    def test_get_immunizations_by_nhs_number(self, mock_get):
        """Test retrieving immunizations by NHS number."""
        # Mock patient response
        patient_response = mock.Mock()
        patient_response.status_code = 200
        patient_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 1,
            "entry": [
                {
                    "resource": {
                        "resourceType": "Patient",
                        "id": "p-123456",
                        "identifier": [
                            {
                                "system": "https://fhir.nhs.uk/Id/nhs-number",
                                "value": "9000000009"
                            }
                        ]
                    }
                }
            ]
        }
        
        # Mock immunizations response
        imm_response = mock.Mock()
        imm_response.status_code = 200
        imm_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 1,
            "entry": [
                {
                    "resource": {
                        "resourceType": "Immunization",
                        "id": "imm-123",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "39114911000001105",
                                    "display": "COVID-19 mRNA Vaccine"
                                }
                            ]
                        },
                        "patient": {
                            "reference": "Patient/p-123456"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z"
                    }
                }
            ]
        }
        
        # Set up mock side effects
        mock_get.side_effect = [patient_response, imm_response]
        
        # Test
        nhs_number = "9000000009"
        immunizations = self.client.get_immunizations_by_nhs_number(nhs_number)
        
        # Verify result
        self.assertEqual(len(immunizations), 1)
        self.assertEqual(immunizations[0].resource_type, "Immunization")
        self.assertEqual(immunizations[0].id, "imm-123")
        
        # Verify requests
        self.assertEqual(mock_get.call_count, 2)
        mock_get.assert_has_calls([
            # First call to get patient
            mock.call(
                "https://fhir.nhs.uk/R4/Patient",
                headers=mock.ANY,
                params={"identifier": f"https://fhir.nhs.uk/Id/nhs-number|{nhs_number}"},
                timeout=mock.ANY
            ),
            # Second call to get immunizations
            mock.call(
                "https://fhir.nhs.uk/R4/Immunization",
                headers=mock.ANY,
                params={"patient": "p-123456"},
                timeout=mock.ANY
            )
        ])
        
    @mock.patch('integration.fhir.nhs.requests.get')
    def test_get_immunizations_patient_not_found(self, mock_get):
        """Test retrieving immunizations for a non-existent patient."""
        # Mock empty patient response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 0,
            "entry": []
        }
        mock_get.return_value = mock_response
        
        # Test
        nhs_number = "9000000017"  # Non-existent
        immunizations = self.client.get_immunizations_by_nhs_number(nhs_number)
        
        # Verify result
        self.assertEqual(len(immunizations), 0)
        
        # Verify only one request was made (for patient)
        mock_get.assert_called_once()


class NHSVaccinationConverterTests(TestCase):
    """Test the NHSVaccinationConverter class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        self.converter = NHSVaccinationConverter(self.config)
        
        # NHS-specific immunization resource
        self.nhs_immunization = {
            "resourceType": "Immunization",
            "id": "imm-123",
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
                "reference": "Patient/p-123456"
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
                ],
                "text": "Left Arm"
            },
            "extension": [
                {
                    "url": "https://fhir.nhs.uk/StructureDefinition/Extension-Immunization-VaccinationProcedure",
                    "valueCodeableConcept": {
                        "coding": [
                            {
                                "system": "http://snomed.info/sct",
                                "code": "1324681000000101",
                                "display": "Administration of first dose of SARS-CoV-2 vaccine"
                            }
                        ]
                    }
                }
            ],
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
        
        # NHS-specific vaccination data
        self.nhs_vaccination_data = {
            "patient_id": "p-123456",
            "nhs_number": "9000000009",
            "vaccine_name": "Pfizer COVID-19 Vaccine",
            "vaccine_code": "39114911000001105",
            "vaccine_system": "http://snomed.info/sct",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "EX9283",
            "dose_number": 1,
            "site": "Left Arm",
            "performer": "NHS Vaccination Centre",
            "status": "completed",
            "vaccination_procedure": "1324681000000101"
        }
        
    def test_to_fhir(self):
        """Test converting NHS vaccination data to FHIR."""
        # Convert to FHIR
        resource = self.converter.to_fhir(self.nhs_vaccination_data)
        
        # Validate result
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.get_value("status"), "completed")
        self.assertEqual(resource.get_value("patient.reference"), f"Patient/{self.nhs_vaccination_data['patient_id']}")
        self.assertEqual(resource.get_value("occurrenceDateTime"), self.nhs_vaccination_data["date_administered"])
        self.assertEqual(resource.get_value("lotNumber"), self.nhs_vaccination_data["lot_number"])
        
        # Check NHS-specific extension
        extension = resource.get_value("extension.0")
        self.assertEqual(extension["url"], "https://fhir.nhs.uk/StructureDefinition/Extension-Immunization-VaccinationProcedure")
        self.assertEqual(
            extension["valueCodeableConcept"]["coding"][0]["code"],
            self.nhs_vaccination_data["vaccination_procedure"]
        )
        
    def test_from_fhir(self):
        """Test converting FHIR to NHS vaccination data."""
        # Convert from FHIR
        resource = FHIRResource(self.nhs_immunization)
        data = self.converter.from_fhir(resource)
        
        # Validate result
        self.assertEqual(data["patient_id"], "p-123456")
        self.assertEqual(data["vaccine_name"], "Pfizer COVID-19 Vaccine")
        self.assertEqual(data["vaccine_code"], "39114911000001105")
        self.assertEqual(data["vaccine_system"], "http://snomed.info/sct")
        self.assertEqual(data["date_administered"], "2023-01-15T10:30:00Z")
        self.assertEqual(data["lot_number"], "EX9283")
        self.assertEqual(data["dose_number"], 1)
        self.assertEqual(data["site"], "Left Arm")
        self.assertEqual(data["performer"], "NHS Vaccination Centre")
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["vaccination_procedure"], "1324681000000101")
        
    def test_extract_vaccination_procedure(self):
        """Test extracting NHS vaccination procedure code."""
        resource = FHIRResource(self.nhs_immunization)
        procedure_code = self.converter._extract_vaccination_procedure(resource)
        self.assertEqual(procedure_code, "1324681000000101")
        
        # Test with no extension
        resource_no_ext = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        procedure_code = self.converter._extract_vaccination_procedure(resource_no_ext)
        self.assertIsNone(procedure_code)
        
    def test_create_vaccination_procedure_extension(self):
        """Test creating NHS vaccination procedure extension."""
        procedure_code = "1324681000000101"
        extension = self.converter._create_vaccination_procedure_extension(procedure_code)
        
        self.assertEqual(extension["url"], "https://fhir.nhs.uk/StructureDefinition/Extension-Immunization-VaccinationProcedure")
        self.assertEqual(extension["valueCodeableConcept"]["coding"][0]["system"], "http://snomed.info/sct")
        self.assertEqual(extension["valueCodeableConcept"]["coding"][0]["code"], procedure_code)


if __name__ == '__main__':
    unittest.main()
