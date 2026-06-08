from django.db import models
from django.utils import timezone
from django.core.validators import RegexValidator, MinValueValidator
from django.conf import settings
from django.urls import reverse
import uuid

from users.models import User
from supply_chain.models import CriticalItem, MerchantLocation, Inventory, Purchase, PurchaseLimit


class MerchantRegistration(models.Model):
    """Model for merchant registration applications"""
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('additional_info', 'Additional Information Required')
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='merchant_registration')
    business_name = models.CharField(max_length=255)
    business_type = models.CharField(max_length=100)
    business_registration_number = models.CharField(max_length=50)
    tax_id = models.CharField(max_length=50)
    contact_phone = models.CharField(max_length=20, validators=[
        RegexValidator(regex=r'^\+?\d{10,15}$', message='Phone number must be entered in the format: "+999999999". 10-15 digits allowed.')
    ])
    contact_email = models.EmailField()
    website = models.URLField(blank=True, null=True)
    
    # Address details
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100)
    state_province = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100)
    
    # Verification documents
    business_license = models.FileField(upload_to='merchant_documents/licenses/', blank=True, null=True)
    tax_document = models.FileField(upload_to='merchant_documents/tax/', blank=True, null=True)
    identity_proof = models.FileField(upload_to='merchant_documents/identity/', blank=True, null=True)
    
    # Registration status tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    submission_date = models.DateTimeField(auto_now_add=True)
    last_updated = models.DateTimeField(auto_now=True)
    approved_date = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_merchants')
    rejection_reason = models.TextField(blank=True, null=True)
    additional_info_request = models.TextField(blank=True, null=True)
    
    # Additional business information
    years_in_business = models.PositiveIntegerField(default=0)
    number_of_employees = models.PositiveIntegerField(default=1)
    emergency_contact_name = models.CharField(max_length=255, blank=True, null=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True, null=True)
    accepts_government_vouchers = models.BooleanField(default=False)
    has_priority_supply_agreement = models.BooleanField(default=False)
    notes = models.TextField(blank=True, null=True)
    
    class Meta:
        ordering = ['-submission_date']
        permissions = [
            ('approve_merchant', 'Can approve merchant registration'),
            ('reject_merchant', 'Can reject merchant registration'),
            ('request_additional_info', 'Can request additional information')
        ]
    
    def __str__(self):
        return f"{self.business_name} ({self.get_status_display()})"
    
    def approve(self, approved_by):
        """Approve a merchant registration"""
        self.status = 'approved'
        self.approved_by = approved_by
        self.approved_date = timezone.now()
        self.save()
        
        # Update the user's merchant status
        self.user.is_merchant = True
        self.user.save()
        
        # Create merchant profile
        MerchantProfile.objects.create(
            user=self.user,
            business_name=self.business_name,
            business_type=self.business_type,
            business_registration_number=self.business_registration_number,
            tax_id=self.tax_id,
            contact_phone=self.contact_phone,
            contact_email=self.contact_email
        )
        
    def reject(self, reason):
        """Reject a merchant registration with a reason"""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.save()
        
    def request_info(self, request):
        """Request additional information from the merchant"""
        self.status = 'additional_info'
        self.additional_info_request = request
        self.save()


class MerchantProfile(models.Model):
    """Model for approved merchant profiles"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='merchant_portal_profile')
    business_name = models.CharField(max_length=255)
    business_type = models.CharField(max_length=100)
    business_registration_number = models.CharField(max_length=50)
    tax_id = models.CharField(max_length=50)
    contact_phone = models.CharField(max_length=20)
    contact_email = models.EmailField()
    website = models.URLField(blank=True, null=True)
    
    # Merchant status
    is_active = models.BooleanField(default=True)
    membership_level = models.CharField(max_length=20, default='standard', choices=[
        ('standard', 'Standard'),
        ('premium', 'Premium'),
        ('essential', 'Essential Provider')
    ])
    registration_date = models.DateTimeField(auto_now_add=True)
    last_compliance_check = models.DateTimeField(null=True, blank=True)
    compliance_status = models.CharField(max_length=20, default='pending', choices=[
        ('compliant', 'Compliant'),
        ('non_compliant', 'Non-Compliant'),
        ('pending', 'Pending Review'),
        ('under_investigation', 'Under Investigation')
    ])
    
    # Business metrics
    current_rating = models.DecimalField(max_digits=3, decimal_places=1, default=5.0, validators=[MinValueValidator(0.0)])
    compliance_score = models.IntegerField(default=100, validators=[MinValueValidator(0)])
    total_sales = models.PositiveIntegerField(default=0)
    critical_items_sold = models.PositiveIntegerField(default=0)
    
    def __str__(self):
        return self.business_name
    
    def get_absolute_url(self):
        return reverse('merchant:profile_detail', args=[self.id])
    
    def get_locations(self):
        """Get all locations for this merchant"""
        return MerchantLocation.objects.filter(merchant=self)
    
    def get_inventory_status(self):
        """Get inventory status across all locations"""
        locations = self.get_locations()
        return Inventory.objects.filter(location__in=locations)
    
    def check_compliance(self):
        """Check merchant compliance status"""
        # This would contain the logic for compliance checking
        # For now just update the timestamp
        self.last_compliance_check = timezone.now()
        self.save()
        

class MerchantDocument(models.Model):
    """Model for additional merchant documents"""
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='documents')
    document_type = models.CharField(max_length=50, choices=[
        ('license', 'Business License'),
        ('tax', 'Tax Document'),
        ('identity', 'Identity Proof'),
        ('compliance', 'Compliance Certificate'),
        ('insurance', 'Insurance Document'),
        ('other', 'Other Document')
    ])
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    file = models.FileField(upload_to='merchant_documents/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_merchant_documents')
    verification_date = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.merchant.business_name} - {self.get_document_type_display()} - {self.title}"
    
    def verify(self, user):
        """Mark document as verified"""
        self.is_verified = True
        self.verified_by = user
        self.verification_date = timezone.now()
        self.save()
    
    class Meta:
        ordering = ['-uploaded_at']


class MerchantStaff(models.Model):
    """Model for merchant staff members"""
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='staff')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='merchant_staff_positions')
    position = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
    can_manage_inventory = models.BooleanField(default=False)
    can_view_reports = models.BooleanField(default=False)
    can_process_sales = models.BooleanField(default=True)
    can_manage_staff = models.BooleanField(default=False)
    date_added = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.user.get_full_name()} - {self.position} at {self.merchant.business_name}"


class ItemCategory(models.Model):
    """Categories for inventory items"""
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='item_categories')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Item categories"
        unique_together = ['name', 'merchant']
        ordering = ['name']
    
    def __str__(self):
        return self.name


class Item(models.Model):
    """Model for items in the merchant inventory"""
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='items')
    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=50)
    category = models.ForeignKey(ItemCategory, on_delete=models.SET_NULL, null=True, related_name='items')
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    is_critical = models.BooleanField(default=False)
    critical_item = models.ForeignKey(CriticalItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='merchant_items')
    low_stock_threshold = models.PositiveIntegerField(default=5)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['merchant', 'sku']
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.sku})"
    
    def get_inventory_status(self):
        """Get inventory status across all locations"""
        return InventoryItem.objects.filter(item=self)
    
    def get_total_quantity(self):
        """Get total quantity across all locations"""
        return InventoryItem.objects.filter(item=self).aggregate(
            total=models.Sum('quantity'))['total'] or 0
    
    def is_low_stock(self):
        """Check if any location has this item in low stock"""
        return InventoryItem.objects.filter(
            item=self, 
            quantity__gt=0,
            quantity__lte=self.low_stock_threshold
        ).exists()
    
    def is_out_of_stock(self):
        """Check if all locations are out of stock for this item"""
        locations_count = self.merchant.get_locations().count()
        out_of_stock_count = InventoryItem.objects.filter(
            item=self, 
            quantity=0
        ).count()
        return locations_count > 0 and out_of_stock_count == locations_count


class InventoryItem(models.Model):
    """Model for tracking inventory items by location"""
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='inventory_items')
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='inventory')
    location = models.ForeignKey(MerchantLocation, on_delete=models.CASCADE, related_name='merchant_inventory')
    quantity = models.PositiveIntegerField(default=0)
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['item', 'location']
        ordering = ['item__name']
        verbose_name_plural = "Inventory items"
    
    def __str__(self):
        return f"{self.item.name} at {self.location.name}: {self.quantity}"
    
    def update_quantity(self, new_quantity, reason, notes="", updated_by=None):
        """Update inventory quantity and create history record"""
        if new_quantity < 0:
            new_quantity = 0
            
        previous_quantity = self.quantity
        self.quantity = new_quantity
        self.save()
        
        # Create history record
        InventoryHistory.objects.create(
            inventory_item=self,
            previous_quantity=previous_quantity,
            new_quantity=new_quantity,
            reason=reason,
            notes=notes,
            updated_by=updated_by
        )
    
    def get_history(self):
        """Get history records for this inventory item"""
        return InventoryHistory.objects.filter(inventory_item=self).order_by('-timestamp')
    
    def is_low_stock(self):
        """Check if this item is in low stock at this location"""
        return 0 < self.quantity <= self.item.low_stock_threshold
    
    def get_status(self):
        """Get the stock status"""
        if self.quantity <= 0:
            return 'out_of_stock'
        elif self.quantity <= self.item.low_stock_threshold:
            return 'low_stock'
        else:
            return 'in_stock'


class InventoryHistory(models.Model):
    """Model for tracking inventory changes"""
    REASON_CHOICES = [
        ('restock', 'Restock'),
        ('inventory_count', 'Inventory Count'),
        ('sale', 'Sale'),
        ('damaged', 'Damaged/Lost'),
        ('returned', 'Customer Return'),
        ('transfer', 'Location Transfer'),
        ('adjustment', 'Adjustment'),
        ('other', 'Other')
    ]
    
    inventory_item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name='history')
    timestamp = models.DateTimeField(auto_now_add=True)
    previous_quantity = models.PositiveIntegerField()
    new_quantity = models.PositiveIntegerField()
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    notes = models.TextField(blank=True, null=True)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='inventory_updates')
    
    class Meta:
        verbose_name_plural = "Inventory history"
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.inventory_item.item.name} - {self.previous_quantity} to {self.new_quantity}"
    
    def get_change(self):
        """Get the quantity change value"""
        return self.new_quantity - self.previous_quantity


class CustomerVerification(models.Model):
    """Model for tracking customer verification attempts"""
    STATUS_CHOICES = [
        ('verified', 'Verified'),
        ('not_found', 'Customer Not Found'),
        ('invalid_id', 'Invalid PRS-ID Format'),
        ('error', 'System Error')
    ]
    
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='verifications')
    location = models.ForeignKey(MerchantLocation, on_delete=models.CASCADE, related_name='verifications')
    prs_id = models.CharField(max_length=50)  # Store even if invalid
    timestamp = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='customer_verifications')
    verification_method = models.CharField(max_length=20, default='prs_id', choices=[
        ('prs_id', 'PRS-ID Entry'),
        ('qr_code', 'QR Code Scan'),
        ('manual', 'Manual Verification')
    ])
    notes = models.TextField(blank=True, null=True)
    
    # Only set if verification is successful
    customer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='merchant_verifications')
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.prs_id} - {self.get_status_display()} on {self.timestamp.strftime('%Y-%m-%d %H:%M')}"


class EligibilityCheck(models.Model):
    """Model for tracking eligibility checks for purchases"""
    RESULT_CHOICES = [
        ('eligible', 'Eligible'),
        ('quantity_limit', 'Quantity Limit Exceeded'),
        ('schedule_restriction', 'Schedule Restriction'),
        ('one_time_limit', 'One-time Limit Reached'),
        ('other', 'Other Restriction')
    ]
    
    verification = models.ForeignKey(CustomerVerification, on_delete=models.CASCADE, related_name='eligibility_checks')
    item = models.ForeignKey(CriticalItem, on_delete=models.CASCADE, related_name='eligibility_checks')
    quantity_requested = models.DecimalField(max_digits=10, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    message = models.TextField(blank=True, null=True)  # Explanation of result
    checked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='eligibility_checks')
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"{self.verification.prs_id} - {self.item.name} ({self.quantity_requested}) - {self.get_result_display()}"


class PurchaseRecord(models.Model):
    """Model for tracking purchases made through the merchant portal"""
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='purchase_records')
    purchase = models.OneToOneField(Purchase, on_delete=models.CASCADE, related_name='merchant_record')
    eligibility_check = models.OneToOneField(EligibilityCheck, on_delete=models.SET_NULL, null=True, blank=True, related_name='resulting_purchase')
    transaction_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='recorded_purchases')
    
    class Meta:
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"Transaction {self.transaction_id} - {self.purchase.item.name}"
        
    def generate_receipt(self):
        """Generate a receipt for the purchase"""
        # Placeholder for receipt generation functionality
        return f"Receipt for transaction {self.transaction_id}"
