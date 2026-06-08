"""
Unit tests for the US CDC FHIR integration module.
"""

import unittest
from unittest import mock
import json
from django.test import TestCase

from integration.fhir.us_cdc import USCDCFHIRClient, USCDCVaccinationConverter, CVXCodeValidator
from integration.fhir.core import FHIRResource, FHIRConfiguration


class CVXCodeValidatorTests(TestCase):
    """Test the CVXCodeValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = CVXCodeValidator()
        
    def test_valid_cvx_codes(self):
        """Test valid CVX codes."""
        # Test cases with valid CVX codes
        valid_codes = [
            "207",  # COVID-19 mRNA, LNP-S, PF, 100 mcg/0.5mL dose
            "208",  # COVID-19 vector non-replicating, recombinant spike protein
            "213",  # COVID-19 mRNA, LNP-S, PF, 30 mcg/0.3mL dose
            "219",  # COVID-19 non-US vaccine
            "173",  # Cholera, live attenuated
            "08",   # Hepatitis B
            "62"    # HPV, quadrivalent
        ]
        
        for code in valid_codes:
            self.assertTrue(
                self.validator.is_valid(code), 
                f"Should validate CVX code: {code}"
            )
            
    def test_invalid_cvx_codes(self):
        """Test invalid CVX codes."""
        # Test cases with invalid CVX codes
        invalid_codes = [
            "999",      # Non-existent code
            "ABC",      # Non-numeric
            "1234",     # Too long
            "-1",       # Negative
            "207.5",    # Decimal
            ""          # Empty
        ]
        
        for code in invalid_codes:
            self.assertFalse(
                self.validator.is_valid(code), 
                f"Should reject invalid CVX code: {code}"
            )
            
    def test_normalize_cvx_code(self):
        """Test normalization of CVX codes."""
        # Test padding with leading zero
        normalized = self.validator.normalize("8")
        self.assertEqual(normalized, "08")
        
        # Test already normalized
        normalized = self.validator.normalize("08")
        self.assertEqual(normalized, "08")
        
        # Test trimming whitespace
        normalized = self.validator.normalize(" 62 ")
        self.assertEqual(normalized, "62")
        
        # Test with non-numeric input
        with self.assertRaises(ValueError):
            self.validator.normalize("ABC")
            
    def test_get_vaccine_name(self):
        """Test getting vaccine name from CVX code."""
        # Valid code with known name
        name = self.validator.get_vaccine_name("207")
        self.assertEqual(name, "COVID-19, mRNA, LNP-S, PF, 100 mcg/0.5 mL dose")
        
        # Another valid code
        name = self.validator.get_vaccine_name("208")
        self.assertEqual(name, "COVID-19, vector non-replicating, recombinant spike protein-Ad26, PF, 0.5 mL")
        
        # Unknown code
        name = self.validator.get_vaccine_name("999")
        self.assertIsNone(name)


class USCDCFHIRClientTests(TestCase):
    """Test the USCDCFHIRClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="https://api.cdc.gov/fhir/r4"
        )
        self.api_key = "test-cdc-api-key-123"
        self.client = USCDCFHIRClient(self.config, self.api_key)
        
    def test_initialization(self):
        """Test client initialization."""
        self.assertEqual(self.client.config.base_url, "https://api.cdc.gov/fhir/r4")
        self.assertEqual(self.client.api_key, self.api_key)
        self.assertIn("CDC FHIR API Client", self.client.headers["User-Agent"])
        self.assertEqual(self.client.headers["X-API-Key"], self.api_key)
        
    @mock.patch('integration.fhir.us_cdc.requests.get')
    def test_get_patient_by_identifier(self, mock_get):
        """Test retrieving a patient by identifier."""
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
                        "id": "cdc-p-123456",
                        "identifier": [
                            {
                                "system": "http://hl7.org/fhir/sid/us-ssn",
                                "value": "123-45-6789"
                            }
                        ],
                        "name": [
                            {
                                "use": "official",
                                "family": "Johnson",
                                "given": ["Robert"]
                            }
                        ]
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        ssn = "123-45-6789"
        system = "http://hl7.org/fhir/sid/us-ssn"
        patient = self.client.get_patient_by_identifier(system, ssn)
        
        # Verify result
        self.assertEqual(patient.resource_type, "Patient")
        self.assertEqual(patient.id, "cdc-p-123456")
        self.assertEqual(
            patient.get_value("identifier.0.value"), 
            ssn
        )
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.cdc.gov/fhir/r4/Patient",
            headers=mock.ANY,
            params={"identifier": f"{system}|{ssn}"},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.us_cdc.requests.get')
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
                        "id": "cdc-imm-123",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://hl7.org/fhir/sid/cvx",
                                    "code": "207",
                                    "display": "COVID-19 mRNA Vaccine"
                                }
                            ]
                        },
                        "patient": {
                            "reference": "Patient/cdc-p-123456"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z"
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        patient_id = "cdc-p-123456"
        immunizations = self.client.get_immunizations_by_patient(patient_id)
        
        # Verify result
        self.assertEqual(len(immunizations), 1)
        self.assertEqual(immunizations[0].resource_type, "Immunization")
        self.assertEqual(immunizations[0].id, "cdc-imm-123")
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.cdc.gov/fhir/r4/Immunization",
            headers=mock.ANY,
            params={"patient": patient_id},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.us_cdc.requests.get')
    def test_get_cvx_codes(self, mock_get):
        """Test retrieving CVX codes."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 2,
            "entry": [
                {
                    "resource": {
                        "resourceType": "ValueSet",
                        "id": "cvx-codes",
                        "url": "http://hl7.org/fhir/sid/cvx",
                        "name": "CVX Codes",
                        "title": "CDC Vaccine Administered Codes (CVX)",
                        "status": "active",
                        "compose": {
                            "include": [
                                {
                                    "system": "http://hl7.org/fhir/sid/cvx",
                                    "concept": [
                                        {
                                            "code": "207",
                                            "display": "COVID-19, mRNA, LNP-S, PF, 100 mcg/0.5 mL dose"
                                        },
                                        {
                                            "code": "208",
                                            "display": "COVID-19, vector non-replicating, recombinant spike protein-Ad26, PF, 0.5 mL"
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        cvx_codes = self.client.get_cvx_codes()
        
        # Verify result
        self.assertEqual(len(cvx_codes), 2)
        self.assertEqual(cvx_codes["207"], "COVID-19, mRNA, LNP-S, PF, 100 mcg/0.5 mL dose")
        self.assertEqual(cvx_codes["208"], "COVID-19, vector non-replicating, recombinant spike protein-Ad26, PF, 0.5 mL")
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.cdc.gov/fhir/r4/ValueSet",
            headers=mock.ANY,
            params={"url": "http://hl7.org/fhir/sid/cvx"},
            timeout=mock.ANY
        )


class USCDCVaccinationConverterTests(TestCase):
    """Test the USCDCVaccinationConverter class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        self.converter = USCDCVaccinationConverter(self.config)
        
        # CDC-specific immunization resource
        self.cdc_immunization = {
            "resourceType": "Immunization",
            "id": "cdc-imm-123",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://hl7.org/fhir/sid/cvx",
                        "code": "207",
                        "display": "COVID-19, mRNA, LNP-S, PF, 100 mcg/0.5 mL dose"
                    }
                ],
                "text": "Moderna COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/cdc-p-123456"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "MOD12345",
            "site": {
                "coding": [
                    {
                        "system": "http://terminology.hl7.org/CodeSystem/v3-ActSite",
                        "code": "LA",
                        "display": "Left Arm"
                    }
                ],
                "text": "Left Arm"
            },
            "performer": [
                {
                    "actor": {
                        "display": "CDC Vaccination Center"
                    }
                }
            ],
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": 1
                }
            ],
            "isSubpotent": false,
            "education": [
                {
                    "documentType": "VIS",
                    "publicationDate": "2022-01-01",
                    "presentationDate": "2023-01-15"
                }
            ],
            "programEligibility": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/immunization-program-eligibility",
                            "code": "ineligible",
                            "display": "Not VFC eligible"
                        }
                    ]
                }
            ]
        }
        
        # CDC-specific vaccination data
        self.cdc_vaccination_data = {
            "patient_id": "cdc-p-123456",
            "vaccine_name": "Moderna COVID-19 Vaccine",
            "vaccine_code": "207",
            "vaccine_system": "http://hl7.org/fhir/sid/cvx",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "MOD12345",
            "dose_number": 1,
            "site": "Left Arm",
            "performer": "CDC Vaccination Center",
            "status": "completed",
            "is_subpotent": False,
            "education_date": "2023-01-15",
            "program_eligibility": "ineligible"
        }
        
    def test_to_fhir(self):
        """Test converting CDC vaccination data to FHIR."""
        # Convert to FHIR
        resource = self.converter.to_fhir(self.cdc_vaccination_data)
        
        # Validate result
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.get_value("status"), "completed")
        self.assertEqual(resource.get_value("patient.reference"), f"Patient/{self.cdc_vaccination_data['patient_id']}")
        self.assertEqual(resource.get_value("occurrenceDateTime"), self.cdc_vaccination_data["date_administered"])
        self.assertEqual(resource.get_value("lotNumber"), self.cdc_vaccination_data["lot_number"])
        
        # Check CDC-specific fields
        self.assertEqual(resource.get_value("isSubpotent"), False)
        self.assertEqual(resource.get_value("education.0.presentationDate"), "2023-01-15")
        self.assertEqual(
            resource.get_value("programEligibility.0.coding.0.code"), 
            "ineligible"
        )
        
    def test_from_fhir(self):
        """Test converting FHIR to CDC vaccination data."""
        # Convert from FHIR
        resource = FHIRResource(self.cdc_immunization)
        data = self.converter.from_fhir(resource)
        
        # Validate result
        self.assertEqual(data["patient_id"], "cdc-p-123456")
        self.assertEqual(data["vaccine_name"], "Moderna COVID-19 Vaccine")
        self.assertEqual(data["vaccine_code"], "207")
        self.assertEqual(data["vaccine_system"], "http://hl7.org/fhir/sid/cvx")
        self.assertEqual(data["date_administered"], "2023-01-15T10:30:00Z")
        self.assertEqual(data["lot_number"], "MOD12345")
        self.assertEqual(data["dose_number"], 1)
        self.assertEqual(data["site"], "Left Arm")
        self.assertEqual(data["performer"], "CDC Vaccination Center")
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["is_subpotent"], False)
        self.assertEqual(data["education_date"], "2023-01-15")
        self.assertEqual(data["program_eligibility"], "ineligible")
        
    def test_extract_education_date(self):
        """Test extracting education date."""
        resource = FHIRResource(self.cdc_immunization)
        education_date = self.converter._extract_education_date(resource)
        self.assertEqual(education_date, "2023-01-15")
        
        # Test with no education
        resource_no_edu = FHIRResource({
            "resourceType": "Immunization",
            "id": "cdc-imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/cdc-p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        education_date = self.converter._extract_education_date(resource_no_edu)
        self.assertIsNone(education_date)
        
    def test_extract_program_eligibility(self):
        """Test extracting program eligibility."""
        resource = FHIRResource(self.cdc_immunization)
        eligibility = self.converter._extract_program_eligibility(resource)
        self.assertEqual(eligibility, "ineligible")
        
        # Test with no program eligibility
        resource_no_eligibility = FHIRResource({
            "resourceType": "Immunization",
            "id": "cdc-imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/cdc-p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        eligibility = self.converter._extract_program_eligibility(resource_no_eligibility)
        self.assertIsNone(eligibility)


if __name__ == '__main__':
    unittest.main()
