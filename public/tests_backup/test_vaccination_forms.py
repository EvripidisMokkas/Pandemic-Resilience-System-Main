from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from datetime import datetime, timedelta

from public.models import (
    FamilyMember,
    FamilyVaccinationRecord,
    VaccinationCertificate,
    VaccinationSchedule
)
from public.forms import (
    FamilyVaccinationRecordForm,
    VaccinationCertificateVerificationForm,
    VaccinationScheduleForm,
    VaccinationReminderForm,
    GenerateVaccinationCertificateForm
)

User = get_user_model()

class VaccinationFormsTest(TestCase):
    """Test case for the vaccination management forms."""
    
    def setUp(self):
        """Set up test data."""
        # Create a test user
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpassword'
        )
        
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
    
    def test_family_vaccination_record_form_valid(self):
        """Test that a valid vaccination record form is validated properly."""
        form_data = {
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
        form = FamilyVaccinationRecordForm(data=form_data)
        self.assertTrue(form.is_valid())
    
    def test_family_vaccination_record_form_invalid(self):
        """Test that an invalid vaccination record form fails validation."""
        # Missing required fields
        form_data = {
            'family_member': self.family_member.id,
            'vaccine_name': '',  # Required field
            'vaccine_type': 'Inactivated',
            'date_administered': '',  # Required field
            'dose_number': 1
        }
        form = FamilyVaccinationRecordForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('vaccine_name', form.errors)
        self.assertIn('date_administered', form.errors)
        
        # Future date
        future_date = timezone.now().date() + timedelta(days=1)
        form_data = {
            'family_member': self.family_member.id,
            'vaccine_name': 'Influenza',
            'vaccine_type': 'Inactivated',
            'date_administered': future_date,
            'dose_number': 1
        }
        form = FamilyVaccinationRecordForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('date_administered', form.errors)
    
    def test_vaccination_schedule_form_valid(self):
        """Test that a valid vaccination schedule form is validated properly."""
        form_data = {
            'family_member': self.family_member.id,
            'vaccine_name': 'Hepatitis B',
            'vaccine_type': 'Recombinant',
            'dose_number': 1,
            'scheduled_date': timezone.now().date() + timedelta(days=14),
            'notes': 'First dose of series'
        }
        form = VaccinationScheduleForm(data=form_data)
        self.assertTrue(form.is_valid())
    
    def test_vaccination_schedule_form_invalid(self):
        """Test that an invalid vaccination schedule form fails validation."""
        # Past date
        past_date = timezone.now().date() - timedelta(days=1)
        form_data = {
            'family_member': self.family_member.id,
            'vaccine_name': 'Hepatitis B',
            'vaccine_type': 'Recombinant',
            'dose_number': 1,
            'scheduled_date': past_date,
            'notes': 'First dose of series'
        }
        form = VaccinationScheduleForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('scheduled_date', form.errors)
    
    def test_vaccination_reminder_form_valid(self):
        """Test that a valid vaccination reminder form is validated properly."""
        form_data = {
            'family_member': self.family_member.id,
            'vaccination_schedule': self.vaccination_schedule.id,
            'reminder_date': timezone.now().date() + timedelta(days=25),
            'notification_method': 'email'
        }
        form = VaccinationReminderForm(data=form_data)
        self.assertTrue(form.is_valid())
    
    def test_vaccination_reminder_form_invalid(self):
        """Test that an invalid vaccination reminder form fails validation."""
        # Reminder date after scheduled date
        form_data = {
            'family_member': self.family_member.id,
            'vaccination_schedule': self.vaccination_schedule.id,
            'reminder_date': timezone.now().date() + timedelta(days=35),  # After scheduled date
            'notification_method': 'email'
        }
        form = VaccinationReminderForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('reminder_date', form.errors)
    
    def test_certificate_verification_form_valid(self):
        """Test that a valid certificate verification form is validated properly."""
        # Create a certificate
        expiry_date = timezone.now() + timedelta(days=365)
        certificate = VaccinationCertificate.objects.create(
            vaccination_record=self.vaccination_record,
            certificate_number='ABC12345',
            expiry_date=expiry_date,
            status='active'
        )
        
        form_data = {
            'certificate_number': 'ABC12345'
        }
        form = VaccinationCertificateVerificationForm(data=form_data)
        self.assertTrue(form.is_valid())
    
    def test_certificate_verification_form_invalid(self):
        """Test that an invalid certificate verification form fails validation."""
        form_data = {
            'certificate_number': ''  # Required field
        }
        form = VaccinationCertificateVerificationForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('certificate_number', form.errors)
    
    def test_generate_vaccination_certificate_form_valid(self):
        """Test that a valid certificate generation form is validated properly."""
        form_data = {
            'vaccination_record': self.vaccination_record.id
        }
        form = GenerateVaccinationCertificateForm(data=form_data)
        self.assertTrue(form.is_valid())
    
    def test_generate_vaccination_certificate_form_invalid(self):
        """Test that an invalid certificate generation form fails validation."""
        # Create an unverified record
        unverified_record = FamilyVaccinationRecord.objects.create(
            family_member=self.family_member,
            vaccine_name='Yellow Fever',
            vaccine_type='Live attenuated',
            date_administered=timezone.now().date(),
            dose_number=1,
            verified=False  # Not verified
        )
        
        form_data = {
            'vaccination_record': unverified_record.id
        }
        form = GenerateVaccinationCertificateForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('vaccination_record', form.errors)
