"""
Common test fixtures and configuration for the Pandemic Resilience System tests.
"""

import os
import json
import pytest
from unittest.mock import Mock, MagicMock

# Mock FHIR classes for testing without actual implementation
class MockFHIRResource:
    def __init__(self, data=None):
        self.data = data or {}
        self.resource_type = data.get('resourceType') if data else None
        self.id = data.get('id') if data else None
        
    def get_value(self, path, default=None):
        """Get a value from the resource using a dot-separated path."""
        parts = path.split('.')
        current = self.data
        
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            elif isinstance(current, list) and part.isdigit():
                # Handle array indexes
                index = int(part)
                if 0 <= index < len(current):
                    current = current[index]
                else:
                    return default
            else:
                return default
                
        return current
        
    def to_json(self):
        """Convert resource to JSON."""
        return json.dumps(self.data)


class MockFHIRConfiguration:
    def __init__(self, **kwargs):
        self.fhir_version = kwargs.get('fhir_version', '4.0.1')
        self.base_url = kwargs.get('base_url', 'http://test.example.com/fhir')
        self.validate_resources = kwargs.get('validate_resources', True)
        self.timeout = kwargs.get('timeout', 30)


@pytest.fixture
def test_user():
    """Create a mock test user."""
    user = Mock()
    user.username = 'testuser'
    user.email = 'test@example.com'
    user.password = 'testpassword'
    return user


@pytest.fixture
def admin_user():
    """Create a mock admin user."""
    user = Mock()
    user.username = 'admin'
    user.email = 'admin@example.com'
    user.password = 'adminpassword'
    user.is_staff = True
    user.is_superuser = True
    return user


@pytest.fixture
def api_key(test_user):
    """Create a mock API key."""
    key = Mock()
    key.user = test_user
    key.name = 'Test API Key'
    key.key = 'test-api-key-12345'
    key.is_active = True
    return key


@pytest.fixture
def api_client(api_key):
    """Create a mock API client."""
    client = Mock()
    client.credentials = Mock()
    return client


@pytest.fixture
def fhir_config():
    """Create a test FHIR configuration."""
    return MockFHIRConfiguration(
        fhir_version="4.0.1",
        base_url="http://test.example.com/fhir"
    )


@pytest.fixture
def sample_patient_resource():
    """Create a sample FHIR Patient resource."""
    data = {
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
    return MockFHIRResource(data)


@pytest.fixture
def sample_immunization_resource():
    """Create a sample FHIR Immunization resource."""
    data = {
        "resourceType": "Immunization",
        "id": "test-imm-1",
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
            ],
            "text": "Left Arm"
        },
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
    return MockFHIRResource(data)


@pytest.fixture
def sample_vaccination_data():
    """Create sample vaccination data in internal format."""
    return {
        "patient_id": "test-patient-1",
        "vaccine_name": "Pfizer COVID-19 Vaccine",
        "vaccine_code": "39114911000001105",
        "vaccine_system": "http://snomed.info/sct",
        "date_administered": "2023-01-15T10:30:00Z",
        "lot_number": "EX9283",
        "dose_number": 1,
        "site": "Left Arm",
        "performer": "NHS Vaccination Centre",
        "status": "completed"
    }


@pytest.fixture
def load_test_data():
    """Load test data from JSON fixtures."""
    def _load_data(fixture_name):
        fixture_path = os.path.join(
            os.path.dirname(__file__), 
            'fixtures', 
            f'{fixture_name}.json'
        )
        try:
            with open(fixture_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            # Return a simple fixture for testing if file not found
            if fixture_name == 'patients':
                return [sample_patient_resource().data]
            elif fixture_name == 'immunizations':
                return [sample_immunization_resource().data]
            else:
                return []
    return _load_data
