from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse

from .models import (MerchantRegistration, MerchantProfile, MerchantDocument, MerchantStaff,
                   ItemCategory, Item, InventoryItem, InventoryHistory,
                   CustomerVerification, EligibilityCheck, PurchaseRecord)


@admin.register(MerchantRegistration)
class MerchantRegistrationAdmin(admin.ModelAdmin):
    list_display = ('business_name', 'user', 'business_type', 'status', 'submission_date', 'approved_date')
    list_filter = ('status', 'business_type', 'submission_date', 'country', 'city')
    search_fields = ('business_name', 'user__email', 'business_registration_number', 'tax_id')
    readonly_fields = ('submission_date', 'last_updated', 'approved_date')
    date_hierarchy = 'submission_date'
    fieldsets = (
        ('Business Information', {
            'fields': ('business_name', 'business_type', 'business_registration_number', 'tax_id',
                      'contact_phone', 'contact_email', 'website')
        }),
        ('Address', {
            'fields': ('address_line1', 'address_line2', 'city', 'state_province', 'postal_code', 'country')
        }),
        ('Documents', {
            'fields': ('business_license', 'tax_document', 'identity_proof')
        }),
        ('Status', {
            'fields': ('status', 'submission_date', 'last_updated', 'approved_date', 'approved_by',
                      'rejection_reason', 'additional_info_request')
        }),
        ('Additional Information', {
            'fields': ('years_in_business', 'number_of_employees', 'emergency_contact_name',
                      'emergency_contact_phone', 'accepts_government_vouchers',
                      'has_priority_supply_agreement', 'notes')
        })
    )
    
    def save_model(self, request, obj, form, change):
        if 'status' in form.changed_data:
            if obj.status == 'approved' and not obj.approved_by:
                obj.approved_by = request.user
                obj.approve(request.user)
        super().save_model(request, obj, form, change)


@admin.register(MerchantProfile)
class MerchantProfileAdmin(admin.ModelAdmin):
    list_display = ('business_name', 'user', 'membership_level', 'is_active', 'compliance_status', 'registration_date')
    list_filter = ('is_active', 'membership_level', 'compliance_status', 'business_type')
    search_fields = ('business_name', 'user__email', 'business_registration_number')
    readonly_fields = ('registration_date', 'last_compliance_check')
    date_hierarchy = 'registration_date'
    
    fieldsets = (
        ('Business Information', {
            'fields': ('user', 'business_name', 'business_type', 'business_registration_number', 'tax_id',
                      'contact_phone', 'contact_email', 'website')
        }),
        ('Status', {
            'fields': ('is_active', 'membership_level', 'registration_date', 'compliance_status', 'last_compliance_check')
        }),
        ('Metrics', {
            'fields': ('current_rating', 'compliance_score', 'total_sales', 'critical_items_sold')
        })
    )
    
    def locations_link(self, obj):
        count = obj.get_locations().count()
        url = reverse('admin:supply_chain_merchantlocation_changelist') + f'?merchant__id__exact={obj.id}'
        return format_html('<a href="{}">{} locations</a>', url, count)
    
    locations_link.short_description = 'Locations'


@admin.register(MerchantDocument)
class MerchantDocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'merchant', 'document_type', 'uploaded_at', 'is_verified', 'verified_by')
    list_filter = ('document_type', 'is_verified', 'uploaded_at')
    search_fields = ('title', 'merchant__business_name', 'description')
    readonly_fields = ('uploaded_at', 'verification_date')
    date_hierarchy = 'uploaded_at'
    
    fieldsets = (
        ('Document Information', {
            'fields': ('merchant', 'document_type', 'title', 'description', 'file', 'uploaded_at', 'expires_at')
        }),
        ('Verification', {
            'fields': ('is_verified', 'verified_by', 'verification_date')
        })
    )
    
    def save_model(self, request, obj, form, change):
        if 'is_verified' in form.changed_data and obj.is_verified and not obj.verified_by:
            obj.verify(request.user)
        super().save_model(request, obj, form, change)


@admin.register(MerchantStaff)
class MerchantStaffAdmin(admin.ModelAdmin):
    list_display = ('user', 'merchant', 'position', 'can_manage_staff', 'is_active', 'date_added')
    list_filter = ('can_manage_staff', 'is_active', 'can_process_sales', 'can_manage_inventory', 'can_view_reports')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'merchant__business_name', 'position')
    readonly_fields = ('date_added',)
    date_hierarchy = 'date_added'
    
    fieldsets = (
        ('Staff Information', {
            'fields': ('merchant', 'user', 'position', 'is_manager', 'is_active')
        }),
        ('Permissions', {
            'fields': ('can_process_sales', 'can_manage_inventory', 'can_view_reports')
        }),
        ('Activity', {
            'fields': ('added_on', 'last_login')
        })
    )


@admin.register(ItemCategory)
class ItemCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'merchant', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'merchant__business_name', 'description')


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'merchant', 'is_active', 'is_critical')
    list_filter = ('is_active', 'category', 'is_critical')
    search_fields = ('name', 'merchant__business_name', 'description')


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = ('item', 'location', 'quantity', 'last_updated')
    list_filter = ('location', 'item__is_critical')
    search_fields = ('item__name', 'location__name')
    date_hierarchy = 'last_updated'


@admin.register(InventoryHistory)
class InventoryHistoryAdmin(admin.ModelAdmin):
    list_display = ('inventory_item', 'timestamp', 'previous_quantity', 'new_quantity', 'reason')
    list_filter = ('reason', 'timestamp')
    search_fields = ('inventory_item__item__name', 'notes')
    date_hierarchy = 'timestamp'


@admin.register(CustomerVerification)
class CustomerVerificationAdmin(admin.ModelAdmin):
    list_display = ('prs_id', 'merchant', 'location', 'status', 'timestamp', 'verified_by')
    list_filter = ('status', 'verification_method', 'timestamp')
    search_fields = ('prs_id', 'merchant__business_name', 'customer__full_name', 'notes')
    date_hierarchy = 'timestamp'
    readonly_fields = ('timestamp',)


@admin.register(EligibilityCheck)
class EligibilityCheckAdmin(admin.ModelAdmin):
    list_display = ('verification', 'item', 'quantity_requested', 'result', 'timestamp')
    list_filter = ('result', 'timestamp')
    search_fields = ('verification__prs_id', 'item__name', 'message')
    date_hierarchy = 'timestamp'
    readonly_fields = ('timestamp',)


@admin.register(PurchaseRecord)
class PurchaseRecordAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'merchant', 'purchase', 'timestamp', 'recorded_by')
    list_filter = ('timestamp',)
    search_fields = ('transaction_id', 'merchant__business_name', 'purchase__user__full_name')
    date_hierarchy = 'timestamp'
    readonly_fields = ('timestamp', 'transaction_id')
