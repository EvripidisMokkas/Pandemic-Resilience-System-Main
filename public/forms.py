from django import forms
from django.core.validators import MinValueValidator, FileExtensionValidator
from django.utils import timezone
from .models import (FamilyMember, NotificationPreference, PublicProfile, ItemSearch, 
                    ItemReservation, StockAlert, FamilyVaccinationRecord, VaccinationCertificate, 
                    VaccinationSchedule, VaccinationReminder, VaccinationVerification)

class FamilyMemberForm(forms.ModelForm):
    """Form for adding/editing family members"""
    class Meta:
        model = FamilyMember
        fields = ['first_name', 'last_name', 'date_of_birth', 'relationship', 'national_id', 'prs_id', 'notes']
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Any additional information...'}),
        }
        help_texts = {
            'prs_id': 'If the family member already has a PRS-ID, enter it here.',
            'national_id': 'National ID number, if applicable.',
            'relationship': 'Your relationship to this family member.',
        }

class NotificationPreferenceForm(forms.ModelForm):
    """Form for notification preferences"""
    class Meta:
        model = NotificationPreference
        fields = ['notification_method', 'enabled']
        widgets = {
            'enabled': forms.CheckboxInput(),
        }

class PublicProfileForm(forms.ModelForm):
    """Form for public profile management"""
    class Meta:
        model = PublicProfile
        fields = [
            'phone_number', 'address', 'city', 'state_province', 
            'postal_code', 'country', 'emergency_contact_name',
            'emergency_contact_phone', 'emergency_contact_relationship'
        ]
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Enter your full address...'}),
        }
        help_texts = {
            'phone_number': 'Used for SMS notifications if enabled.',
            'emergency_contact_name': 'Person to contact in case of emergency.',
        }


# Critical Item Locator Forms
class ItemSearchForm(forms.ModelForm):
    """Form for searching critical items"""
    class Meta:
        model = ItemSearch
        fields = ['item_type', 'search_location', 'radius_km']
        widgets = {
            'item_type': forms.Select(choices=[
                ('mask', 'Face Masks'),
                ('sanitizer', 'Hand Sanitizer'),
                ('glove', 'Protective Gloves'),
                ('medication', 'Essential Medication'),
                ('thermometer', 'Thermometers'),
                ('test_kit', 'Testing Kits'),
                ('oxygen', 'Oxygen Supplies'),
                ('food', 'Emergency Food Supplies'),
                ('water', 'Bottled Water'),
                ('vaccine', 'Vaccines'),
            ]),
            'search_location': forms.TextInput(attrs={'placeholder': 'Enter city, state, or address...', 'class': 'location-autocomplete'}),
            'radius_km': forms.NumberInput(attrs={'min': 1, 'max': 50}),
        }
        help_texts = {
            'item_type': 'Select the type of critical item you need',
            'search_location': 'Enter your location to find nearby supplies',
            'radius_km': 'Search radius in kilometers (1-50)',
        }

class ItemReservationForm(forms.ModelForm):
    """Form for reserving critical items"""
    for_self = forms.BooleanField(required=False, initial=True, label='Reserve for myself')
    
    class Meta:
        model = ItemReservation
        fields = ['quantity', 'for_family_member', 'notes']
        widgets = {
            'quantity': forms.NumberInput(attrs={'min': 1, 'class': 'form-control'}),
            'for_family_member': forms.Select(attrs={'class': 'form-control'}),
            'notes': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Any special requests or notes about this reservation...', 'class': 'form-control'}),
        }
        help_texts = {
            'quantity': 'Number of items to reserve (subject to limits)',
            'for_family_member': 'If this reservation is for a family member, select them here',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        self.max_quantity = kwargs.pop('max_quantity', 5)  # Default max quantity
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show family members of the current user
            self.fields['for_family_member'].queryset = FamilyMember.objects.filter(user=self.user)
            
        # Set max quantity based on inventory availability and pandemic restrictions
        self.fields['quantity'].widget.attrs['max'] = self.max_quantity

class StockAlertForm(forms.ModelForm):
    """Form for creating stock alerts"""
    for_self = forms.BooleanField(required=False, initial=True, label='Alert for myself')
    
    class Meta:
        model = StockAlert
        fields = ['item_type', 'preferred_location', 'radius_km', 'for_family_member', 'min_quantity']
        widgets = {
            'item_type': forms.Select(choices=[
                ('mask', 'Face Masks'),
                ('sanitizer', 'Hand Sanitizer'),
                ('glove', 'Protective Gloves'),
                ('medication', 'Essential Medication'),
                ('thermometer', 'Thermometers'),
                ('test_kit', 'Testing Kits'),
                ('oxygen', 'Oxygen Supplies'),
                ('food', 'Emergency Food Supplies'),
                ('water', 'Bottled Water'),
                ('vaccine', 'Vaccines'),
            ]),
            'preferred_location': forms.TextInput(attrs={'placeholder': 'Enter city, state, or address...', 'class': 'location-autocomplete'}),
            'radius_km': forms.NumberInput(attrs={'min': 1, 'max': 50}),
            'min_quantity': forms.NumberInput(attrs={'min': 1}),
        }
        help_texts = {
            'item_type': 'Select the type of critical item you need alerts for',
            'preferred_location': 'Enter your location to monitor nearby supplies',
            'radius_km': 'Alert radius in kilometers (1-50)',
            'min_quantity': 'Minimum quantity that must be available to trigger the alert',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show family members of the current user
            self.fields['for_family_member'].queryset = FamilyMember.objects.filter(user=self.user)


# Vaccination Management Forms
class FamilyVaccinationRecordForm(forms.ModelForm):
    """Form for adding and editing vaccination records"""
    class Meta:
        model = FamilyVaccinationRecord
        fields = ['family_member', 'vaccine_name', 'vaccine_type', 'date_administered', 
                 'dose_number', 'administered_by', 'batch_number', 'location', 'document', 'notes']
        widgets = {
            'date_administered': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Any additional information about this vaccination...'}),
        }
        help_texts = {
            'vaccine_name': 'Enter the official name of the vaccine',
            'vaccine_type': 'Type or category of vaccine (e.g., mRNA, viral vector)',
            'administered_by': 'Name of healthcare provider who administered the vaccine',
            'batch_number': 'Batch or lot number of the vaccine (if available)',
            'document': 'Upload a photo or scan of vaccination documentation',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show family members of the current user
            self.fields['family_member'].queryset = FamilyMember.objects.filter(user=self.user)


class VaccinationCertificateVerificationForm(forms.Form):
    """Form for verifying vaccination certificates"""
    certificate_number = forms.CharField(
        max_length=50, 
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Enter certificate number...'})
    )
    name = forms.CharField(
        max_length=200, 
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Enter name on certificate...'})
    )
    verification_method = forms.ChoiceField(
        choices=[('manual', 'Manual Entry'), ('qr_code', 'QR Code Scan')],
        initial='manual',
        widget=forms.RadioSelect
    )


class VaccinationScheduleForm(forms.ModelForm):
    """Form for creating and editing vaccination schedules"""
    class Meta:
        model = VaccinationSchedule
        fields = ['family_member', 'vaccine_name', 'vaccine_type', 'scheduled_date', 
                 'dose_number', 'notes']
        widgets = {
            'scheduled_date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Any additional information about this scheduled vaccination...'}),
        }
        help_texts = {
            'scheduled_date': 'Date when the vaccination should be administered',
            'dose_number': 'Which dose in the vaccination series this represents',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show family members of the current user
            self.fields['family_member'].queryset = FamilyMember.objects.filter(user=self.user)
        
        # Set default scheduled date to 2 weeks from now
        if not self.instance.pk:  # If this is a new instance
            self.fields['scheduled_date'].initial = timezone.now().date() + timezone.timedelta(days=14)


class VaccinationReminderForm(forms.ModelForm):
    """Form for creating vaccination reminders"""
    class Meta:
        model = VaccinationReminder
        fields = ['family_member', 'vaccination_schedule', 'reminder_date', 'notification_method']
        widgets = {
            'reminder_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        }
        help_texts = {
            'reminder_date': 'When should the reminder be sent',
            'notification_method': 'How would you like to be reminded',
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show family members of the current user
            self.fields['family_member'].queryset = FamilyMember.objects.filter(user=self.user)
            # Only show schedules for the user's family members
            self.fields['vaccination_schedule'].queryset = VaccinationSchedule.objects.filter(
                family_member__user=self.user
            )
        
        # Set default reminder date to 2 days before scheduled date
        schedule_id = self.initial.get('vaccination_schedule') if hasattr(self, 'initial') else None
        if schedule_id:
            try:
                schedule = VaccinationSchedule.objects.get(id=schedule_id)
                self.fields['reminder_date'].initial = timezone.make_aware(
                    timezone.datetime.combine(schedule.scheduled_date - timezone.timedelta(days=2), 
                                              timezone.datetime.min.time())
                ) + timezone.timedelta(hours=9)  # 9 AM
            except VaccinationSchedule.DoesNotExist:
                pass


class GenerateVaccinationCertificateForm(forms.Form):
    """Form for generating a vaccination certificate from a verified record"""
    vaccination_record = forms.ModelChoiceField(
        queryset=FamilyVaccinationRecord.objects.filter(verified=True),
        empty_label="Select a verified vaccination record",
        required=True,
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show verified vaccination records for the user's family members
            self.fields['vaccination_record'].queryset = FamilyVaccinationRecord.objects.filter(
                family_member__user=self.user,
                verified=True
            ).exclude(certificate__isnull=False)  # Exclude records that already have certificates


class VaccinationRecordUploadForm(forms.Form):
    """Form for uploading vaccination records for processing"""
    family_member = forms.ModelChoiceField(
        queryset=FamilyMember.objects.none(),
        empty_label="Select a family member",
        required=True
    )
    
    record_type = forms.ChoiceField(
        choices=[
            ('vaccination_card', 'Vaccination Card'),
            ('fhir', 'FHIR Record'),
            ('covid_certificate', 'COVID Digital Certificate'),
            ('medical_record', 'Medical Record')
        ],
        required=True,
        help_text="Select the type of record you're uploading"
    )
    
    record_file = forms.FileField(
        required=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=['pdf', 'jpg', 'jpeg', 'png', 'json', 'xml']
            )
        ],
        help_text="Upload a vaccination document (PDF, image) or a FHIR record (JSON/XML)"
    )
    
    consent = forms.BooleanField(
        required=True,
        label="I confirm this document is authentic and I have the right to upload it"
    )
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            # Only show family members of the current user
            self.fields['family_member'].queryset = FamilyMember.objects.filter(user=self.user)
    
    def clean_record_file(self):
        record_file = self.cleaned_data.get('record_file')
        if record_file:
            # Check file size (max 10MB)
            if record_file.size > 10 * 1024 * 1024:  # 10MB in bytes
                raise forms.ValidationError("The uploaded file is too large. Maximum size is 10MB.")
                
            # If FHIR record type is selected, validate file extension
            record_type = self.cleaned_data.get('record_type')
            if record_type == 'fhir' and not record_file.name.lower().endswith(('.json', '.xml')):
                raise forms.ValidationError("FHIR records must be in JSON or XML format.")
                
        return record_file
