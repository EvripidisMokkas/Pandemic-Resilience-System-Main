from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from datetime import timedelta

from users.models import User


class CriticalItemCategory(models.Model):
    """Categories for critical items (e.g., Medical Supplies, Groceries)"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    priority_level = models.IntegerField(default=5)  # 1-10 scale, 10 being highest priority
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        verbose_name_plural = "Critical item categories"


class CriticalItem(models.Model):
    """Critical items subject to purchase limitations during pandemic"""
    name = models.CharField(max_length=200)
    category = models.ForeignKey(CriticalItemCategory, on_delete=models.CASCADE, related_name='items')
    description = models.TextField(blank=True, null=True)
    sku = models.CharField(max_length=50, unique=True)  # Stock Keeping Unit
    unit_of_measure = models.CharField(max_length=20, default='item')  # item, box, kg, liter, etc.
    is_active = models.BooleanField(default=True)
    image = models.ImageField(upload_to='critical_items/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.sku})"


class PurchaseLimit(models.Model):
    """Purchase limitations for critical items"""
    PERIOD_CHOICES = [
        ('daily', 'Daily'),
        ('weekly', 'Weekly'),
        ('monthly', 'Monthly'),
        ('one-time', 'One-time')
    ]
    
    DOB_SCHEDULE_CHOICES = [
        ('none', 'No Schedule'),
        ('day-of-week', 'Day of Week'),
        ('even-odd', 'Even/Odd Days'),
        ('last-digit', 'Last Digit')
    ]
    
    item = models.ForeignKey(CriticalItem, on_delete=models.CASCADE, related_name='purchase_limits')
    quantity_limit = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        validators=[MinValueValidator(0.01)]
    )
    period = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='daily')
    dob_schedule_type = models.CharField(
        max_length=20, 
        choices=DOB_SCHEDULE_CHOICES, 
        default='none',
        verbose_name="Date of Birth Schedule Type"
    )
    dob_schedule_detail = models.JSONField(
        blank=True, 
        null=True, 
        help_text="JSON configuration for the DOB schedule (e.g., {\"0,2,4,6,8\": \"Monday\", \"1,3,5,7,9\": \"Tuesday\"}"
    )
    active_from = models.DateTimeField(default=timezone.now)
    active_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.item.name} - {self.quantity_limit} per {self.period}"
    
    def is_active(self):
        now = timezone.now()
        if self.active_until and now > self.active_until:
            return False
        return now >= self.active_from
    
    def can_purchase(self, user, quantity):
        """Check if a user can purchase the requested quantity based on limits and DOB schedule"""
        # First check if the limit is active
        if not self.is_active():
            return True, "No active purchase limits"
        
        # Check DOB schedule restrictions
        if self.dob_schedule_type != 'none' and user.date_of_birth:
            dob = user.date_of_birth
            today = timezone.now().date()
            
            if self.dob_schedule_type == 'day-of-week' and self.dob_schedule_detail:
                # Example: last digit of birth year determines shopping day
                year_last_digit = str(dob.year)[-1]
                allowed_days = []
                
                for digits, day in self.dob_schedule_detail.items():
                    if year_last_digit in digits.split(','):
                        allowed_days.append(day)
                
                weekday = today.strftime("%A")
                if weekday not in allowed_days:
                    return False, f"Purchase allowed only on {', '.join(allowed_days)}"
            
            elif self.dob_schedule_type == 'even-odd':
                # Even/odd day of month matched to even/odd birth day
                if (today.day % 2) != (dob.day % 2):
                    if today.day % 2 == 0:
                        return False, "Purchase allowed only for even birth dates today"
                    else:
                        return False, "Purchase allowed only for odd birth dates today"
            
            elif self.dob_schedule_type == 'last-digit' and self.dob_schedule_detail:
                # Last digit of birth day determines allowed days of month
                day_last_digit = str(dob.day)[-1]
                allowed_days = []
                
                for digit, days in self.dob_schedule_detail.items():
                    if day_last_digit == digit:
                        allowed_days = [int(d) for d in days.split(',')]
                
                if today.day not in allowed_days:
                    return False, f"Purchase allowed only on days: {', '.join(map(str, allowed_days))}"
        
        # Check quantity limits
        if self.period == 'one-time':
            # Check if user has ever purchased this item before
            previous_purchases = Purchase.objects.filter(
                user=user,
                item=self.item
            ).exists()
            
            if previous_purchases:
                return False, "One-time purchase limit reached"
        else:
            # Calculate date range based on period
            now = timezone.now()
            if self.period == 'daily':
                start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            elif self.period == 'weekly':
                start_date = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            else:  # monthly
                start_date = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            # Sum up purchases in the period
            period_purchases = Purchase.objects.filter(
                user=user,
                item=self.item,
                purchase_date__gte=start_date,
                purchase_date__lte=now
            ).aggregate(total=models.Sum('quantity'))
            
            total_purchased = period_purchases['total'] or 0
            remaining = self.quantity_limit - total_purchased
            
            if remaining < quantity:
                return False, f"Purchase limit reached. You can only purchase {remaining} more {self.item.unit_of_measure}(s) in this {self.period} period."
        
        return True, "Purchase allowed"


class Merchant(models.Model):
    """Merchants selling critical items"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='merchant_profile')
    business_name = models.CharField(max_length=200)
    business_id = models.CharField(max_length=50, unique=True)  # Business registration number
    address = models.TextField()
    city = models.CharField(max_length=100)
    state_province = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default='United Kingdom')
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    website = models.URLField(blank=True, null=True)
    verified = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.business_name


class MerchantLocation(models.Model):
    """Physical locations for merchants (allowing multiple store locations)"""
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name='locations')
    name = models.CharField(max_length=200)  # Store name or identifier
    address = models.TextField()
    city = models.CharField(max_length=100)
    state_province = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100, default='United Kingdom')
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.name} ({self.merchant.business_name})"


class Inventory(models.Model):
    """Inventory of critical items at merchant locations"""
    location = models.ForeignKey(MerchantLocation, on_delete=models.CASCADE, related_name='inventory')
    item = models.ForeignKey(CriticalItem, on_delete=models.CASCADE, related_name='inventory')
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Inventories"
        unique_together = ['location', 'item']
    
    def __str__(self):
        return f"{self.item.name} at {self.location.name}: {self.quantity} {self.item.unit_of_measure}(s)"


class Purchase(models.Model):
    """Record of critical item purchases"""
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='purchases')
    item = models.ForeignKey(CriticalItem, on_delete=models.PROTECT, related_name='purchases')
    merchant_location = models.ForeignKey(MerchantLocation, on_delete=models.PROTECT, related_name='purchases')
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    purchase_date = models.DateTimeField(default=timezone.now)
    verified_by_merchant = models.BooleanField(default=True)
    transaction_reference = models.CharField(max_length=100, unique=True)
    notes = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"{self.user} purchased {self.quantity} {self.item.unit_of_measure}(s) of {self.item.name}"
    
    def save(self, *args, **kwargs):
        # Generate transaction reference if not provided
        if not self.transaction_reference:
            now = timezone.now().strftime('%Y%m%d%H%M%S')
            self.transaction_reference = f"PUR-{now}-{self.user.id}-{self.item.id}"
        
        # Update inventory
        inventory, created = Inventory.objects.get_or_create(
            location=self.merchant_location,
            item=self.item,
            defaults={'quantity': 0}
        )
        
        # Decrease inventory (if a new purchase)
        if self.pk is None:
            inventory.quantity = max(0, inventory.quantity - self.quantity)
            inventory.save()
        
        super().save(*args, **kwargs)
