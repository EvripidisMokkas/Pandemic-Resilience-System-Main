from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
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

class VaccinationModelsTest(TestCase):
    """Test case for the vaccination management models."""
    
    def setUp(self):
        """Set up test data."""
        # Create a test user and role
        # First create a role
        from users.models import Role
        test_role = Role.objects.create(name='Test Role')
        
        # Then create the user with the required fields
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpassword',
            full_name='Test User',
            national_id='123456789',
            prs_id='TEST123',
            role=test_role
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
    
    def test_family_vaccination_record_creation(self):
        """Test that a vaccination record can be created and retrieved."""
        self.assertEqual(self.vaccination_record.family_member.first_name, 'John')
        self.assertEqual(self.vaccination_record.vaccine_name, 'COVID-19')
        self.assertEqual(self.vaccination_record.dose_number, 1)
        self.assertTrue(self.vaccination_record.verified)
    
    def test_vaccination_schedule_creation(self):
        """Test that a vaccination schedule can be created and retrieved."""
        self.assertEqual(self.vaccination_schedule.family_member.first_name, 'John')
        self.assertEqual(self.vaccination_schedule.vaccine_name, 'COVID-19')
        self.assertEqual(self.vaccination_schedule.dose_number, 2)
        self.assertEqual(self.vaccination_schedule.notes, 'Booster dose')
        self.assertFalse(self.vaccination_schedule.completed)
    
    def test_vaccination_certificate_creation(self):
        """Test that a vaccination certificate can be created and linked to a record."""
        # Create a certificate for the vaccination record
        expiry_date = timezone.now() + timedelta(days=365)
        certificate = VaccinationCertificate.objects.create(
            vaccination_record=self.vaccination_record,
            certificate_number=str(uuid.uuid4())[:8].upper(),
            expiry_date=expiry_date,
            status='active'
        )
        
        self.assertEqual(certificate.vaccination_record, self.vaccination_record)
        self.assertEqual(certificate.status, 'active')
        self.assertTrue(hasattr(certificate, 'certificate_number'))
        
        # Test the certificate is linked to the record
        self.assertEqual(self.vaccination_record.certificate, certificate)
    
    def test_vaccination_reminder_creation(self):
        """Test that a vaccination reminder can be created and retrieved."""
        reminder = VaccinationReminder.objects.create(
            family_member=self.family_member,
            vaccination_schedule=self.vaccination_schedule,
            reminder_date=timezone.now().date() + timedelta(days=27),
            notification_method='email'
        )
        
        self.assertEqual(reminder.family_member, self.family_member)
        self.assertEqual(reminder.vaccination_schedule, self.vaccination_schedule)
        self.assertEqual(reminder.notification_method, 'email')
        self.assertFalse(reminder.sent)
        self.assertFalse(reminder.cancelled)
    
    def test_vaccination_verification_creation(self):
        """Test that a vaccination verification record can be created."""
        # Create a certificate first
        expiry_date = timezone.now() + timedelta(days=365)
        certificate = VaccinationCertificate.objects.create(
            vaccination_record=self.vaccination_record,
            certificate_number=str(uuid.uuid4())[:8].upper(),
            expiry_date=expiry_date,
            status='active'
        )
        
        # Create a verification record
        verification = VaccinationVerification.objects.create(
            certificate=certificate,
            verification_id=str(uuid.uuid4()),
            ip_address='127.0.0.1',
            is_valid=True
        )
        
        self.assertEqual(verification.certificate, certificate)
        self.assertTrue(verification.is_valid)
        self.assertEqual(verification.ip_address, '127.0.0.1')
    
    def test_vaccination_certificate_status(self):
        """Test the status of a vaccination certificate."""
        # Create an expired certificate
        past_date = timezone.now() - timedelta(days=30)
        expired_certificate = VaccinationCertificate.objects.create(
            vaccination_record=self.vaccination_record,
            certificate_number=str(uuid.uuid4())[:8].upper(),
            expiry_date=past_date,
            status='expired'
        )
        
        self.assertEqual(expired_certificate.status, 'expired')
        
        # Create a revoked certificate
        future_date = timezone.now() + timedelta(days=365)
        revoked_certificate = VaccinationCertificate.objects.create(
            vaccination_record=self.vaccination_record,
            certificate_number=str(uuid.uuid4())[:8].upper(),
            expiry_date=future_date,
            status='revoked',
            revocation_date=timezone.now(),
            revocation_reason='Information error'
        )
        
        self.assertEqual(revoked_certificate.status, 'revoked')
        self.assertIsNotNone(revoked_certificate.revocation_date)
        self.assertEqual(revoked_certificate.revocation_reason, 'Information error')
