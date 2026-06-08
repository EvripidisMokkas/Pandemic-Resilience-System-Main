from django.db import models
from django.utils import timezone
import uuid
import json
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage

from users.models import User


class Vaccine(models.Model):
    """Model for defining vaccines"""
    name = models.CharField(max_length=255, unique=True)
    manufacturer = models.CharField(max_length=255)
    disease = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    required_doses = models.IntegerField(default=1)
    days_between_doses = models.IntegerField(default=0, help_text="Days between consecutive doses")
    effectiveness_period_days = models.IntegerField(default=365, help_text="Days the vaccine remains effective")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.manufacturer})"


class VaccinationRecord(models.Model):
    """Model for tracking vaccination records"""
    RECORD_TYPES = [
        ('manual', 'Manually Entered'),
        ('pdf', 'PDF Certificate'),
        ('json', 'FHIR JSON'),
        ('xml', 'FHIR XML'),
        ('qr', 'QR Code')
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vaccination_records')
    vaccine = models.ForeignKey(Vaccine, on_delete=models.PROTECT, related_name='records', null=True, blank=True)  # Προσωρινά επιτρέπουμε null
    vaccine_name = models.CharField(max_length=255, null=True, blank=True)  # Διατηρούμε το παλιό πεδίο προσωρινά
    date_administered = models.DateField()
    dose_number = models.IntegerField()
    location_administered = models.CharField(max_length=255, blank=True, null=True)
    provider = models.CharField(max_length=255, blank=True, null=True)
    lot_number = models.CharField(max_length=50, blank=True, null=True)
    expiration_date = models.DateField(blank=True, null=True)
    record_type = models.CharField(max_length=20, choices=RECORD_TYPES, default='manual')
    record_identifier = models.CharField(max_length=100, unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Original certificate upload
    certificate_file = models.FileField(upload_to='vaccination_certificates/', null=True, blank=True)
    
    # Verification fields
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_records')
    verification_date = models.DateTimeField(null=True, blank=True)
    verification_method = models.CharField(max_length=100, null=True, blank=True)
    verification_notes = models.TextField(null=True, blank=True)
    
    # Cross-border fields
    is_international = models.BooleanField(default=False)
    country_of_origin = models.CharField(max_length=100, blank=True, null=True)
    international_certificate_id = models.CharField(max_length=255, blank=True, null=True)
    
    class Meta:
        ordering = ['-date_administered']
        unique_together = ['user', 'vaccine', 'dose_number']
    
    def __str__(self):
        return f"{self.user.full_name} - {self.vaccine.name} (Dose {self.dose_number})"
    
    def save(self, *args, **kwargs):
        # Generate a unique record identifier if not provided
        if not self.record_identifier:
            self.record_identifier = f"VAC-{uuid.uuid4().hex[:10]}"
        
        # If being verified, set verification date
        if self.is_verified and not self.verification_date:
            self.verification_date = timezone.now()
        
        super().save(*args, **kwargs)
    
    def is_valid(self):
        """Check if the vaccination record is currently valid"""
        # Record must be verified
        if not self.is_verified:
            return False
        
        # Calculate validity end date
        today = timezone.now().date()
        validity_end_date = self.date_administered + timezone.timedelta(days=self.vaccine.effectiveness_period_days)
        
        # Check if vaccine has multiple doses and this is not the final dose
        if self.vaccine.required_doses > self.dose_number:
            return False
        
        # Check if the vaccine is still effective
        return today <= validity_end_date


class FHIRVaccinationRecord(models.Model):
    """Model for storing FHIR-format vaccination records"""
    vaccination_record = models.OneToOneField(VaccinationRecord, on_delete=models.CASCADE, related_name='fhir_data')
    fhir_version = models.CharField(max_length=50, default='4.0.1')
    fhir_format = models.CharField(max_length=10, choices=[('json', 'JSON'), ('xml', 'XML')], default='json')
    raw_data = models.TextField(help_text="Raw FHIR data in JSON or XML format")
    parsed_data = models.JSONField(blank=True, null=True, help_text="Parsed FHIR data for quick access")
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"FHIR Record for {self.vaccination_record}"
    
    def save(self, *args, **kwargs):
        # Parse raw data if it's JSON format
        if self.fhir_format == 'json' and self.raw_data and not self.parsed_data:
            try:
                self.parsed_data = json.loads(self.raw_data)
            except json.JSONDecodeError:
                raise ValidationError("Invalid JSON format in FHIR data")
        
        super().save(*args, **kwargs)
    
    def get_vaccine_details(self):
        """Extract vaccine details from FHIR data"""
        if not self.parsed_data:
            return {}
        
        # This is a simplified example - in a real implementation, you would have more robust parsing
        try:
            if self.fhir_format == 'json':
                # Extract vaccine details based on NHS FHIR format
                resource = next((r for r in self.parsed_data.get('entry', []) 
                                if r.get('resource', {}).get('resourceType') == 'Immunization'), {})
                
                if resource:
                    immunization = resource.get('resource', {})
                    vaccine_code = immunization.get('vaccineCode', {}).get('coding', [{}])[0].get('display', '')
                    manufacturer = immunization.get('manufacturer', {}).get('display', '')
                    lot_number = immunization.get('lotNumber', '')
                    date = immunization.get('occurrenceDateTime', '')
                    
                    return {
                        'vaccine_name': vaccine_code,
                        'manufacturer': manufacturer,
                        'lot_number': lot_number,
                        'date_administered': date,
                    }
        except Exception as e:
            # Log the error but don't crash
            print(f"Error parsing FHIR data: {e}")
        
        return {}


class VaccinationCertificate(models.Model):
    """Model for generating vaccination certificates"""
    CERTIFICATE_TYPES = [
        ('pdf', 'PDF Certificate'),
        ('qr', 'QR Code'),
        ('digital', 'Digital Certificate')
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='vaccination_certificates')
    records = models.ManyToManyField(VaccinationRecord, related_name='certificates')
    certificate_type = models.CharField(max_length=20, choices=CERTIFICATE_TYPES)
    certificate_id = models.CharField(max_length=100, unique=True, default=uuid.uuid4)
    issued_date = models.DateTimeField(default=timezone.now)
    expiry_date = models.DateTimeField(null=True, blank=True)
    is_revoked = models.BooleanField(default=False)
    revocation_reason = models.TextField(blank=True, null=True)
    certificate_file = models.FileField(upload_to='vaccination_certificates/', null=True, blank=True)
    
    def __str__(self):
        return f"Certificate {self.certificate_id} for {self.user.full_name}"
    
    def is_valid(self):
        """Check if certificate is currently valid"""
        now = timezone.now()
        
        # Check if certificate is revoked
        if self.is_revoked:
            return False
        
        # Check expiry date if set
        if self.expiry_date and now > self.expiry_date:
            return False
        
        # Check if all included vaccination records are valid
        for record in self.records.all():
            if not record.is_valid():
                return False
        
        return True
    
    def generate_certificate(self):
        """Generate the actual certificate based on type"""
        # This would be implemented to generate PDF, QR code, etc.
        # For now, just a placeholder
        pass


class VaccinationVerificationRequest(models.Model):
    """Model for tracking verification requests for vaccination records"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('more_info', 'More Information Required')
    ]
    
    record = models.ForeignKey(VaccinationRecord, on_delete=models.CASCADE, related_name='verification_requests')
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='requested_verifications')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    request_date = models.DateTimeField(auto_now_add=True)
    response_date = models.DateTimeField(null=True, blank=True)
    response_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='responded_verifications')
    notes = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"Verification Request for {self.record} - {self.get_status_display()}"
    
    def approve(self, verified_by, notes=None):
        """Approve the verification request"""
        self.status = 'approved'
        self.response_date = timezone.now()
        self.response_by = verified_by
        if notes:
            self.notes = notes
        self.save()
        
        # Update the vaccination record
        self.record.is_verified = True
        self.record.verified_by = verified_by
        self.record.verification_date = timezone.now()
        self.record.verification_method = 'manual_verification'
        self.record.verification_notes = notes
        self.record.save()
    
    def reject(self, response_by, reason):
        """Reject the verification request"""
        self.status = 'rejected'
        self.response_date = timezone.now()
        self.response_by = response_by
        self.notes = reason
        self.save()
