from django import forms
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Role

User = get_user_model()


class UserRegistrationForm(UserCreationForm):
    """Custom user registration form"""
    # Add date of birth field
    date_of_birth = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        help_text="Date of birth is required for PRS identity verification and purchase eligibility."
    )
    
    class Meta:
        model = User
        fields = ['full_name', 'email', 'phone', 'national_id', 'date_of_birth', 'role', 'password1', 'password2']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make email field required
        self.fields['email'].required = True
        # Make role selection required
        self.fields['role'] = forms.ModelChoiceField(
            queryset=Role.objects.all(),
            required=True,
            widget=forms.Select(attrs={'class': 'form-select'})
        )
        # Make national_id required
        self.fields['national_id'].required = True
        
        # Add address fields
        self.fields['address'] = forms.CharField(
            max_length=255,
            required=False,
            widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2})
        )
        self.fields['city'] = forms.CharField(
            max_length=100,
            required=False,
            widget=forms.TextInput(attrs={'class': 'form-control'})
        )
        self.fields['postal_code'] = forms.CharField(
            max_length=20,
            required=False,
            widget=forms.TextInput(attrs={'class': 'form-control'})
        )
    
    def save(self, commit=True):
        user = super().save(commit=False)
        
        # Handle address fields if provided
        if 'address' in self.cleaned_data:
            user.address = self.cleaned_data['address']
        if 'city' in self.cleaned_data:
            user.city = self.cleaned_data['city']
        if 'postal_code' in self.cleaned_data:
            user.postal_code = self.cleaned_data['postal_code']
            
        # Let the model generate the PRS ID using our enhanced mechanism
        # The model's save method will handle this automatically
        
        if commit:
            user.save()
        return user


class UserProfileForm(forms.ModelForm):
    """Form for updating user profile"""
    
    date_of_birth = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        disabled=True,  # Cannot change DOB after registration for security reasons
    )
    
    class Meta:
        model = User
        fields = ['full_name', 'email', 'phone', 'address', 'city', 'state_province', 'postal_code', 'country']
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make fields required
        self.fields['full_name'].required = True
        self.fields['email'].required = True
        
        # If we have an instance, set the date_of_birth initial value
        if self.instance and hasattr(self.instance, 'date_of_birth'):
            try:
                self.initial['date_of_birth'] = self.instance.date_of_birth
            except Exception:
                # If decryption fails or any other issue, skip setting the field
                pass
        self.fields['email'].required = True


class UserEditForm(forms.ModelForm):
    """Form for administrators to edit user information"""
    
    class Meta:
        model = User
        fields = [
            'full_name', 'email', 'phone', 'national_id', 'date_of_birth', 
            'role', 'is_merchant', 'is_active', 'address', 'city', 
            'state_province', 'postal_code', 'country'
        ]
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make fields required
        self.fields['full_name'].required = True
        self.fields['email'].required = True
        self.fields['national_id'].required = True
        self.fields['date_of_birth'].required = True
        
        # Style the role field
        self.fields['role'] = forms.ModelChoiceField(
            queryset=Role.objects.all(),
            required=True,
            widget=forms.Select(attrs={'class': 'form-select'})
        )
        
        # Style the is_merchant and is_active fields
        self.fields['is_merchant'] = forms.BooleanField(
            required=False,
            widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            help_text="Check if this user represents a business that sells critical items"
        )
        
        self.fields['is_active'] = forms.BooleanField(
            required=False,
            widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            help_text="Uncheck to deactivate this user's account"
        )
        
        # Style the date field
        self.fields['date_of_birth'].widget = forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
