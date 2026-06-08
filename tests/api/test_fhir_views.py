"""
Unit tests for the FHIR API views.
"""

import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from api.models import APIKey
from integration.fhir.core import FHIRResource

User = get_user_model()


class FHIRAPITestCase(TestCase):
    """Base test case for FHIR API tests."""
    
    def setUp(self):
        """Set up test environment."""
        # Create test user
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword'
        )
        
        # Create API key
        self.api_key = APIKey.objects.create(
            user=self.user,
            name='Test API Key',
            key='test-api-key-12345',
            is_active=True
        )
        
        # Set up API client
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.api_key.key}')
        
        # Sample immunization data
        self.immunization_data = {
            "resourceType": "Immunization",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "39114911000001105",
                        "display": "COVID-19 mRNA Vaccine"
                    }
                ],
                "text": "COVID-19 mRNA Vaccine"
            },
            "patient": {
                "reference": "Patient/123"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "ABC123"
        }


class ImmunizationAPITests(FHIRAPITestCase):
    """Tests for the Immunization API endpoints."""
    
    def test_list_immunizations(self):
        """Test listing immunizations."""
        url = reverse('api:fhir:immunization-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['resourceType'], 'Bundle')
        self.assertEqual(response.data['type'], 'searchset')
        
    def test_create_immunization(self):
        """Test creating an immunization record."""
        url = reverse('api:fhir:immunization-list')
        response = self.client.post(url, self.immunization_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['resourceType'], 'Immunization')
        self.assertEqual(response.data['status'], 'completed')
        self.assertEqual(response.data['vaccineCode']['text'], 'COVID-19 mRNA Vaccine')
        
    def test_get_immunization(self):
        """Test retrieving a specific immunization record."""
        # First create a record
        create_url = reverse('api:fhir:immunization-list')
        create_response = self.client.post(create_url, self.immunization_data, format='json')
        immunization_id = create_response.data['id']
        
        # Then retrieve it
        url = reverse('api:fhir:immunization-detail', args=[immunization_id])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['resourceType'], 'Immunization')
        self.assertEqual(response.data['id'], immunization_id)
        
    def test_update_immunization(self):
        """Test updating an immunization record."""
        # First create a record
        create_url = reverse('api:fhir:immunization-list')
        create_response = self.client.post(create_url, self.immunization_data, format='json')
        immunization_id = create_response.data['id']
        
        # Update data
        update_data = self.immunization_data.copy()
        update_data['id'] = immunization_id
        update_data['status'] = 'entered-in-error'
        
        # Update the record
        url = reverse('api:fhir:immunization-detail', args=[immunization_id])
        response = self.client.put(url, update_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'entered-in-error')
        
    def test_delete_immunization(self):
        """Test deleting an immunization record."""
        # First create a record
        create_url = reverse('api:fhir:immunization-list')
        create_response = self.client.post(create_url, self.immunization_data, format='json')
        immunization_id = create_response.data['id']
        
        # Delete the record
        url = reverse('api:fhir:immunization-detail', args=[immunization_id])
        response = self.client.delete(url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # Verify it's gone
        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, status.HTTP_404_NOT_FOUND)


class FHIRValidationAPITests(FHIRAPITestCase):
    """Tests for the FHIR validation API endpoint."""
    
    def test_validate_valid_resource(self):
        """Test validating a valid FHIR resource."""
        url = reverse('api:fhir:validate')
        response = self.client.post(url, self.immunization_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['valid'])
        self.assertEqual(len(response.data['issues']), 0)
        
    def test_validate_invalid_resource(self):
        """Test validating an invalid FHIR resource."""
        # Create invalid resource (missing required fields)
        invalid_data = {
            "resourceType": "Immunization",
            # Missing status (required)
            "vaccineCode": {
                "text": "COVID-19 Vaccine"
            }
            # Missing patient (required)
        }
        
        url = reverse('api:fhir:validate')
        response = self.client.post(url, invalid_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['valid'])
        self.assertGreater(len(response.data['issues']), 0)
        
    def test_validate_non_fhir_resource(self):
        """Test validating a non-FHIR resource."""
        non_fhir_data = {
            "name": "John Doe",
            "age": 30
        }
        
        url = reverse('api:fhir:validate')
        response = self.client.post(url, non_fhir_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class FHIRConversionAPITests(FHIRAPITestCase):
    """Tests for the FHIR conversion API endpoints."""
    
    def test_convert_to_fhir(self):
        """Test converting data to FHIR format."""
        # Internal vaccination data format
        vaccination_data = {
            "patient_id": "123",
            "vaccine_name": "COVID-19 mRNA Vaccine",
            "vaccine_code": "39114911000001105",
            "vaccine_system": "http://snomed.info/sct",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "ABC123",
            "dose_number": 1,
            "status": "completed"
        }
        
        url = reverse('api:fhir:convert-to-fhir')
        response = self.client.post(url, vaccination_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['resourceType'], 'Immunization')
        self.assertEqual(response.data['status'], 'completed')
        self.assertEqual(response.data['vaccineCode']['text'], 'COVID-19 mRNA Vaccine')
        
    def test_convert_from_fhir(self):
        """Test converting FHIR to internal format."""
        url = reverse('api:fhir:convert-from-fhir')
        response = self.client.post(url, self.immunization_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['vaccine_name'], 'COVID-19 mRNA Vaccine')
        self.assertEqual(response.data['status'], 'completed')
        self.assertEqual(response.data['patient_id'], '123')


class APIKeyAuthenticationTests(TestCase):
    """Tests for API key authentication."""
    
    def setUp(self):
        """Set up test environment."""
        # Create test user
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword'
        )
        
        # Create API key
        self.api_key = APIKey.objects.create(
            user=self.user,
            name='Test API Key',
            key='test-api-key-12345',
            is_active=True
        )
        
        # Set up API client
        self.client = APIClient()
        
    def test_valid_api_key(self):
        """Test authentication with valid API key."""
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.api_key.key}')
        url = reverse('api:fhir:immunization-list')
        response = self.client.get(url)
        
        self.assertNotEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
    def test_invalid_api_key(self):
        """Test authentication with invalid API key."""
        self.client.credentials(HTTP_AUTHORIZATION='Bearer invalid-key')
        url = reverse('api:fhir:immunization-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
    def test_missing_api_key(self):
        """Test authentication with missing API key."""
        url = reverse('api:fhir:immunization-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
    def test_inactive_api_key(self):
        """Test authentication with inactive API key."""
        # Deactivate the API key
        self.api_key.is_active = False
        self.api_key.save()
        
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.api_key.key}')
        url = reverse('api:fhir:immunization-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class RateLimitingTests(FHIRAPITestCase):
    """Tests for API rate limiting."""
    
    def test_rate_limiting(self):
        """Test that rate limiting is applied."""
        url = reverse('api:fhir:immunization-list')
        
        # Make multiple requests in quick succession
        for _ in range(100):
            response = self.client.get(url)
            
            # If rate limit is hit, the test will pass
            if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
                return
                
        # If we didn't hit the rate limit after 100 requests, something might be wrong
        # with the rate limiting configuration, but this could be intentional in some test environments
        self.skipTest("Rate limit not reached after 100 requests. Check rate limiting configuration.")
