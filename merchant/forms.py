from django import forms
from django.core.validators import RegexValidator
from django.contrib.auth import get_user_model

from users.models import User
from supply_chain.models import MerchantLocation
from .models import MerchantRegistration, MerchantProfile, MerchantDocument, MerchantStaff


class MerchantRegistrationForm(forms.ModelForm):
    """Form for merchant registration"""
    
    # Add confirmation fields for important information
    confirm_tax_id = forms.CharField(max_length=50, help_text="Please confirm your tax ID")
    confirm_business_registration = forms.CharField(max_length=50, help_text="Please confirm your business registration number")
    
    # Terms and conditions
    agree_to_terms = forms.BooleanField(
        required=True,
        label="I agree to the terms and conditions",
        help_text="You must agree to the terms and conditions to register"
    )
    
    # Privacy policy
    agree_to_privacy = forms.BooleanField(
        required=True,
        label="I agree to the privacy policy",
        help_text="You must agree to the privacy policy to register"
    )
    
    # Verification that information is correct
    verify_information = forms.BooleanField(
        required=True,
        label="I verify that all information provided is correct",
        help_text="You must verify that all information is correct"
    )
    
    class Meta:
        model = MerchantRegistration
        exclude = ['user', 'status', 'submission_date', 'last_updated', 
                   'approved_date', 'approved_by', 'rejection_reason', 
                   'additional_info_request']
        widgets = {
            'business_name': forms.TextInput(attrs={'class': 'form-control'}),
            'business_type': forms.Select(attrs={'class': 'form-select'}, choices=[
                ('retail', 'Retail Store'),
                ('grocery', 'Grocery Store'),
                ('pharmacy', 'Pharmacy'),
                ('convenience', 'Convenience Store'),
                ('department', 'Department Store'),
                ('wholesale', 'Wholesale Supplier'),
                ('other', 'Other')
            ]),
            'business_registration_number': forms.TextInput(attrs={'class': 'form-control'}),
            'tax_id': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'website': forms.URLInput(attrs={'class': 'form-control'}),
            'address_line1': forms.TextInput(attrs={'class': 'form-control'}),
            'address_line2': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state_province': forms.TextInput(attrs={'class': 'form-control'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'years_in_business': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'number_of_employees': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'emergency_contact_name': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'accepts_government_vouchers': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'has_priority_supply_agreement': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        
        # Validate tax ID matches confirmation
        tax_id = cleaned_data.get('tax_id')
        confirm_tax_id = cleaned_data.get('confirm_tax_id')
        
        if tax_id and confirm_tax_id and tax_id != confirm_tax_id:
            self.add_error('confirm_tax_id', "Tax ID confirmation does not match")
        
        # Validate business registration matches confirmation
        business_reg = cleaned_data.get('business_registration_number')
        confirm_business_reg = cleaned_data.get('confirm_business_registration')
        
        if business_reg and confirm_business_reg and business_reg != confirm_business_reg:
            self.add_error('confirm_business_registration', "Business registration confirmation does not match")
        
        return cleaned_data


class RegistrationUpdateForm(forms.ModelForm):
    """Form for updating a merchant registration with additional information"""
    class Meta:
        model = MerchantRegistration
        exclude = ['user', 'status', 'submission_date', 'last_updated', 
                   'approved_date', 'approved_by', 'rejection_reason']
        widgets = {
            'additional_info_request': forms.Textarea(attrs={'class': 'form-control', 'readonly': True}),
            'business_name': forms.TextInput(attrs={'class': 'form-control'}),
            'business_type': forms.Select(attrs={'class': 'form-select'}, choices=[
                ('retail', 'Retail Store'),
                ('grocery', 'Grocery Store'),
                ('pharmacy', 'Pharmacy'),
                ('convenience', 'Convenience Store'),
                ('department', 'Department Store'),
                ('wholesale', 'Wholesale Supplier'),
                ('other', 'Other')
            ]),
            'business_registration_number': forms.TextInput(attrs={'class': 'form-control'}),
            'tax_id': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'website': forms.URLInput(attrs={'class': 'form-control'}),
            'address_line1': forms.TextInput(attrs={'class': 'form-control'}),
            'address_line2': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state_province': forms.TextInput(attrs={'class': 'form-control'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'years_in_business': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'number_of_employees': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'emergency_contact_name': forms.TextInput(attrs={'class': 'form-control'}),
            'emergency_contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'accepts_government_vouchers': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'has_priority_supply_agreement': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class MerchantProfileForm(forms.ModelForm):
    """Form for updating merchant profile"""
    class Meta:
        model = MerchantProfile
        exclude = ['user', 'is_active', 'registration_date', 'last_compliance_check',
                  'compliance_status', 'current_rating', 'compliance_score',
                  'total_sales', 'critical_items_sold']
        widgets = {
            'business_name': forms.TextInput(attrs={'class': 'form-control'}),
            'business_type': forms.Select(attrs={'class': 'form-select'}, choices=[
                ('retail', 'Retail Store'),
                ('grocery', 'Grocery Store'),
                ('pharmacy', 'Pharmacy'),
                ('convenience', 'Convenience Store'),
                ('department', 'Department Store'),
                ('wholesale', 'Wholesale Supplier'),
                ('other', 'Other')
            ]),
            'business_registration_number': forms.TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'tax_id': forms.TextInput(attrs={'class': 'form-control', 'readonly': True}),
            'contact_phone': forms.TextInput(attrs={'class': 'form-control'}),
            'contact_email': forms.EmailInput(attrs={'class': 'form-control'}),
            'website': forms.URLInput(attrs={'class': 'form-control'}),
            'membership_level': forms.Select(attrs={'class': 'form-select', 'disabled': True}),
        }


class MerchantStaffForm(forms.ModelForm):
    """Form for managing merchant staff"""
    user = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="User"
    )
    
    class Meta:
        model = MerchantStaff
        exclude = ['merchant', 'added_on', 'last_login']
        widgets = {
            'position': forms.TextInput(attrs={'class': 'form-control'}),
            'is_manager': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'can_process_sales': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'can_manage_inventory': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'can_view_reports': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class LocationForm(forms.ModelForm):
    """Form for managing merchant locations"""
    class Meta:
        model = MerchantLocation
        exclude = ['merchant', 'created_at', 'last_updated', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'address_line1': forms.TextInput(attrs={'class': 'form-control'}),
            'address_line2': forms.TextInput(attrs={'class': 'form-control'}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state_province': forms.TextInput(attrs={'class': 'form-control'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'manager_name': forms.TextInput(attrs={'class': 'form-control'}),
            'opening_hours': forms.TextInput(attrs={'class': 'form-control'}),
            'has_curbside_pickup': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'has_delivery': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
        }


class DocumentUploadForm(forms.ModelForm):
    """Form for uploading merchant documents"""
    class Meta:
        model = MerchantDocument
        exclude = ['merchant', 'uploaded_at', 'is_verified', 'verified_by', 'verification_date']
        widgets = {
            'document_type': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'expires_at': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }
