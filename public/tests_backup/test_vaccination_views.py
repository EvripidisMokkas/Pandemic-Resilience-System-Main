from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import datetime, timedelta
import uuid

from public.models import (
    FamilyMember,
    FamilyVaccinationRecord,
    VaccinationCertificate,
    VaccinationSchedule,
    VaccinationReminder,
    VaccinationVerification
)

User = get_user_model()

class VaccinationViewsTest(TestCase):
    """Test case for the vaccination management views."""
    
    def setUp(self):
        """Set up test data."""
        # Create a test user and log in
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword'
        )
        self.client = Client()
        self.client.login(username='testuser', password='testpassword')
        
        # Create a family member
        self.family_member = FamilyMember.objects.create(
            user=self.user,
            first_name='John',
            last_name='Doe',
            date_of_birth=datetime(1990, 1, 1).date(),
            relationship='self',
            national_id='12345678901',
            health_insurance_number='ABC123456789'
        )
        
        # Create a vaccination record
        self.vaccination_record = FamilyVaccinationRecord.objects.create(
            family_member=self.family_member,
            vaccine_name='COVID-19',
            vaccine_type='mRNA',
            date_administered=timezone.now().date(),
            dose_number=1,
            administered_by='Dr. Smith',
            healthcare_provider='General Hospital',
            batch_number='BX12345',
            verified=True,
            verification_date=timezone.now()
        )
        
        # Create a vaccination schedule
        self.vaccination_schedule = VaccinationSchedule.objects.create(
            family_member=self.family_member,
            vaccine_name='COVID-19',
            vaccine_type='mRNA',
            dose_number=2,
            scheduled_date=timezone.now().date() + timedelta(days=30),
            notes='Booster dose'
        )
        
        # Create a vaccination certificate
        self.certificate = VaccinationCertificate.objects.create(
            vaccination_record=self.vaccination_record,
            certificate_number='TEST1234',
            expiry_date=timezone.now() + timedelta(days=365),
            status='active'
        )
        
        # Create a vaccination reminder
        self.reminder = VaccinationReminder.objects.create(
            family_member=self.family_member,
            vaccination_schedule=self.vaccination_schedule,
            reminder_date=timezone.now().date() + timedelta(days=27),
            notification_method='email'
        )
    
    def test_vaccination_management_view(self):
        """Test the main vaccination management view."""
        url = reverse('public:vaccination_management')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/vaccination_management.html')
        self.assertContains(response, 'Vaccination Management')
        self.assertContains(response, self.family_member.first_name)
    
    def test_vaccination_records_view(self):
        """Test the vaccination records view."""
        url = reverse('public:vaccination_records')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/vaccination_records.html')
        self.assertContains(response, 'Vaccination Records')
        self.assertContains(response, self.vaccination_record.vaccine_name)
    
    def test_add_vaccination_record_view(self):
        """Test the add vaccination record view and form submission."""
        url = reverse('public:add_vaccination_record')
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/add_vaccination_record.html')
        
        # Test POST request with valid data
        post_data = {
            'family_member': self.family_member.id,
            'vaccine_name': 'Influenza',
            'vaccine_type': 'Inactivated',
            'date_administered': timezone.now().date(),
            'dose_number': 1,
            'administered_by': 'Dr. Johnson',
            'healthcare_provider': 'City Clinic',
            'batch_number': 'INF2023-45',
            'notes': 'Annual flu shot'
        }
        
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the record was created
        self.assertTrue(FamilyVaccinationRecord.objects.filter(vaccine_name='Influenza').exists())
    
    def test_edit_vaccination_record_view(self):
        """Test the edit vaccination record view and form submission."""
        url = reverse('public:edit_vaccination_record', args=[self.vaccination_record.id])
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/edit_vaccination_record.html')
        self.assertContains(response, self.vaccination_record.vaccine_name)
        
        # Test POST request with valid data
        post_data = {
            'family_member': self.family_member.id,
            'vaccine_name': 'COVID-19 Updated',
            'vaccine_type': 'mRNA',
            'date_administered': self.vaccination_record.date_administered,
            'dose_number': 1,
            'administered_by': 'Dr. Smith',
            'healthcare_provider': 'General Hospital Updated',
            'batch_number': 'BX12345',
            'notes': 'Updated notes'
        }
        
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the record was updated
        self.vaccination_record.refresh_from_db()
        self.assertEqual(self.vaccination_record.vaccine_name, 'COVID-19 Updated')
        self.assertEqual(self.vaccination_record.healthcare_provider, 'General Hospital Updated')
        self.assertEqual(self.vaccination_record.notes, 'Updated notes')
    
    def test_vaccination_schedules_view(self):
        """Test the vaccination schedules view."""
        url = reverse('public:vaccination_schedules')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/vaccination_schedules.html')
        self.assertContains(response, 'Vaccination Schedules')
        self.assertContains(response, self.vaccination_schedule.vaccine_name)
    
    def test_add_vaccination_schedule_view(self):
        """Test the add vaccination schedule view and form submission."""
        url = reverse('public:add_vaccination_schedule')
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/add_vaccination_schedule.html')
        
        # Test POST request with valid data
        future_date = timezone.now().date() + timedelta(days=60)
        post_data = {
            'family_member': self.family_member.id,
            'vaccine_name': 'Hepatitis B',
            'vaccine_type': 'Recombinant',
            'dose_number': 1,
            'scheduled_date': future_date,
            'notes': 'First dose of series'
        }
        
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the schedule was created
        self.assertTrue(VaccinationSchedule.objects.filter(vaccine_name='Hepatitis B').exists())
    
    def test_mark_schedule_completed_view(self):
        """Test the mark schedule completed view and form submission."""
        url = reverse('public:mark_schedule_completed', args=[self.vaccination_schedule.id])
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/mark_schedule_completed.html')
        self.assertContains(response, self.vaccination_schedule.vaccine_name)
        
        # Test POST request with 'no_record' method
        post_data = {
            'completion_method': 'no_record'
        }
        
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the schedule was marked as completed
        self.vaccination_schedule.refresh_from_db()
        self.assertTrue(self.vaccination_schedule.completed)
    
    def test_vaccination_reminders_view(self):
        """Test the vaccination reminders view."""
        url = reverse('public:vaccination_reminders')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/vaccination_reminders.html')
        self.assertContains(response, 'Vaccination Reminders')
        self.assertContains(response, self.vaccination_schedule.vaccine_name)
    
    def test_add_vaccination_reminder_view(self):
        """Test the add vaccination reminder view and form submission."""
        url = reverse('public:add_vaccination_reminder')
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/add_vaccination_reminder.html')
        
        # Test POST request with valid data
        reminder_date = timezone.now().date() + timedelta(days=25)
        post_data = {
            'family_member': self.family_member.id,
            'vaccination_schedule': self.vaccination_schedule.id,
            'reminder_date': reminder_date,
            'notification_method': 'sms'
        }
        
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the reminder was created
        self.assertTrue(VaccinationReminder.objects.filter(notification_method='sms').exists())
    
    def test_verify_certificate_view(self):
        """Test the verify certificate view and form submission."""
        url = reverse('public:verify_certificate')
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/verify_certificate.html')
        
        # Test POST request with valid certificate number
        post_data = {
            'certificate_number': self.certificate.certificate_number
        }
        
        response = self.client.post(url, post_data)
        self.assertEqual(response.status_code, 200)  # Stays on the same page with results
        self.assertContains(response, 'Valid Certificate')
        
        # Check that verification record was created
        self.assertTrue(VaccinationVerification.objects.filter(certificate=self.certificate).exists())
    
    def test_delete_vaccination_record_view(self):
        """Test the delete vaccination record view and form submission."""
        url = reverse('public:delete_vaccination_record', args=[self.vaccination_record.id])
        
        # We need to delete the certificate first as it has a foreign key to the record
        self.certificate.delete()
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/delete_vaccination_record.html')
        self.assertContains(response, self.vaccination_record.vaccine_name)
        
        # Test POST request
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the record was deleted
        self.assertFalse(FamilyVaccinationRecord.objects.filter(id=self.vaccination_record.id).exists())
    
    def test_delete_vaccination_schedule_view(self):
        """Test the delete vaccination schedule view and form submission."""
        url = reverse('public:delete_vaccination_schedule', args=[self.vaccination_schedule.id])
        
        # We need to delete the reminder first as it has a foreign key to the schedule
        self.reminder.delete()
        
        # Test GET request
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/delete_vaccination_schedule.html')
        self.assertContains(response, self.vaccination_schedule.vaccine_name)
        
        # Test POST request
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)  # Redirect after successful submission
        
        # Check that the schedule was deleted
        self.assertFalse(VaccinationSchedule.objects.filter(id=self.vaccination_schedule.id).exists())
    
    def test_unauthenticated_access(self):
        """Test that unauthenticated users are redirected to login."""
        self.client.logout()
        
        urls = [
            reverse('public:vaccination_management'),
            reverse('public:vaccination_records'),
            reverse('public:add_vaccination_record'),
            reverse('public:edit_vaccination_record', args=[self.vaccination_record.id]),
            reverse('public:vaccination_schedules'),
            reverse('public:add_vaccination_schedule'),
            reverse('public:mark_schedule_completed', args=[self.vaccination_schedule.id]),
            reverse('public:vaccination_reminders'),
            reverse('public:add_vaccination_reminder'),
        ]
        
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)  # Redirect to login
            self.assertTrue(response.url.startswith('/accounts/login/'))
