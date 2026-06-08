"""
Unit tests for the FHIR converter module.
"""

import unittest
from unittest import mock
import json
import os
from django.test import TestCase

from integration.fhir.converter import FHIRConverter, VaccinationConverter
from integration.fhir.core import FHIRResource, FHIRConfiguration


class FHIRConverterTests(TestCase):
    """Test the FHIRConverter base class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        self.converter = FHIRConverter(self.config)
        
    def test_convert_to_fhir(self):
        """Test converting data to FHIR format."""
        # Base class method should raise NotImplementedError
        data = {"name": "John Doe", "date": "2023-01-15"}
        with self.assertRaises(NotImplementedError):
            self.converter.to_fhir(data)
            
    def test_convert_from_fhir(self):
        """Test converting FHIR to internal format."""
        # Base class method should raise NotImplementedError
        resource = FHIRResource({
            "resourceType": "Patient",
            "id": "test-1",
            "name": [{"given": ["John"], "family": "Doe"}]
        })
        with self.assertRaises(NotImplementedError):
            self.converter.from_fhir(resource)


class VaccinationConverterTests(TestCase):
    """Test the VaccinationConverter class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        self.converter = VaccinationConverter(self.config)
        
        # Sample vaccination data in internal format
        self.vaccination_data = {
            "patient_id": "12345",
            "vaccine_name": "COVID-19 mRNA Vaccine",
            "vaccine_code": "207",
            "vaccine_system": "http://hl7.org/fhir/sid/cvx",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "ABC123",
            "dose_number": 1,
            "site": "Left Arm",
            "performer": "Dr. Jane Smith",
            "status": "completed"
        }
        
        # Sample FHIR Immunization resource
        self.fhir_immunization = {
            "resourceType": "Immunization",
            "id": "test-imm-1",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://hl7.org/fhir/sid/cvx",
                        "code": "207",
                        "display": "COVID-19 mRNA Vaccine"
                    }
                ],
                "text": "COVID-19 mRNA Vaccine"
            },
            "patient": {
                "reference": "Patient/12345"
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
                ],
                "text": "Left Arm"
            },
            "performer": [
                {
                    "actor": {
                        "display": "Dr. Jane Smith"
                    }
                }
            ],
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": 1
                }
            ]
        }
        
    def test_to_fhir(self):
        """Test converting internal vaccination data to FHIR."""
        # Convert to FHIR
        resource = self.converter.to_fhir(self.vaccination_data)
        
        # Validate result
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.get_value("status"), "completed")
        self.assertEqual(resource.get_value("patient.reference"), f"Patient/{self.vaccination_data['patient_id']}")
        self.assertEqual(resource.get_value("occurrenceDateTime"), self.vaccination_data["date_administered"])
        self.assertEqual(resource.get_value("lotNumber"), self.vaccination_data["lot_number"])
        
        # Check coding
        vaccine_coding = resource.get_value("vaccineCode.coding.0")
        self.assertEqual(vaccine_coding["system"], self.vaccination_data["vaccine_system"])
        self.assertEqual(vaccine_coding["code"], self.vaccination_data["vaccine_code"])
        self.assertEqual(vaccine_coding["display"], self.vaccination_data["vaccine_name"])
        
        # Check dose number
        self.assertEqual(resource.get_value("protocolApplied.0.doseNumberPositiveInt"), 
                        self.vaccination_data["dose_number"])
        
    def test_from_fhir(self):
        """Test converting FHIR to internal vaccination data."""
        # Convert from FHIR
        resource = FHIRResource(self.fhir_immunization)
        data = self.converter.from_fhir(resource)
        
        # Validate result
        self.assertEqual(data["patient_id"], "12345")  # Extracted from Patient/12345
        self.assertEqual(data["vaccine_name"], "COVID-19 mRNA Vaccine")
        self.assertEqual(data["vaccine_code"], "207")
        self.assertEqual(data["vaccine_system"], "http://hl7.org/fhir/sid/cvx")
        self.assertEqual(data["date_administered"], "2023-01-15T10:30:00Z")
        self.assertEqual(data["lot_number"], "ABC123")
        self.assertEqual(data["dose_number"], 1)
        self.assertEqual(data["site"], "Left Arm")
        self.assertEqual(data["performer"], "Dr. Jane Smith")
        self.assertEqual(data["status"], "completed")
        
    def test_convert_minimal_data(self):
        """Test converting minimal vaccination data."""
        minimal_data = {
            "patient_id": "12345",
            "vaccine_name": "COVID-19 Vaccine",
            "date_administered": "2023-01-15",
            "status": "completed"
        }
        
        # Convert to FHIR
        resource = self.converter.to_fhir(minimal_data)
        
        # Validate required fields
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.get_value("status"), "completed")
        self.assertEqual(resource.get_value("patient.reference"), "Patient/12345")
        self.assertEqual(resource.get_value("vaccineCode.text"), "COVID-19 Vaccine")
        
        # Validate date format handling
        self.assertTrue(resource.get_value("occurrenceDateTime").startswith("2023-01-15"))
        
    def test_convert_unknown_status(self):
        """Test handling unknown vaccination status."""
        data = self.vaccination_data.copy()
        data["status"] = "unknown_status"
        
        # Convert to FHIR
        resource = self.converter.to_fhir(data)
        
        # Should default to 'not-done' for unrecognized status
        self.assertEqual(resource.get_value("status"), "not-done")
        
    def test_extract_patient_id(self):
        """Test extracting patient ID from reference."""
        # Standard reference
        patient_id = self.converter._extract_patient_id("Patient/12345")
        self.assertEqual(patient_id, "12345")
        
        # Reference with version
        patient_id = self.converter._extract_patient_id("Patient/12345/_history/1")
        self.assertEqual(patient_id, "12345")
        
        # Invalid reference
        patient_id = self.converter._extract_patient_id("InvalidReference")
        self.assertIsNone(patient_id)
        
    def test_format_date(self):
        """Test date formatting."""
        # ISO format
        formatted = self.converter._format_date("2023-01-15T10:30:00Z")
        self.assertEqual(formatted, "2023-01-15T10:30:00Z")
        
        # Date only
        formatted = self.converter._format_date("2023-01-15")
        self.assertEqual(formatted, "2023-01-15T00:00:00Z")
        
        # Invalid date should return None
        formatted = self.converter._format_date("invalid-date")
        self.assertIsNone(formatted)


if __name__ == '__main__':
    unittest.main()
