"""
Unit tests for the Australian My Health Record FHIR integration module.
"""

import unittest
from unittest import mock
import json
from django.test import TestCase

from integration.fhir.aus_mhr import AusMHRFHIRClient, AusMHRVaccinationConverter, IHIValidator
from integration.fhir.core import FHIRResource, FHIRConfiguration


class IHIValidatorTests(TestCase):
    """Test the IHIValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = IHIValidator()
        
    def test_valid_ihi_numbers(self):
        """Test valid IHI numbers."""
        # Test cases with valid IHI numbers
        valid_numbers = [
            "8003608166690503",  # Valid IHI
            "8003608000439807",  # Valid IHI
            "8003604567892323",  # Valid IHI
            "8003600003701667"   # Valid IHI
        ]
        
        for number in valid_numbers:
            self.assertTrue(
                self.validator.is_valid(number), 
                f"Should validate IHI number: {number}"
            )
            
    def test_invalid_ihi_numbers(self):
        """Test invalid IHI numbers."""
        # Test cases with invalid IHI numbers
        invalid_numbers = [
            "8003608166690504",  # Invalid checksum
            "9003608166690503",  # Invalid prefix
            "800360816669050",   # Too short
            "80036081666905031", # Too long
            "800360816669050A",  # Non-numeric
            "ABCDEFGHIJKLMNOP",  # Non-numeric
            ""                   # Empty
        ]
        
        for number in invalid_numbers:
            self.assertFalse(
                self.validator.is_valid(number), 
                f"Should reject invalid IHI number: {number}"
            )
            
    def test_format_ihi(self):
        """Test formatting IHI numbers."""
        # Test formatting with spaces
        formatted = self.validator.format(
            "8003608166690503", 
            separator=" ", 
            groups=[4, 4, 4, 4]
        )
        self.assertEqual(formatted, "8003 6081 6669 0503")
        
        # Test formatting with dashes
        formatted = self.validator.format(
            "8003608166690503", 
            separator="-", 
            groups=[4, 4, 4, 4]
        )
        self.assertEqual(formatted, "8003-6081-6669-0503")
        
        # Test invalid inputs
        with self.assertRaises(ValueError):
            self.validator.format("invalid", separator=" ")
            
    def test_calculate_checksum(self):
        """Test IHI number checksum calculation."""
        # Valid IHI with known checksum
        ihi_without_check = "800360816669050"  # Without checksum digit
        checksum = self.validator.calculate_checksum(ihi_without_check)
        self.assertEqual(checksum, 3)
        
        # Test another valid case
        ihi_without_check = "800360000343980"  # Without checksum digit
        checksum = self.validator.calculate_checksum(ihi_without_check)
        self.assertEqual(checksum, 7)
        
        # Test invalid input
        with self.assertRaises(ValueError):
            self.validator.calculate_checksum("ABC")
            
    def test_normalize_ihi(self):
        """Test normalization of IHI numbers."""
        # Test removing spaces
        normalized = self.validator.normalize("8003 6081 6669 0503")
        self.assertEqual(normalized, "8003608166690503")
        
        # Test removing dashes
        normalized = self.validator.normalize("8003-6081-6669-0503")
        self.assertEqual(normalized, "8003608166690503")
        
        # Test removing mixed separators
        normalized = self.validator.normalize("8003 6081-6669 0503")
        self.assertEqual(normalized, "8003608166690503")
        
        # Test already normalized
        normalized = self.validator.normalize("8003608166690503")
        self.assertEqual(normalized, "8003608166690503")


class AusMHRFHIRClientTests(TestCase):
    """Test the AusMHRFHIRClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="https://api.myhealthrecord.gov.au/fhir"
        )
        self.api_key = "test-mhr-api-key-123"
        self.client = AusMHRFHIRClient(self.config, self.api_key)
        
    def test_initialization(self):
        """Test client initialization."""
        self.assertEqual(self.client.config.base_url, "https://api.myhealthrecord.gov.au/fhir")
        self.assertEqual(self.client.api_key, self.api_key)
        self.assertIn("My Health Record FHIR Client", self.client.headers["User-Agent"])
        self.assertEqual(self.client.headers["X-API-Key"], self.api_key)
        
    @mock.patch('integration.fhir.aus_mhr.requests.get')
    def test_get_patient_by_ihi(self, mock_get):
        """Test retrieving a patient by IHI."""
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
                        "id": "mhr-p-123456",
                        "identifier": [
                            {
                                "system": "http://ns.electronichealth.net.au/id/hi/ihi/1.0",
                                "value": "8003608166690503"
                            }
                        ],
                        "name": [
                            {
                                "use": "official",
                                "family": "Wilson",
                                "given": ["Emma"]
                            }
                        ]
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        ihi = "8003608166690503"
        patient = self.client.get_patient_by_ihi(ihi)
        
        # Verify result
        self.assertEqual(patient.resource_type, "Patient")
        self.assertEqual(patient.id, "mhr-p-123456")
        self.assertEqual(
            patient.get_value("identifier.0.value"), 
            ihi
        )
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.myhealthrecord.gov.au/fhir/Patient",
            headers=mock.ANY,
            params={"identifier": f"http://ns.electronichealth.net.au/id/hi/ihi/1.0|{ihi}"},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.aus_mhr.requests.get')
    def test_get_immunizations_by_patient(self, mock_get):
        """Test retrieving immunizations for a patient."""
        # Mock immunizations response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 1,
            "entry": [
                {
                    "resource": {
                        "resourceType": "Immunization",
                        "id": "mhr-imm-123",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "1119349007",
                                    "display": "COVID-19 mRNA Vaccine"
                                }
                            ]
                        },
                        "patient": {
                            "reference": "Patient/mhr-p-123456"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z"
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        patient_id = "mhr-p-123456"
        immunizations = self.client.get_immunizations_by_patient(patient_id)
        
        # Verify result
        self.assertEqual(len(immunizations), 1)
        self.assertEqual(immunizations[0].resource_type, "Immunization")
        self.assertEqual(immunizations[0].id, "mhr-imm-123")
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.myhealthrecord.gov.au/fhir/Immunization",
            headers=mock.ANY,
            params={"patient": patient_id},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.aus_mhr.requests.get')
    def test_get_australian_immunisation_register(self, mock_get):
        """Test retrieving Australian Immunisation Register records."""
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
                        "resourceType": "Immunization",
                        "id": "air-imm-123",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "1119349007",
                                    "display": "COVID-19 mRNA Vaccine"
                                }
                            ]
                        },
                        "patient": {
                            "reference": "Patient/mhr-p-123456"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z"
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        ihi = "8003608166690503"
        air_records = self.client.get_australian_immunisation_register(ihi)
        
        # Verify result
        self.assertEqual(len(air_records), 1)
        self.assertEqual(air_records[0].resource_type, "Immunization")
        self.assertEqual(air_records[0].id, "air-imm-123")
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.myhealthrecord.gov.au/fhir/AIR",
            headers=mock.ANY,
            params={"ihi": ihi},
            timeout=mock.ANY
        )


class AusMHRVaccinationConverterTests(TestCase):
    """Test the AusMHRVaccinationConverter class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        self.converter = AusMHRVaccinationConverter(self.config)
        
        # Australian MHR-specific immunization resource
        self.aus_immunization = {
            "resourceType": "Immunization",
            "id": "mhr-imm-123",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "1119349007",
                        "display": "COVID-19 mRNA Vaccine"
                    },
                    {
                        "system": "http://pbs.gov.au/code/item",
                        "code": "12345P",
                        "display": "COMIRNATY COVID-19 VACCINE Pfizer"
                    }
                ],
                "text": "Pfizer COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/mhr-p-123456"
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
            "performer": [
                {
                    "actor": {
                        "display": "Australian Immunisation Provider"
                    }
                }
            ],
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": 1,
                    "seriesDosesPositiveInt": 2
                }
            ],
            "identifier": [
                {
                    "system": "http://ns.electronichealth.net.au/id/air",
                    "value": "AIR12345678"
                }
            ],
            "extension": [
                {
                    "url": "http://ns.electronichealth.net.au/fhir/StructureDefinition/immunization-air-registration",
                    "valueBoolean": True
                },
                {
                    "url": "http://ns.electronichealth.net.au/fhir/StructureDefinition/immunization-schedule-name",
                    "valueString": "Australian Immunisation Schedule"
                }
            ]
        }
        
        # Australian MHR-specific vaccination data
        self.aus_vaccination_data = {
            "patient_id": "mhr-p-123456",
            "ihi": "8003608166690503",
            "vaccine_name": "Pfizer COVID-19 Vaccine",
            "vaccine_code": "1119349007",
            "vaccine_system": "http://snomed.info/sct",
            "pbs_code": "12345P",
            "pbs_name": "COMIRNATY COVID-19 VACCINE Pfizer",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "EX9283",
            "dose_number": 1,
            "series_doses": 2,
            "site": "Left Arm",
            "performer": "Australian Immunisation Provider",
            "status": "completed",
            "air_identifier": "AIR12345678",
            "air_registered": True,
            "schedule_name": "Australian Immunisation Schedule"
        }
        
    def test_to_fhir(self):
        """Test converting Australian vaccination data to FHIR."""
        # Convert to FHIR
        resource = self.converter.to_fhir(self.aus_vaccination_data)
        
        # Validate result
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.get_value("status"), "completed")
        self.assertEqual(resource.get_value("patient.reference"), f"Patient/{self.aus_vaccination_data['patient_id']}")
        self.assertEqual(resource.get_value("occurrenceDateTime"), self.aus_vaccination_data["date_administered"])
        self.assertEqual(resource.get_value("lotNumber"), self.aus_vaccination_data["lot_number"])
        
        # Check Australian MHR-specific fields
        self.assertEqual(resource.get_value("identifier.0.system"), "http://ns.electronichealth.net.au/id/air")
        self.assertEqual(resource.get_value("identifier.0.value"), self.aus_vaccination_data["air_identifier"])
        
        # Check PBS coding
        pbs_coding = resource.get_value("vaccineCode.coding.1")
        self.assertEqual(pbs_coding["system"], "http://pbs.gov.au/code/item")
        self.assertEqual(pbs_coding["code"], "12345P")
        self.assertEqual(pbs_coding["display"], "COMIRNATY COVID-19 VACCINE Pfizer")
        
        # Check Australian MHR-specific extensions
        air_reg_ext = resource.get_value("extension.0")
        self.assertEqual(air_reg_ext["url"], "http://ns.electronichealth.net.au/fhir/StructureDefinition/immunization-air-registration")
        self.assertEqual(air_reg_ext["valueBoolean"], True)
        
        schedule_ext = resource.get_value("extension.1")
        self.assertEqual(schedule_ext["url"], "http://ns.electronichealth.net.au/fhir/StructureDefinition/immunization-schedule-name")
        self.assertEqual(schedule_ext["valueString"], "Australian Immunisation Schedule")
        
    def test_from_fhir(self):
        """Test converting FHIR to Australian vaccination data."""
        # Convert from FHIR
        resource = FHIRResource(self.aus_immunization)
        data = self.converter.from_fhir(resource)
        
        # Validate result
        self.assertEqual(data["patient_id"], "mhr-p-123456")
        self.assertEqual(data["vaccine_name"], "Pfizer COVID-19 Vaccine")
        self.assertEqual(data["vaccine_code"], "1119349007")
        self.assertEqual(data["vaccine_system"], "http://snomed.info/sct")
        self.assertEqual(data["pbs_code"], "12345P")
        self.assertEqual(data["pbs_name"], "COMIRNATY COVID-19 VACCINE Pfizer")
        self.assertEqual(data["date_administered"], "2023-01-15T10:30:00Z")
        self.assertEqual(data["lot_number"], "EX9283")
        self.assertEqual(data["dose_number"], 1)
        self.assertEqual(data["series_doses"], 2)
        self.assertEqual(data["site"], "Left Arm")
        self.assertEqual(data["performer"], "Australian Immunisation Provider")
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["air_identifier"], "AIR12345678")
        self.assertEqual(data["air_registered"], True)
        self.assertEqual(data["schedule_name"], "Australian Immunisation Schedule")
        
    def test_extract_pbs_info(self):
        """Test extracting PBS information."""
        resource = FHIRResource(self.aus_immunization)
        pbs_code, pbs_name = self.converter._extract_pbs_info(resource)
        self.assertEqual(pbs_code, "12345P")
        self.assertEqual(pbs_name, "COMIRNATY COVID-19 VACCINE Pfizer")
        
        # Test with no PBS coding
        resource_no_pbs = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "1119349007",
                        "display": "COVID-19 mRNA Vaccine"
                    }
                ],
                "text": "COVID-19 Vaccine"
            },
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        pbs_code, pbs_name = self.converter._extract_pbs_info(resource_no_pbs)
        self.assertIsNone(pbs_code)
        self.assertIsNone(pbs_name)
        
    def test_extract_air_identifier(self):
        """Test extracting AIR identifier."""
        resource = FHIRResource(self.aus_immunization)
        air_id = self.converter._extract_air_identifier(resource)
        self.assertEqual(air_id, "AIR12345678")
        
        # Test with no identifier
        resource_no_id = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        air_id = self.converter._extract_air_identifier(resource_no_id)
        self.assertIsNone(air_id)
        
    def test_extract_extension_values(self):
        """Test extracting extension values."""
        resource = FHIRResource(self.aus_immunization)
        air_registered, schedule_name = self.converter._extract_extension_values(resource)
        self.assertTrue(air_registered)
        self.assertEqual(schedule_name, "Australian Immunisation Schedule")
        
        # Test with no extensions
        resource_no_ext = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        air_registered, schedule_name = self.converter._extract_extension_values(resource_no_ext)
        self.assertIsNone(air_registered)
        self.assertIsNone(schedule_name)


if __name__ == '__main__':
    unittest.main()
