from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
import uuid
import datetime
from django.utils import timezone

# For encryption and decryption of sensitive data
from audit.encryption import encrypt_data, decrypt_data


class Role(models.Model):
    """Role model for defining user permissions"""
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, null=True)
    # Permissions for each role
    can_view_dashboard = models.BooleanField(default=False)
    can_manage_users = models.BooleanField(default=False)
    can_manage_critical_items = models.BooleanField(default=False)
    can_verify_vaccination = models.BooleanField(default=False)
    can_update_stock = models.BooleanField(default=False)
    can_access_reports = models.BooleanField(default=False)
    
    def __str__(self):
        return self.name


class UserManager(BaseUserManager):
    """Custom user manager for the User model"""
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """Custom user model for the PRS system"""
    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    
    # Keep the field name the same for migration compatibility, but use properties to handle encryption
    national_id = models.CharField(max_length=50, unique=True)
    date_of_birth = models.DateField(null=True)
    
    # Generated PRS ID
    prs_id = models.CharField(max_length=50, unique=True)
    
    # User role and type
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='users')
    is_merchant = models.BooleanField(default=False)
    
    # Additional fields for pandemic response
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state_province = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    country = models.CharField(max_length=100, default='United Kingdom')
    
    # Family relationships - for handling dependents under 18
    parent_guardian = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='dependents')
    
    # Django-required fields
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(auto_now_add=True)
    last_updated = models.DateTimeField(auto_now=True)
    
    objects = UserManager()
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name', 'national_id', 'date_of_birth']
    
    def __str__(self):
        return f"{self.full_name} ({self.prs_id})"
    
    # We'll implement field-level encryption in a later phase
    # For now, we've kept the field names the same for backward compatibility
    
    def save(self, *args, **kwargs):
        # Generate PRS ID if not provided
        if not self.prs_id:
            self.prs_id = self.generate_prs_id()
        super().save(*args, **kwargs)
    
    @staticmethod
    def generate_prs_id():
        """Generate a unique PRS ID with format PRS-YYYYMMDD-XXXX"""
        today = timezone.now().strftime('%Y%m%d')
        random_suffix = uuid.uuid4().hex[:4].upper()
        return f"PRS-{today}-{random_suffix}"
