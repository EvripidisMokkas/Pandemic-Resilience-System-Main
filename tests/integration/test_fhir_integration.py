"""
Integration tests for the FHIR integration functionality.
Tests the complete flow from data input to processing.
"""

import os
import json
import unittest
from unittest import mock
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from integration.fhir.core import FHIRResource, FHIRConfiguration
from integration.fhir.validator import FHIRValidator
from integration.fhir.converter import VaccinationConverter
from integration.fhir.nhs import NHSFHIRClient
from integration.fhir.us_cdc import USCDCFHIRClient
from integration.fhir.eu_dcc import EUDCCFHIRClient
from integration.fhir.aus_mhr import AusMHRFHIRClient

User = get_user_model()


class FHIRIntegrationTestCase(TestCase):
    """Base test case for FHIR integration tests."""
    
    def setUp(self):
        """Set up test environment."""
        self.client = Client()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword'
        )
        self.client.login(username='testuser', password='testpassword')
        
        # Load test fixtures
        fixture_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'fixtures',
            'immunizations.json'
        )
        with open(fixture_path, 'r') as f:
            self.immunization_fixtures = json.load(f)


class VaccinationRecordIntegrationTests(FHIRIntegrationTestCase):
    """Test the end-to-end flow for vaccination records."""
    
    @mock.patch('integration.fhir.core.FHIRClient.get_resource')
    def test_vaccination_record_upload_flow(self, mock_get_resource):
        """Test the complete flow of uploading and processing a vaccination record."""
        # Mock the FHIR resource retrieval
        mock_response = FHIRResource(self.immunization_fixtures[0])
        mock_get_resource.return_value = mock_response
        
        # Test uploading a FHIR vaccination record
        url = reverse('upload_vaccination_record')
        with open(os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'fixtures',
            'sample_immunization.json'
        ), 'rb') as f:
            response = self.client.post(url, {
                'record_type': 'fhir',
                'record_file': f,
                'consent': True
            })
        
        # Verify successful upload and redirect
        self.assertEqual(response.status_code, 302)  # Redirect on success
        
        # Now check the vaccination record was created properly
        record_url = reverse('vaccination_record_detail', args=[1])  # Assuming ID 1
        response = self.client.get(record_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Pfizer COVID-19 Vaccine')
        
    @mock.patch('integration.fhir.nhs.NHSFHIRClient.get_immunizations_by_nhs_number')
    def test_nhs_integration_flow(self, mock_get_immunizations):
        """Test the integration with NHS FHIR."""
        # Mock the NHS immunization retrieval
        mock_immunizations = [FHIRResource(self.immunization_fixtures[0])]
        mock_get_immunizations.return_value = mock_immunizations
        
        # Test retrieving NHS vaccination records
        url = reverse('fetch_nhs_records')
        response = self.client.post(url, {
            'nhs_number': '9000000009',
            'consent': True
        })
        
        # Verify successful fetch and redirect
        self.assertEqual(response.status_code, 302)  # Redirect on success
        
        # Now check the vaccination record was created properly
        record_url = reverse('vaccination_records')
        response = self.client.get(record_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Pfizer COVID-19 Vaccine')


class APIIntegrationTests(FHIRIntegrationTestCase):
    """Test the integration between the API and FHIR components."""
    
    def setUp(self):
        """Set up test environment."""
        super().setUp()
        
        # Set up API client
        from rest_framework.test import APIClient
        from api.models import APIKey
        
        self.api_key = APIKey.objects.create(
            user=self.user,
            name='Test API Key',
            key='test-api-key-12345',
            is_active=True
        )
        
        self.api_client = APIClient()
        self.api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.api_key.key}')
        
    def test_fhir_api_validation_flow(self):
        """Test the API flow for FHIR validation."""
        # Create a valid FHIR resource
        valid_resource = self.immunization_fixtures[0]
        
        # Test the validation endpoint
        url = reverse('api:fhir:validate')
        response = self.api_client.post(url, valid_resource, format='json')
        
        # Verify validation success
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['valid'])
        
        # Now test with an invalid resource
        invalid_resource = {
            "resourceType": "Immunization",
            # Missing required fields
        }
        
        response = self.api_client.post(url, invalid_resource, format='json')
        
        # Verify validation failure
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['valid'])
        self.assertGreater(len(response.data['issues']), 0)
        
    def test_fhir_api_conversion_flow(self):
        """Test the API flow for FHIR conversion."""
        # Internal vaccination data
        vaccination_data = {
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
        
        # Test the conversion endpoint
        url = reverse('api:fhir:convert-to-fhir')
        response = self.api_client.post(url, vaccination_data, format='json')
        
        # Verify conversion success
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['resourceType'], 'Immunization')
        self.assertEqual(response.data['status'], 'completed')
        self.assertEqual(response.data['vaccineCode']['text'], 'Pfizer COVID-19 Vaccine')
        
        # Now convert from FHIR to internal format
        fhir_resource = response.data
        
        url = reverse('api:fhir:convert-from-fhir')
        response = self.api_client.post(url, fhir_resource, format='json')
        
        # Verify conversion back to internal format
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['vaccine_name'], 'Pfizer COVID-19 Vaccine')
        self.assertEqual(response.data['dose_number'], 1)


class MobileIntegrationTests(FHIRIntegrationTestCase):
    """Test the integration between mobile components and FHIR."""
    
    def setUp(self):
        """Set up test environment."""
        super().setUp()
        
        # Set up API client
        from rest_framework.test import APIClient
        from api.models import APIKey
        
        self.api_key = APIKey.objects.create(
            user=self.user,
            name='Test Mobile API Key',
            key='test-mobile-api-key-12345',
            is_active=True
        )
        
        self.api_client = APIClient()
        self.api_client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.api_key.key}')
        
    def test_mobile_vaccination_sync_flow(self):
        """Test the mobile synchronization flow for vaccination records."""
        # Create offline changes
        sync_data = {
            "timestamp": "2023-05-25T10:30:00Z",
            "device_id": "test-device-123",
            "changes": [
                {
                    "type": "vaccination_record",
                    "action": "create",
                    "data": {
                        "vaccine_name": "Pfizer COVID-19 Vaccine",
                        "vaccine_code": "39114911000001105",
                        "date_administered": "2023-01-15T10:30:00Z",
                        "lot_number": "EX9283",
                        "dose_number": 1,
                        "site": "Left Arm",
                        "provider": "NHS Vaccination Centre",
                        "status": "completed"
                    },
                    "client_id": "temp-id-123"
                }
            ]
        }
        
        # Test the sync endpoint
        url = reverse('api:mobile:sync')
        response = self.api_client.post(url, sync_data, format='json')
        
        # Verify sync success
        self.assertEqual(response.status_code, 200)
        self.assertIn('processed', response.data)
        self.assertEqual(len(response.data['processed']), 1)
        
        # Now check the vaccination record is accessible via the API
        record_url = reverse('api:mobile:vaccination-records-list')
        response = self.api_client.get(record_url)
        
        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.data['results']), 0)
        self.assertEqual(response.data['results'][0]['vaccine_name'], 'Pfizer COVID-19 Vaccine')


class SDKIntegrationTests(TestCase):
    """Test the integration with the Python SDK."""
    
    @mock.patch('requests.post')
    @mock.patch('requests.get')
    def test_sdk_vaccination_flow(self, mock_get, mock_post):
        """Test the SDK flow for managing vaccination records."""
        # Import the SDK client
        from sdk.python.prs_client.client import PRSClient
        from sdk.python.prs_client.fhir.client import FHIRClient
        
        # Mock responses
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "results": [
                {
                    "id": 1,
                    "vaccine_name": "Pfizer COVID-19 Vaccine",
                    "date_administered": "2023-01-15T10:30:00Z",
                    "dose_number": 1
                }
            ]
        }
        
        mock_post.return_value.status_code = 201
        mock_post.return_value.json.return_value = {
            "id": 2,
            "vaccine_name": "Moderna COVID-19 Vaccine",
            "vaccine_code": "207",
            "date_administered": "2023-02-15T10:30:00Z",
            "lot_number": "MOD12345",
            "dose_number": 1
        }
        
        # Initialize the SDK client
        client = PRSClient(
            api_url="https://api.example.com",
            api_key="test-sdk-api-key"
        )
        
        # Get vaccination records
        records = client.get_vaccination_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['vaccine_name'], 'Pfizer COVID-19 Vaccine')
        
        # Create a new vaccination record
        new_record = {
            "vaccine_name": "Moderna COVID-19 Vaccine",
            "vaccine_code": "207",
            "date_administered": "2023-02-15T10:30:00Z",
            "lot_number": "MOD12345",
            "dose_number": 1
        }
        
        created_record = client.create_vaccination_record(new_record)
        self.assertEqual(created_record['id'], 2)
        self.assertEqual(created_record['vaccine_name'], 'Moderna COVID-19 Vaccine')
        
        # Test FHIR client in SDK
        fhir_client = FHIRClient(client)
        
        # Mock FHIR conversion response
        mock_post.return_value.json.return_value = {
            "resourceType": "Immunization",
            "id": "2",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://hl7.org/fhir/sid/cvx",
                        "code": "207",
                        "display": "COVID-19 mRNA Vaccine"
                    }
                ],
                "text": "Moderna COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/1"
            },
            "occurrenceDateTime": "2023-02-15T10:30:00Z",
            "lotNumber": "MOD12345"
        }
        
        # Convert to FHIR
        fhir_resource = fhir_client.convert_to_fhir(new_record)
        self.assertEqual(fhir_resource['resourceType'], 'Immunization')
        self.assertEqual(fhir_resource['vaccineCode']['text'], 'Moderna COVID-19 Vaccine')


class CountrySpecificIntegrationTests(TestCase):
    """Test the integration between different country-specific modules."""
    
    def test_cross_converter_compatibility(self):
        """Test that different country converters can handle each other's data."""
        # Create configuration
        config = FHIRConfiguration()
        
        # Create converters
        from integration.fhir.nhs import NHSVaccinationConverter
        from integration.fhir.us_cdc import USCDCVaccinationConverter
        from integration.fhir.eu_dcc import EUDCCVaccinationConverter
        from integration.fhir.aus_mhr import AusMHRVaccinationConverter
        
        nhs_converter = NHSVaccinationConverter(config)
        cdc_converter = USCDCVaccinationConverter(config)
        eu_converter = EUDCCVaccinationConverter(config)
        aus_converter = AusMHRVaccinationConverter(config)
        
        # Base vaccination data
        base_data = {
            "patient_id": "test-patient-1",
            "vaccine_name": "COVID-19 Vaccine",
            "date_administered": "2023-01-15T10:30:00Z",
            "status": "completed"
        }
        
        # Convert using each converter
        nhs_resource = nhs_converter.to_fhir(base_data)
        cdc_resource = cdc_converter.to_fhir(base_data)
        eu_resource = eu_converter.to_fhir(base_data)
        aus_resource = aus_converter.to_fhir(base_data)
        
        # Verify all resources are valid immunizations
        self.assertEqual(nhs_resource.resource_type, "Immunization")
        self.assertEqual(cdc_resource.resource_type, "Immunization")
        self.assertEqual(eu_resource.resource_type, "Immunization")
        self.assertEqual(aus_resource.resource_type, "Immunization")
        
        # Now try converting between formats
        # NHS -> CDC
        nhs_data = nhs_converter.from_fhir(nhs_resource)
        cdc_resource_from_nhs = cdc_converter.to_fhir(nhs_data)
        self.assertEqual(cdc_resource_from_nhs.resource_type, "Immunization")
        self.assertEqual(cdc_resource_from_nhs.get_value("status"), "completed")
        
        # CDC -> EU
        cdc_data = cdc_converter.from_fhir(cdc_resource)
        eu_resource_from_cdc = eu_converter.to_fhir(cdc_data)
        self.assertEqual(eu_resource_from_cdc.resource_type, "Immunization")
        self.assertEqual(eu_resource_from_cdc.get_value("status"), "completed")
        
        # EU -> AUS
        eu_data = eu_converter.from_fhir(eu_resource)
        aus_resource_from_eu = aus_converter.to_fhir(eu_data)
        self.assertEqual(aus_resource_from_eu.resource_type, "Immunization")
        self.assertEqual(aus_resource_from_eu.get_value("status"), "completed")
        
        # AUS -> NHS
        aus_data = aus_converter.from_fhir(aus_resource)
        nhs_resource_from_aus = nhs_converter.to_fhir(aus_data)
        self.assertEqual(nhs_resource_from_aus.resource_type, "Immunization")
        self.assertEqual(nhs_resource_from_aus.get_value("status"), "completed")


if __name__ == '__main__':
    unittest.main()
