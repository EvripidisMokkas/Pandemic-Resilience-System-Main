"""
Basic tests to verify that our testing infrastructure works correctly.
"""

import pytest


def test_mock_fhir_resource(sample_immunization_resource):
    """Test that our MockFHIRResource works correctly."""
    resource = sample_immunization_resource
    
    # Check basic properties
    assert resource.resource_type == "Immunization"
    assert resource.id == "test-imm-1"
    
    # Check get_value method
    assert resource.get_value("status") == "completed"
    assert resource.get_value("vaccineCode.text") == "Pfizer COVID-19 Vaccine"
    assert resource.get_value("patient.reference") == "Patient/test-patient-1"
    
    # Check missing path returns default
    assert resource.get_value("nonexistent.path") is None
    assert resource.get_value("nonexistent.path", default="default") == "default"
    
    # Check nested array access
    performer = resource.get_value("performer.0.actor.display")
    assert performer == "NHS Vaccination Centre"


def test_mock_fhir_config(fhir_config):
    """Test that our MockFHIRConfiguration works correctly."""
    config = fhir_config
    
    # Check default properties
    assert config.fhir_version == "4.0.1"
    assert config.base_url == "http://test.example.com/fhir"
    assert config.validate_resources is True
    assert config.timeout == 30


def test_vaccination_data(sample_vaccination_data):
    """Test that our sample vaccination data is correct."""
    data = sample_vaccination_data
    
    assert data["patient_id"] == "test-patient-1"
    assert data["vaccine_name"] == "Pfizer COVID-19 Vaccine"
    assert data["vaccine_code"] == "39114911000001105"
    assert data["date_administered"] == "2023-01-15T10:30:00Z"
    assert data["dose_number"] == 1


def test_load_test_data(load_test_data):
    """Test that our load_test_data fixture works correctly."""
    # Test loading patients
    patients = load_test_data("patients")
    assert len(patients) > 0
    assert patients[0]["resourceType"] == "Patient"
    
    # Test loading immunizations
    immunizations = load_test_data("immunizations")
    assert len(immunizations) > 0
    assert immunizations[0]["resourceType"] == "Immunization"
