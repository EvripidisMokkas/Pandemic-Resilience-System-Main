"""
Unit tests for the mobile API views.
"""

import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from api.models import APIKey

User = get_user_model()


class MobileAPITestCase(TestCase):
    """Base test case for Mobile API tests."""
    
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
            name='Test Mobile API Key',
            key='test-mobile-api-key-12345',
            is_active=True
        )
        
        # Set up API client
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.api_key.key}')
        
        # Sample vaccination record
        self.vaccination_data = {
            "vaccine_name": "COVID-19 mRNA Vaccine",
            "vaccine_code": "39114911000001105",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "ABC123",
            "dose_number": 1,
            "site": "Left Arm",
            "provider": "NHS Vaccination Centre",
            "status": "completed"
        }


class VaccinationRecordAPITests(MobileAPITestCase):
    """Tests for the Vaccination Record API endpoints."""
    
    def test_list_vaccination_records(self):
        """Test listing vaccination records."""
        url = reverse('api:mobile:vaccination-records-list')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('results', response.data)
        
    def test_create_vaccination_record(self):
        """Test creating a vaccination record."""
        url = reverse('api:mobile:vaccination-records-list')
        response = self.client.post(url, self.vaccination_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['vaccine_name'], 'COVID-19 mRNA Vaccine')
        self.assertEqual(response.data['vaccine_code'], '39114911000001105')
        
    def test_get_vaccination_record(self):
        """Test retrieving a specific vaccination record."""
        # First create a record
        create_url = reverse('api:mobile:vaccination-records-list')
        create_response = self.client.post(create_url, self.vaccination_data, format='json')
        record_id = create_response.data['id']
        
        # Then retrieve it
        url = reverse('api:mobile:vaccination-records-detail', args=[record_id])
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], record_id)
        
    def test_update_vaccination_record(self):
        """Test updating a vaccination record."""
        # First create a record
        create_url = reverse('api:mobile:vaccination-records-list')
        create_response = self.client.post(create_url, self.vaccination_data, format='json')
        record_id = create_response.data['id']
        
        # Update data
        update_data = self.vaccination_data.copy()
        update_data['site'] = 'Right Arm'
        
        # Update the record
        url = reverse('api:mobile:vaccination-records-detail', args=[record_id])
        response = self.client.put(url, update_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['site'], 'Right Arm')
        
    def test_delete_vaccination_record(self):
        """Test deleting a vaccination record."""
        # First create a record
        create_url = reverse('api:mobile:vaccination-records-list')
        create_response = self.client.post(create_url, self.vaccination_data, format='json')
        record_id = create_response.data['id']
        
        # Delete the record
        url = reverse('api:mobile:vaccination-records-detail', args=[record_id])
        response = self.client.delete(url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        
        # Verify it's gone
        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, status.HTTP_404_NOT_FOUND)


class NotificationAPITests(MobileAPITestCase):
    """Tests for the notification API endpoints."""
    
    def setUp(self):
        """Set up test environment."""
        super().setUp()
        
        # Sample push subscription
        self.subscription_data = {
            "endpoint": "https://fcm.googleapis.com/fcm/send/test-endpoint",
            "keys": {
                "p256dh": "test-p256dh-key",
                "auth": "test-auth-key"
            }
        }
        
    def test_register_push_subscription(self):
        """Test registering a push subscription."""
        url = reverse('api:mobile:push-register')
        response = self.client.post(url, self.subscription_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('id', response.data)
        
    def test_update_push_subscription(self):
        """Test updating a push subscription."""
        # First create a subscription
        create_url = reverse('api:mobile:push-register')
        create_response = self.client.post(create_url, self.subscription_data, format='json')
        sub_id = create_response.data['id']
        
        # Update data
        update_data = self.subscription_data.copy()
        update_data['endpoint'] = "https://fcm.googleapis.com/fcm/send/updated-endpoint"
        
        # Update the subscription
        url = reverse('api:mobile:push-update', args=[sub_id])
        response = self.client.put(url, update_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['endpoint'], update_data['endpoint'])
        
    def test_delete_push_subscription(self):
        """Test deleting a push subscription."""
        # First create a subscription
        create_url = reverse('api:mobile:push-register')
        create_response = self.client.post(create_url, self.subscription_data, format='json')
        sub_id = create_response.data['id']
        
        # Delete the subscription
        url = reverse('api:mobile:push-unregister', args=[sub_id])
        response = self.client.delete(url)
        
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)


class SynchronizationAPITests(MobileAPITestCase):
    """Tests for the data synchronization API endpoints."""
    
    def setUp(self):
        """Set up test environment."""
        super().setUp()
        
        # Sample offline changes
        self.sync_data = {
            "timestamp": "2023-05-25T10:30:00Z",
            "device_id": "test-device-123",
            "changes": [
                {
                    "type": "vaccination_record",
                    "action": "create",
                    "data": self.vaccination_data,
                    "client_id": "temp-id-123"
                }
            ]
        }
        
    def test_sync_changes(self):
        """Test synchronizing changes from a mobile device."""
        url = reverse('api:mobile:sync')
        response = self.client.post(url, self.sync_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('processed', response.data)
        self.assertIn('conflicts', response.data)
        self.assertEqual(len(response.data['processed']), 1)
        
    def test_get_server_changes(self):
        """Test getting changes from the server."""
        url = reverse('api:mobile:changes')
        response = self.client.get(url, {'since': '2023-01-01T00:00:00Z'})
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('timestamp', response.data)
        self.assertIn('changes', response.data)
        
    def test_resolve_conflict(self):
        """Test resolving a sync conflict."""
        # First create a conflict by syncing
        sync_url = reverse('api:mobile:sync')
        sync_response = self.client.post(sync_url, self.sync_data, format='json')
        
        # If there's a conflict, resolve it
        if sync_response.data['conflicts']:
            conflict = sync_response.data['conflicts'][0]
            
            resolve_data = {
                "conflict_id": conflict['id'],
                "resolution": "client",  # Prefer client version
                "data": self.vaccination_data
            }
            
            url = reverse('api:mobile:resolve-conflict')
            response = self.client.post(url, resolve_data, format='json')
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertIn('resolved', response.data)
            self.assertTrue(response.data['resolved'])


class OfflineCapabilityTests(MobileAPITestCase):
    """Tests for the offline capability features."""
    
    def test_get_sync_metadata(self):
        """Test getting synchronization metadata."""
        url = reverse('api:mobile:sync-metadata')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('last_sync', response.data)
        self.assertIn('sync_token', response.data)
        
    def test_offline_mode_header(self):
        """Test offline mode header processing."""
        url = reverse('api:mobile:vaccination-records-list')
        
        # Test with offline mode header
        response = self.client.get(
            url,
            HTTP_X_OFFLINE_MODE='true'
        )
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('X-Offline-Data', response.headers)
        
    def test_bulk_data_download(self):
        """Test bulk data download for offline use."""
        url = reverse('api:mobile:bulk-download')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('vaccination_records', response.data)
        self.assertIn('notifications', response.data)
        self.assertIn('user_profile', response.data)


class PushNotificationTests(MobileAPITestCase):
    """Tests for the push notification functionality."""
    
    def test_send_test_notification(self):
        """Test sending a test notification."""
        # First register a subscription
        sub_data = {
            "endpoint": "https://fcm.googleapis.com/fcm/send/test-endpoint",
            "keys": {
                "p256dh": "test-p256dh-key",
                "auth": "test-auth-key"
            }
        }
        
        register_url = reverse('api:mobile:push-register')
        self.client.post(register_url, sub_data, format='json')
        
        # Send test notification
        url = reverse('api:mobile:send-test-notification')
        response = self.client.post(url)
        
        # We expect a 202 Accepted since actual delivery is async
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        
    def test_notification_preferences(self):
        """Test updating notification preferences."""
        preferences = {
            "vaccination_reminders": True,
            "appointment_notifications": True,
            "system_updates": False,
            "quiet_hours": {
                "enabled": True,
                "start": "22:00",
                "end": "08:00"
            }
        }
        
        url = reverse('api:mobile:notification-preferences')
        response = self.client.put(url, preferences, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['vaccination_reminders'], True)
        self.assertEqual(response.data['system_updates'], False)
        
        # Get preferences
        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, status.HTTP_200_OK)
        self.assertEqual(get_response.data['vaccination_reminders'], True)
        self.assertEqual(get_response.data['system_updates'], False)
