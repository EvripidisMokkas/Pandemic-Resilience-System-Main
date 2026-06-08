from django.contrib import admin
from .models import (FamilyMember, FamilyVaccinationRecord, NotificationPreference, 
                   PublicProfile, ItemSearch, ItemReservation, StockAlert,
                   VaccinationCertificate, VaccinationSchedule, VaccinationReminder,
                   VaccinationVerification)

@admin.register(FamilyMember)
class FamilyMemberAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'relationship', 'user', 'date_of_birth', 'is_minor', 'prs_id')
    list_filter = ('relationship', 'is_minor', 'created_at')
    search_fields = ('first_name', 'last_name', 'user__username', 'prs_id', 'national_id')
    date_hierarchy = 'created_at'
    readonly_fields = ('is_minor',)

@admin.register(FamilyVaccinationRecord)
class FamilyVaccinationRecordAdmin(admin.ModelAdmin):
    list_display = ('family_member', 'vaccine_name', 'dose_number', 'date_administered', 'verified')
    list_filter = ('verified', 'vaccine_name', 'date_administered')
    search_fields = ('family_member__first_name', 'family_member__last_name', 'vaccine_name')
    date_hierarchy = 'date_administered'
    raw_id_fields = ('family_member', 'verified_by')

@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'notification_type', 'notification_method', 'enabled')
    list_filter = ('notification_type', 'notification_method', 'enabled')
    search_fields = ('user__username', 'user__email')

@admin.register(PublicProfile)
class PublicProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone_number', 'city', 'state_province', 'has_completed_profile')
    list_filter = ('has_completed_profile', 'country', 'created_at')
    search_fields = ('user__username', 'user__email', 'phone_number', 'city')
    date_hierarchy = 'created_at'

@admin.register(ItemSearch)
class ItemSearchAdmin(admin.ModelAdmin):
    list_display = ('user', 'item_type', 'search_location', 'radius_km', 'search_date', 'results_count')
    list_filter = ('item_type', 'search_date', 'radius_km')
    search_fields = ('user__username', 'item_type', 'search_location')
    date_hierarchy = 'search_date'
    readonly_fields = ('search_date', 'results_count', 'ip_address', 'user_agent')

@admin.register(ItemReservation)
class ItemReservationAdmin(admin.ModelAdmin):
    list_display = ('user', 'inventory_item', 'merchant_location', 'quantity', 'status', 'reservation_date', 'expiration_date')
    list_filter = ('status', 'reservation_date', 'merchant_location')
    search_fields = ('user__username', 'inventory_item__name', 'confirmation_code')
    date_hierarchy = 'reservation_date'
    readonly_fields = ('confirmation_code', 'reservation_date')

@admin.register(StockAlert)
class StockAlertAdmin(admin.ModelAdmin):
    list_display = ('user', 'item_type', 'preferred_location', 'status', 'created_at', 'expiration_date')
    list_filter = ('status', 'item_type', 'created_at')
    search_fields = ('user__username', 'item_type', 'preferred_location')
    date_hierarchy = 'created_at'
    readonly_fields = ('created_at', 'notification_count')

@admin.register(VaccinationCertificate)
class VaccinationCertificateAdmin(admin.ModelAdmin):
    list_display = ('certificate_number', 'vaccination_record', 'issue_date', 'expiry_date', 'status')
    list_filter = ('status', 'issue_date', 'expiry_date')
    search_fields = ('certificate_number', 'vaccination_record__vaccine_name', 'vaccination_record__family_member__first_name', 'vaccination_record__family_member__last_name')
    date_hierarchy = 'issue_date'
    readonly_fields = ('certificate_number', 'issue_date', 'qr_code')
    
@admin.register(VaccinationSchedule)
class VaccinationScheduleAdmin(admin.ModelAdmin):
    list_display = ('family_member', 'vaccine_name', 'dose_number', 'scheduled_date', 'completed')
    list_filter = ('completed', 'scheduled_date', 'vaccine_name')
    search_fields = ('family_member__first_name', 'family_member__last_name', 'vaccine_name')
    date_hierarchy = 'scheduled_date'
    raw_id_fields = ('family_member', 'vaccination_record')

@admin.register(VaccinationReminder)
class VaccinationReminderAdmin(admin.ModelAdmin):
    list_display = ('family_member', 'vaccination_schedule', 'reminder_date', 'status', 'notification_method')
    list_filter = ('status', 'notification_method', 'reminder_date')
    search_fields = ('family_member__first_name', 'family_member__last_name', 'vaccination_schedule__vaccine_name')
    date_hierarchy = 'reminder_date'
    raw_id_fields = ('user', 'family_member', 'vaccination_schedule')

@admin.register(VaccinationVerification)
class VaccinationVerificationAdmin(admin.ModelAdmin):
    list_display = ('certificate', 'verification_date', 'result', 'verification_method')
    list_filter = ('result', 'verification_method', 'verification_date')
    search_fields = ('certificate__certificate_number', 'verified_by__username')
    date_hierarchy = 'verification_date'
    readonly_fields = ('verification_date', 'ip_address', 'user_agent')
