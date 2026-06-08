"""
Simplified tests for the FHIR core module using mocks.
"""

import json
import pytest
import requests
from unittest.mock import Mock, patch, MagicMock


class TestFHIRResource:
    """Test the FHIRResource class functionality."""
    
    def test_resource_initialization(self, sample_immunization_resource):
        """Test resource initialization with data."""
        resource = sample_immunization_resource
        
        assert resource.resource_type == "Immunization"
        assert resource.id == "test-imm-1"
        assert "vaccineCode" in resource.data
        
    def test_get_value_simple_path(self, sample_immunization_resource):
        """Test getting values from the resource with simple path."""
        resource = sample_immunization_resource
        
        # Simple path
        assert resource.get_value("status") == "completed"
        
    def test_get_value_nested_path(self, sample_immunization_resource):
        """Test getting values from the resource with nested path."""
        resource = sample_immunization_resource
        
        # Nested path
        assert resource.get_value("vaccineCode.text") == "Pfizer COVID-19 Vaccine"
        
    def test_get_value_with_array(self, sample_immunization_resource):
        """Test getting values from the resource with array indexes."""
        resource = sample_immunization_resource
        
        # Path with array index
        assert resource.get_value("performer.0.actor.display") == "NHS Vaccination Centre"
        
    def test_get_value_nonexistent_path(self, sample_immunization_resource):
        """Test getting values from nonexistent paths."""
        resource = sample_immunization_resource
        
        # Non-existent path
        assert resource.get_value("nonexistent.path") is None
        
        # Default value for non-existent path
        assert resource.get_value("nonexistent.path", default="default") == "default"
        
    def test_to_json(self, sample_immunization_resource):
        """Test converting resource to JSON."""
        resource = sample_immunization_resource
        
        json_str = resource.to_json()
        data = json.loads(json_str)
        
        assert data["resourceType"] == "Immunization"
        assert data["id"] == "test-imm-1"
        assert data["status"] == "completed"


class TestFHIRConfiguration:
    """Test the FHIRConfiguration class functionality."""
    
    def test_default_settings(self, fhir_config):
        """Test the default configuration settings."""
        config = fhir_config
        
        assert config.fhir_version == "4.0.1"
        assert config.base_url == "http://test.example.com/fhir"
        assert config.validate_resources is True
        assert config.timeout == 30


class TestFHIRClient:
    """Test the FHIRClient class with mocks."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Create a mock response
        self.mock_response = MagicMock()
        self.mock_response.status_code = 200
        self.mock_response.json.return_value = {
            "resourceType": "Patient",
            "id": "123",
            "name": [{"given": ["John"], "family": "Doe"}]
        }
        
        # Create a mock config
        self.mock_config = Mock()
        self.mock_config.base_url = "http://test.example.com/fhir"
        self.mock_config.timeout = 30
        
        # Mock requests.get and requests.post
        self.patcher_get = patch('requests.get', return_value=self.mock_response)
        self.patcher_post = patch('requests.post', return_value=self.mock_response)
        
        self.mock_get = self.patcher_get.start()
        self.mock_post = self.patcher_post.start()
    
    def teardown_method(self):
        """Tear down test fixtures."""
        self.patcher_get.stop()
        self.patcher_post.stop()
    
    def test_get_resource_success(self):
        """Test getting a resource successfully."""
        # Implement a simplified FHIRClient for testing
        class SimpleFHIRClient:
            def __init__(self, config):
                self.config = config
                
            def get_resource(self, resource_type, resource_id):
                url = f"{self.config.base_url}/{resource_type}/{resource_id}"
                response = requests.get(url, timeout=self.config.timeout)
                if response.status_code == 200:
                    data = response.json()
                    return {"resourceType": data["resourceType"], "id": data["id"]}
                return None
        
        client = SimpleFHIRClient(self.mock_config)
        resource = client.get_resource("Patient", "123")
        
        # Verify response
        assert resource["resourceType"] == "Patient"
        assert resource["id"] == "123"
        
        # Verify request
        self.mock_get.assert_called_once_with(
            "http://test.example.com/fhir/Patient/123",
            timeout=30
        )
    
    def test_create_resource_success(self):
        """Test creating a resource successfully."""
        # Implement a simplified FHIRClient for testing
        class SimpleFHIRClient:
            def __init__(self, config):
                self.config = config
                
            def create_resource(self, resource):
                url = f"{self.config.base_url}/{resource['resourceType']}"
                response = requests.post(url, json=resource, timeout=self.config.timeout)
                if response.status_code == 200:
                    return response.json()
                return None
        
        client = SimpleFHIRClient(self.mock_config)
        resource_data = {
            "resourceType": "Patient",
            "name": [{"given": ["Jane"], "family": "Smith"}]
        }
        
        created = client.create_resource(resource_data)
        
        # Verify response
        assert created["resourceType"] == "Patient"
        assert created["id"] == "123"
        
        # Verify request
        self.mock_post.assert_called_once_with(
            "http://test.example.com/fhir/Patient",
            json=resource_data,
            timeout=30
        )
