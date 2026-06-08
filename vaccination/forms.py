from django import forms
from django.utils import timezone
import json

from users.models import User
from .models import (
    Vaccine, 
    VaccinationRecord, 
    FHIRVaccinationRecord, 
    VaccinationCertificate, 
    VaccinationVerificationRequest
)


class VaccineForm(forms.ModelForm):
    """Form for adding and editing vaccines"""
    
    class Meta:
        model = Vaccine
        fields = [
            'name', 'manufacturer', 'disease', 'description', 
            'required_doses', 'days_between_doses', 'effectiveness_period_days',
            'is_active'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'manufacturer': forms.TextInput(attrs={'class': 'form-control'}),
            'disease': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'required_doses': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'days_between_doses': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'effectiveness_period_days': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }


class VaccinationRecordForm(forms.ModelForm):
    """Form for adding and editing vaccination records"""
    
    class Meta:
        model = VaccinationRecord
        fields = [
            'user', 'vaccine', 'date_administered', 'dose_number',
            'location_administered', 'provider', 'lot_number', 
            'expiration_date', 'record_type', 'certificate_file',
            'is_international', 'country_of_origin', 'international_certificate_id'
        ]
        widgets = {
            'user': forms.Select(attrs={'class': 'form-select'}),
            'vaccine': forms.Select(attrs={'class': 'form-select'}),
            'date_administered': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'dose_number': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'location_administered': forms.TextInput(attrs={'class': 'form-control'}),
            'provider': forms.TextInput(attrs={'class': 'form-control'}),
            'lot_number': forms.TextInput(attrs={'class': 'form-control'}),
            'expiration_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'record_type': forms.Select(attrs={'class': 'form-select'}),
            'certificate_file': forms.FileInput(attrs={'class': 'form-control'}),
            'is_international': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'country_of_origin': forms.TextInput(attrs={'class': 'form-control'}),
            'international_certificate_id': forms.TextInput(attrs={'class': 'form-control'})
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show active vaccines
        self.fields['vaccine'].queryset = Vaccine.objects.filter(is_active=True)
        
        # Make international fields conditional
        self.fields['country_of_origin'].required = False
        self.fields['international_certificate_id'].required = False
    
    def clean(self):
        cleaned_data = super().clean()
        is_international = cleaned_data.get('is_international')
        country_of_origin = cleaned_data.get('country_of_origin')
        international_certificate_id = cleaned_data.get('international_certificate_id')
        
        # If international, require country and certificate ID
        if is_international:
            if not country_of_origin:
                self.add_error('country_of_origin', 'Country of origin is required for international records')
            if not international_certificate_id:
                self.add_error('international_certificate_id', 'Certificate ID is required for international records')
        
        return cleaned_data


class VaccinationRecordSearchForm(forms.Form):
    """Form for searching vaccination records"""
    user = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    vaccine = forms.ModelChoiceField(
        queryset=Vaccine.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    verification_status = forms.ChoiceField(
        choices=[('', 'All'), ('verified', 'Verified'), ('unverified', 'Unverified')],
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )


class FHIRUploadForm(forms.Form):
    """Form for uploading FHIR vaccination records"""
    user = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    vaccine = forms.ModelChoiceField(
        queryset=Vaccine.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    dose_number = forms.IntegerField(
        min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1})
    )
    date_administered = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'})
    )
    provider = forms.CharField(
        max_length=255, 
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    fhir_format = forms.ChoiceField(
        choices=[('json', 'JSON'), ('xml', 'XML')],
        initial='json',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    fhir_data = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 10})
    )
    fhir_file = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control'})
    )
    
    def clean(self):
        cleaned_data = super().clean()
        fhir_data = cleaned_data.get('fhir_data')
        fhir_file = cleaned_data.get('fhir_file')
        fhir_format = cleaned_data.get('fhir_format')
        
        # Either file or data must be provided
        if not fhir_data and not fhir_file:
            raise forms.ValidationError('Either FHIR data or file must be provided')
        
        # If data is provided and format is JSON, validate it
        if fhir_data and fhir_format == 'json':
            try:
                json.loads(fhir_data)
            except json.JSONDecodeError:
                self.add_error('fhir_data', 'Invalid JSON format')
        
        return cleaned_data


class VerificationRequestForm(forms.ModelForm):
    """Form for requesting verification of a vaccination record"""
    
    class Meta:
        model = VaccinationVerificationRequest
        fields = ['notes']
        widgets = {
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Additional information to help with verification...'})
        }


class CertificateGenerationForm(forms.Form):
    """Form for generating vaccination certificates"""
    certificate_type = forms.ChoiceField(
        choices=VaccinationCertificate.CERTIFICATE_TYPES,
        initial='pdf',
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
    )
    records = forms.ModelMultipleChoiceField(
        queryset=VaccinationRecord.objects.none(),  # Will be set in view
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        help_text='Select the vaccination records to include in the certificate'
    )
    
    def clean_records(self):
        records = self.cleaned_data.get('records')
        if not records or len(records) == 0:
            raise forms.ValidationError('At least one vaccination record must be selected')
        return records
