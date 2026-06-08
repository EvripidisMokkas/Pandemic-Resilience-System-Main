from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import MerchantRegistration, MerchantProfile, MerchantStaff


@receiver(post_save, sender=MerchantRegistration)
def handle_merchant_registration_save(sender, instance, created, **kwargs):
    """Signal handler for merchant registration status changes"""
    # We don't need to create a MerchantProfile here since it's already created in the approve() method
    # This handler is now only used for other signal handling if needed
    pass


@receiver(post_save, sender=MerchantProfile)
def handle_merchant_profile_save(sender, instance, created, **kwargs):
    """Signal handler for merchant profile creation"""
    if created:
        # When a new merchant profile is created, automatically make the user a manager
        MerchantStaff.objects.create(
            merchant=instance,
            user=instance.user,
            position='Owner/Manager',
            can_manage_staff=True,
            can_process_sales=True,
            can_manage_inventory=True,
            can_view_reports=True
        )
