from django import forms
from django.utils import timezone
from .models import (
    CriticalItemCategory, CriticalItem, PurchaseLimit, 
    Merchant, MerchantLocation, Inventory, Purchase
)
from users.models import User


class CriticalItemCategoryForm(forms.ModelForm):
    """Form for Critical Item Category management"""
    class Meta:
        model = CriticalItemCategory
        fields = ['name', 'description', 'priority_level']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'priority_level': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 10})
        }


class CriticalItemForm(forms.ModelForm):
    """Form for Critical Item management"""
    class Meta:
        model = CriticalItem
        fields = ['name', 'category', 'description', 'sku', 'unit_of_measure', 'is_active', 'image']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'sku': forms.TextInput(attrs={'class': 'form-control'}),
            'unit_of_measure': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'image': forms.FileInput(attrs={'class': 'form-control'})
        }


class PurchaseLimitForm(forms.ModelForm):
    """Form for Purchase Limit management"""
    class Meta:
        model = PurchaseLimit
        fields = [
            'item', 'quantity_limit', 'period', 'dob_schedule_type', 
            'dob_schedule_detail', 'active_from', 'active_until'
        ]
        widgets = {
            'item': forms.Select(attrs={'class': 'form-select'}),
            'quantity_limit': forms.NumberInput(attrs={'class': 'form-control', 'min': 0.01, 'step': '0.01'}),
            'period': forms.Select(attrs={'class': 'form-select'}),
            'dob_schedule_type': forms.Select(attrs={'class': 'form-select'}),
            'dob_schedule_detail': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'active_from': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'active_until': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'})
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['active_from'].initial = timezone.now()
        self.fields['active_until'].required = False
        self.fields['dob_schedule_detail'].required = False
        self.fields['dob_schedule_detail'].help_text = (
            'Enter JSON configuration for schedule. For example: {"0,2,4,6,8": "Monday", "1,3,5,7,9": "Tuesday"} '
            'for Day of Week schedule, or {"0": "1,3,5,7,9", "1": "2,4,6,8,10"} for Last Digit schedule.'
        )


class MerchantForm(forms.ModelForm):
    """Form for Merchant management"""
    class Meta:
        model = Merchant
        fields = [
            'user', 'business_name', 'business_id', 'address', 'city', 
            'state_province', 'postal_code', 'country', 'phone', 
            'email', 'website', 'verified', 'active'
        ]
        widgets = {
            'user': forms.Select(attrs={'class': 'form-select'}),
            'business_name': forms.TextInput(attrs={'class': 'form-control'}),
            'business_id': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state_province': forms.TextInput(attrs={'class': 'form-control'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'website': forms.URLInput(attrs={'class': 'form-control'}),
            'verified': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'active': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filter to show only users with merchant role
        self.fields['user'].queryset = User.objects.filter(is_merchant=True)
        self.fields['website'].required = False


class MerchantLocationForm(forms.ModelForm):
    """Form for Merchant Location management"""
    class Meta:
        model = MerchantLocation
        fields = [
            'merchant', 'name', 'address', 'city', 'state_province', 
            'postal_code', 'country', 'phone', 'email', 
            'latitude', 'longitude', 'is_active'
        ]
        widgets = {
            'merchant': forms.Select(attrs={'class': 'form-select'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'city': forms.TextInput(attrs={'class': 'form-control'}),
            'state_province': forms.TextInput(attrs={'class': 'form-control'}),
            'postal_code': forms.TextInput(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = False
        self.fields['latitude'].required = False
        self.fields['longitude'].required = False


class InventoryForm(forms.ModelForm):
    """Form for Inventory management"""
    class Meta:
        model = Inventory
        fields = ['location', 'item', 'quantity']
        widgets = {
            'location': forms.Select(attrs={'class': 'form-select'}),
            'item': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'step': '0.01'})
        }


class PurchaseForm(forms.ModelForm):
    """Form for Purchase record management"""
    class Meta:
        model = Purchase
        fields = ['user', 'item', 'merchant_location', 'quantity', 'purchase_date', 'verified_by_merchant', 'notes']
        widgets = {
            'user': forms.Select(attrs={'class': 'form-select'}),
            'item': forms.Select(attrs={'class': 'form-select'}),
            'merchant_location': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 0.01, 'step': '0.01'}),
            'purchase_date': forms.DateTimeInput(attrs={'class': 'form-control', 'type': 'datetime-local'}),
            'verified_by_merchant': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2})
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['purchase_date'].initial = timezone.now()
        self.fields['notes'].required = False
