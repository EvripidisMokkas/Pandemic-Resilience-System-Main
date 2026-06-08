from django.db import models
from django.utils import timezone
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator
import uuid
import json
from users.models import User

# Import the merchant models we need to reference
from merchant.models import MerchantLocation, InventoryItem

class FamilyMember(models.Model):
    """Model for family members that a user can add to their account
    Primarily used for minors who cannot have their own accounts"""
    RELATIONSHIP_CHOICES = [
        ('child', 'Child'),
        ('spouse', 'Spouse'),
        ('parent', 'Parent'),
        ('sibling', 'Sibling'),
        ('guardian', 'Guardian'),
        ('other', 'Other'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='family_members')
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField()
    relationship = models.CharField(max_length=20, choices=RELATIONSHIP_CHOICES)
    national_id = models.CharField(max_length=50, blank=True, null=True)
    prs_id = models.CharField(max_length=50, unique=True, blank=True, null=True)
    is_minor = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    notes = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.relationship} of {self.user.username})"
    
    def save(self, *args, **kwargs):
        # Automatically set is_minor based on age
        if self.date_of_birth:
            today = timezone.now().date()
            age = today.year - self.date_of_birth.year - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))
            self.is_minor = age < 18
        super().save(*args, **kwargs)

class NotificationPreference(models.Model):
    """User's notification preferences for different types of alerts"""
    NOTIFICATION_TYPES = [
        ('supply', 'Critical Supply Alerts'),
        ('vaccination', 'Vaccination Reminders'),
        ('restriction', 'Restriction Changes'),
        ('eligibility', 'Eligibility Updates'),
        ('news', 'General PRS News'),
    ]
    
    NOTIFICATION_METHODS = [
        ('email', 'Email'),
        ('sms', 'SMS'),
        ('app', 'In-App'),
        ('none', 'No Notifications'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notification_preferences')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    notification_method = models.CharField(max_length=10, choices=NOTIFICATION_METHODS, default='email')
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'notification_type')
    
    def __str__(self):
        return f"{self.user.username} - {self.get_notification_type_display()} - {self.get_notification_method_display()}"


class FamilyVaccinationRecord(models.Model):
    """Vaccination records for family members"""
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='vaccination_records')
    vaccine_name = models.CharField(max_length=100)
    vaccine_type = models.CharField(max_length=100)
    date_administered = models.DateField()
    dose_number = models.PositiveSmallIntegerField(default=1)
    administered_by = models.CharField(max_length=100)
    batch_number = models.CharField(max_length=50, blank=True, null=True)
    location = models.CharField(max_length=100, blank=True, null=True)
    verified = models.BooleanField(default=False)
    verification_date = models.DateTimeField(blank=True, null=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_family_vaccinations')
    document = models.FileField(upload_to='family_vaccination_documents/', blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.vaccine_name} - Dose {self.dose_number} for {self.family_member}"
        
    def generate_certificate(self):
        """Generate a vaccination certificate for this record"""
        if not self.verified:
            return None
            
        certificate = VaccinationCertificate.objects.create(
            vaccination_record=self,
            issue_date=timezone.now(),
            expiry_date=timezone.now() + timezone.timedelta(days=365),  # Valid for 1 year by default
            certificate_number=f"PRS-VAX-{uuid.uuid4().hex[:12].upper()}"
        )
        return certificate


class VaccinationCertificate(models.Model):
    """Digital vaccination certificates"""
    CERTIFICATE_STATUS_CHOICES = [
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('revoked', 'Revoked'),
    ]
    
    vaccination_record = models.OneToOneField(FamilyVaccinationRecord, on_delete=models.CASCADE, related_name='certificate')
    certificate_number = models.CharField(max_length=50, unique=True)
    qr_code = models.ImageField(upload_to='vaccination_certificates/qr_codes/', blank=True, null=True)
    issue_date = models.DateTimeField(auto_now_add=True)
    expiry_date = models.DateTimeField()
    status = models.CharField(max_length=20, choices=CERTIFICATE_STATUS_CHOICES, default='active')
    revocation_reason = models.TextField(blank=True, null=True)
    revoked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='revoked_certificates')
    revocation_date = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Certificate {self.certificate_number} for {self.vaccination_record}"
    
    def save(self, *args, **kwargs):
        # Check if certificate has expired
        if self.expiry_date and self.expiry_date < timezone.now():
            self.status = 'expired'
        
        # Generate QR code if not already created
        if not self.qr_code:
            import qrcode
            import io
            from django.core.files.base import ContentFile
            
            # Create QR code data
            qr_data = {
                'certificate_number': self.certificate_number,
                'vaccine_name': self.vaccination_record.vaccine_name,
                'vaccine_type': self.vaccination_record.vaccine_type,
                'patient_name': f"{self.vaccination_record.family_member.first_name} {self.vaccination_record.family_member.last_name}",
                'date_administered': self.vaccination_record.date_administered.isoformat(),
                'dose_number': self.vaccination_record.dose_number,
                'issue_date': self.issue_date.isoformat(),
                'expiry_date': self.expiry_date.isoformat(),
                'status': self.status,
            }
            
            # Generate QR code
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(json.dumps(qr_data))
            qr.make(fit=True)
            
            # Create PIL image
            img = qr.make_image(fill_color="black", back_color="white")
            
            # Save QR code image
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            buffer.seek(0)
            
            self.qr_code.save(
                f"{self.certificate_number}.png",
                ContentFile(buffer.read()),
                save=False
            )
        
        super().save(*args, **kwargs)
    
    def revoke(self, revoked_by, revocation_reason):
        """Revoke a certificate"""
        self.status = 'revoked'
        self.revoked_by = revoked_by
        self.revocation_reason = revocation_reason
        self.revocation_date = timezone.now()
        self.save()
        
    def verify_certificate(self, verification_data):
        """Verify certificate against provided data"""
        if self.status != 'active':
            return False, f"Certificate is {self.status}"
            
        # Check if certificate has expired
        if self.expiry_date < timezone.now():
            self.status = 'expired'
            self.save()
            return False, "Certificate has expired"
            
        # Verify certificate data matches
        vax_record = self.vaccination_record
        family_member = vax_record.family_member
        
        if verification_data.get('name') and verification_data['name'].lower() != f"{family_member.first_name} {family_member.last_name}".lower():
            return False, "Name does not match certificate"
            
        if verification_data.get('certificate_number') and verification_data['certificate_number'] != self.certificate_number:
            return False, "Certificate number does not match"
            
        # If all checks pass
        return True, "Certificate is valid"


class VaccinationSchedule(models.Model):
    """Vaccination schedules for family members"""
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='vaccination_schedules')
    vaccine_name = models.CharField(max_length=100)
    vaccine_type = models.CharField(max_length=100)
    scheduled_date = models.DateField()
    dose_number = models.PositiveSmallIntegerField(default=1)
    completed = models.BooleanField(default=False)
    completed_date = models.DateField(blank=True, null=True)
    vaccination_record = models.OneToOneField(FamilyVaccinationRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name='schedule')
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.vaccine_name} - Dose {self.dose_number} for {self.family_member} on {self.scheduled_date}"
    
    def mark_completed(self, vaccination_record=None, completed_date=None):
        """Mark schedule as completed with an optional vaccination record"""
        self.completed = True
        self.completed_date = completed_date or timezone.now().date()
        
        if vaccination_record:
            self.vaccination_record = vaccination_record
            
        self.save()


class VaccinationReminder(models.Model):
    """Reminders for upcoming vaccinations"""
    REMINDER_STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('sent', 'Sent'),
        ('cancelled', 'Cancelled'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vaccination_reminders')
    family_member = models.ForeignKey(FamilyMember, on_delete=models.CASCADE, related_name='vaccination_reminders')
    vaccination_schedule = models.ForeignKey(VaccinationSchedule, on_delete=models.CASCADE, related_name='reminders')
    reminder_date = models.DateTimeField()
    status = models.CharField(max_length=20, choices=REMINDER_STATUS_CHOICES, default='scheduled')
    sent_date = models.DateTimeField(blank=True, null=True)
    notification_method = models.CharField(max_length=10, choices=NotificationPreference.NOTIFICATION_METHODS, default='email')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Reminder for {self.family_member}'s {self.vaccination_schedule.vaccine_name} on {self.reminder_date}"
    
    def send_reminder(self):
        """Send the reminder using the specified notification method"""
        # In a real implementation, this would send an email, SMS, or in-app notification
        # For now, we'll just mark it as sent
        self.status = 'sent'
        self.sent_date = timezone.now()
        self.save()
        
        # Return success
        return True
        
    def cancel_reminder(self):
        """Cancel a scheduled reminder"""
        if self.status == 'scheduled':
            self.status = 'cancelled'
            self.save()
            return True
        return False


class VaccinationVerification(models.Model):
    """Records of vaccination certificate verification attempts"""
    VERIFICATION_RESULT_CHOICES = [
        ('valid', 'Valid'),
        ('invalid', 'Invalid'),
        ('expired', 'Expired'),
        ('revoked', 'Revoked'),
    ]
    
    certificate = models.ForeignKey(VaccinationCertificate, on_delete=models.CASCADE, related_name='verifications')
    verification_date = models.DateTimeField(auto_now_add=True)
    result = models.CharField(max_length=20, choices=VERIFICATION_RESULT_CHOICES)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='vaccination_verifications')
    verification_method = models.CharField(max_length=50, default='qr_code')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    additional_info = models.JSONField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.certificate} verified on {self.verification_date} - {self.result}"

class PublicProfile(models.Model):
    """Extended profile for public portal users"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='public_profile')
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state_province = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    country = models.CharField(max_length=100, default='United States')
    emergency_contact_name = models.CharField(max_length=100, blank=True, null=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True, null=True)
    emergency_contact_relationship = models.CharField(max_length=50, blank=True, null=True)
    has_completed_profile = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Public Profile for {self.user.username}"


# Critical Item Locator Models
class ItemSearch(models.Model):
    """Records of searches for critical items by users"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='item_searches')
    item_type = models.CharField(max_length=100)
    search_location = models.CharField(max_length=255, null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    radius_km = models.PositiveIntegerField(default=10)
    search_date = models.DateTimeField(auto_now_add=True)
    results_count = models.PositiveIntegerField(default=0)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.item_type} search on {self.search_date.strftime('%Y-%m-%d %H:%M')}"


class ItemReservation(models.Model):
    """Reservations for critical items"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('canceled', 'Canceled'),
        ('completed', 'Completed'),
        ('expired', 'Expired'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='item_reservations')
    inventory_item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name='reservations')
    merchant_location = models.ForeignKey(MerchantLocation, on_delete=models.CASCADE, related_name='reservations')
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    for_family_member = models.ForeignKey(FamilyMember, on_delete=models.SET_NULL, null=True, blank=True, related_name='item_reservations')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reservation_date = models.DateTimeField(auto_now_add=True)
    expiration_date = models.DateTimeField()
    pickup_date = models.DateTimeField(null=True, blank=True)
    confirmation_code = models.CharField(max_length=20, unique=True)
    notes = models.TextField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.user.username} - {self.inventory_item.name} - {self.status}"
    
    def save(self, *args, **kwargs):
        # Set expiration date to 24 hours from now if not set
        if not self.expiration_date:
            self.expiration_date = timezone.now() + timezone.timedelta(hours=24)
            
        # Generate confirmation code if not set
        if not self.confirmation_code:
            import random, string
            self.confirmation_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
            
        super().save(*args, **kwargs)


class StockAlert(models.Model):
    """Alerts for users when critical items become available"""
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('triggered', 'Triggered'),
        ('expired', 'Expired'),
        ('canceled', 'Canceled'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='stock_alerts')
    item_type = models.CharField(max_length=100)
    preferred_location = models.CharField(max_length=255, null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    radius_km = models.PositiveIntegerField(default=10)
    for_family_member = models.ForeignKey(FamilyMember, on_delete=models.SET_NULL, null=True, blank=True, related_name='stock_alerts')
    min_quantity = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    expiration_date = models.DateTimeField()
    last_notified = models.DateTimeField(null=True, blank=True)
    notification_count = models.PositiveIntegerField(default=0)
    
    def __str__(self):
        return f"{self.user.username} - {self.item_type} alert - {self.status}"
    
    def save(self, *args, **kwargs):
        # Set expiration date to 7 days from now if not set
        if not self.expiration_date:
            self.expiration_date = timezone.now() + timezone.timedelta(days=7)
        super().save(*args, **kwargs)
