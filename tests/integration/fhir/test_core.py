"""
Unit tests for the FHIR core module.
"""

import unittest
from unittest import mock
import json
import os
from django.test import TestCase

from integration.fhir.core import FHIRConfiguration, FHIRResource, FHIRClient


class FHIRConfigurationTests(TestCase):
    """Test the FHIRConfiguration class."""

    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        
    def test_default_settings(self):
        """Test the default configuration settings."""
        self.assertEqual(self.config.fhir_version, "4.0.1")
        self.assertEqual(self.config.base_url, "http://hl7.org/fhir")
        self.assertTrue(self.config.validate_resources)
        
    def test_custom_settings(self):
        """Test custom configuration settings."""
        custom_config = FHIRConfiguration(
            fhir_version="3.0.2",
            base_url="https://example.com/fhir",
            validate_resources=False
        )
        self.assertEqual(custom_config.fhir_version, "3.0.2")
        self.assertEqual(custom_config.base_url, "https://example.com/fhir")
        self.assertFalse(custom_config.validate_resources)
        
    def test_from_dict(self):
        """Test creating configuration from dictionary."""
        config_dict = {
            "fhir_version": "4.0.0",
            "base_url": "https://test.com/fhir",
            "validate_resources": True,
            "timeout": 30
        }
        config = FHIRConfiguration.from_dict(config_dict)
        self.assertEqual(config.fhir_version, "4.0.0")
        self.assertEqual(config.base_url, "https://test.com/fhir")
        self.assertTrue(config.validate_resources)
        self.assertEqual(config.timeout, 30)
        
    def test_to_dict(self):
        """Test converting configuration to dictionary."""
        config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="https://example.org/fhir",
            validate_resources=True,
            timeout=45
        )
        config_dict = config.to_dict()
        self.assertEqual(config_dict["fhir_version"], "4.0.1")
        self.assertEqual(config_dict["base_url"], "https://example.org/fhir")
        self.assertTrue(config_dict["validate_resources"])
        self.assertEqual(config_dict["timeout"], 45)


class FHIRResourceTests(TestCase):
    """Test the FHIRResource class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.immunization_data = {
            "resourceType": "Immunization",
            "id": "test-1",
            "status": "completed",
            "vaccineCode": {
                "text": "COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/123"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "ABC123"
        }
        self.resource = FHIRResource(self.immunization_data)
        
    def test_resource_initialization(self):
        """Test resource initialization with data."""
        self.assertEqual(self.resource.resource_type, "Immunization")
        self.assertEqual(self.resource.id, "test-1")
        self.assertEqual(self.resource.data, self.immunization_data)
        
    def test_resource_validation(self):
        """Test resource validation."""
        # Valid resource
        self.assertTrue(self.resource.is_valid())
        
        # Invalid resource (missing required field)
        invalid_data = self.immunization_data.copy()
        del invalid_data["status"]
        invalid_resource = FHIRResource(invalid_data)
        self.assertFalse(invalid_resource.is_valid())
        
    def test_get_value(self):
        """Test getting values from the resource."""
        # Simple path
        self.assertEqual(self.resource.get_value("status"), "completed")
        
        # Nested path
        self.assertEqual(self.resource.get_value("vaccineCode.text"), "COVID-19 Vaccine")
        
        # Path with array index
        patient_ref = self.resource.get_value("patient.reference")
        self.assertEqual(patient_ref, "Patient/123")
        
        # Non-existent path
        self.assertIsNone(self.resource.get_value("nonexistent.path"))
        
        # Default value for non-existent path
        self.assertEqual(
            self.resource.get_value("nonexistent.path", default="default"),
            "default"
        )
        
    def test_set_value(self):
        """Test setting values in the resource."""
        # Simple path
        self.resource.set_value("status", "entered-in-error")
        self.assertEqual(self.resource.get_value("status"), "entered-in-error")
        
        # Nested path, existing
        self.resource.set_value("vaccineCode.text", "Updated Vaccine")
        self.assertEqual(self.resource.get_value("vaccineCode.text"), "Updated Vaccine")
        
        # Nested path, new
        self.resource.set_value("vaccineCode.coding.0.code", "123456")
        self.assertEqual(self.resource.get_value("vaccineCode.coding.0.code"), "123456")
        
    def test_to_json(self):
        """Test converting resource to JSON."""
        json_str = self.resource.to_json()
        data = json.loads(json_str)
        self.assertEqual(data["resourceType"], "Immunization")
        self.assertEqual(data["id"], "test-1")
        
    def test_from_json(self):
        """Test creating resource from JSON string."""
        json_str = json.dumps(self.immunization_data)
        resource = FHIRResource.from_json(json_str)
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.id, "test-1")


class FHIRClientTests(TestCase):
    """Test the FHIRClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="https://example.org/fhir"
        )
        self.client = FHIRClient(self.config)
        
    @mock.patch('integration.fhir.core.requests.get')
    def test_get_resource(self, mock_get):
        """Test getting a resource."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Patient",
            "id": "123",
            "name": [{"given": ["John"], "family": "Doe"}]
        }
        mock_get.return_value = mock_response
        
        # Test
        resource = self.client.get_resource("Patient", "123")
        self.assertEqual(resource.resource_type, "Patient")
        self.assertEqual(resource.id, "123")
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://example.org/fhir/Patient/123",
            headers=mock.ANY,
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.core.requests.post')
    def test_create_resource(self, mock_post):
        """Test creating a resource."""
        # Resource to create
        data = {
            "resourceType": "Patient",
            "name": [{"given": ["Jane"], "family": "Smith"}]
        }
        resource = FHIRResource(data)
        
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 201
        mock_response.json.return_value = {
            "resourceType": "Patient",
            "id": "456",
            "name": [{"given": ["Jane"], "family": "Smith"}]
        }
        mock_post.return_value = mock_response
        
        # Test
        created = self.client.create_resource(resource)
        self.assertEqual(created.resource_type, "Patient")
        self.assertEqual(created.id, "456")
        
        # Verify request
        mock_post.assert_called_once_with(
            "https://example.org/fhir/Patient",
            headers=mock.ANY,
            json=data,
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.core.requests.put')
    def test_update_resource(self, mock_put):
        """Test updating a resource."""
        # Resource to update
        data = {
            "resourceType": "Patient",
            "id": "123",
            "name": [{"given": ["John"], "family": "Doe"}],
            "gender": "male"
        }
        resource = FHIRResource(data)
        
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = data
        mock_put.return_value = mock_response
        
        # Test
        updated = self.client.update_resource(resource)
        self.assertEqual(updated.resource_type, "Patient")
        self.assertEqual(updated.id, "123")
        self.assertEqual(updated.get_value("gender"), "male")
        
        # Verify request
        mock_put.assert_called_once_with(
            "https://example.org/fhir/Patient/123",
            headers=mock.ANY,
            json=data,
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.core.requests.delete')
    def test_delete_resource(self, mock_delete):
        """Test deleting a resource."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 204
        mock_delete.return_value = mock_response
        
        # Test
        result = self.client.delete_resource("Patient", "123")
        self.assertTrue(result)
        
        # Verify request
        mock_delete.assert_called_once_with(
            "https://example.org/fhir/Patient/123",
            headers=mock.ANY,
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.core.requests.get')
    def test_search_resources(self, mock_get):
        """Test searching for resources."""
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
                        "id": "123",
                        "name": [{"given": ["John"], "family": "Doe"}]
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        params = {"family": "Doe", "_count": "10"}
        bundle = self.client.search_resources("Patient", params)
        
        self.assertEqual(bundle.resource_type, "Bundle")
        self.assertEqual(bundle.get_value("type"), "searchset")
        self.assertEqual(bundle.get_value("total"), 1)
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://example.org/fhir/Patient",
            headers=mock.ANY,
            params=params,
            timeout=mock.ANY
        )


if __name__ == '__main__':
    unittest.main()
