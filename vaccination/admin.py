from django.contrib import admin
from .models import VaccinationRecord, Vaccine, FHIRVaccinationRecord, VaccinationCertificate, VaccinationVerificationRequest


@admin.register(Vaccine)
class VaccineAdmin(admin.ModelAdmin):
    list_display = ('name', 'manufacturer', 'disease', 'required_doses', 'is_active')
    list_filter = ('is_active', 'disease', 'manufacturer')
    search_fields = ('name', 'manufacturer', 'disease')


@admin.register(VaccinationRecord)
class VaccinationRecordAdmin(admin.ModelAdmin):
    list_display = ('user', 'get_vaccine_name', 'date_administered', 'dose_number', 'provider', 'is_verified')
    list_filter = ('vaccine', 'date_administered', 'dose_number', 'is_verified')
    search_fields = ('user__full_name', 'user__email', 'provider', 'lot_number')
    date_hierarchy = 'date_administered'
    raw_id_fields = ('user', 'vaccine', 'verified_by')
    
    def get_vaccine_name(self, obj):
        return obj.vaccine.name
    get_vaccine_name.short_description = 'Vaccine'
    get_vaccine_name.admin_order_field = 'vaccine__name'


@admin.register(FHIRVaccinationRecord)
class FHIRVaccinationRecordAdmin(admin.ModelAdmin):
    list_display = ('vaccination_record', 'fhir_version', 'fhir_format', 'created_at')
    list_filter = ('fhir_format', 'fhir_version')
    raw_id_fields = ('vaccination_record',)


@admin.register(VaccinationCertificate)
class VaccinationCertificateAdmin(admin.ModelAdmin):
    list_display = ('user', 'certificate_id', 'certificate_type', 'issued_date', 'is_revoked')
    list_filter = ('certificate_type', 'is_revoked', 'issued_date')
    search_fields = ('user__full_name', 'user__email', 'certificate_id')
    raw_id_fields = ('user',)
    filter_horizontal = ('records',)


@admin.register(VaccinationVerificationRequest)
class VaccinationVerificationRequestAdmin(admin.ModelAdmin):
    list_display = ('record', 'requested_by', 'status', 'request_date', 'response_date')
    list_filter = ('status', 'request_date')
    search_fields = ('record__user__full_name', 'requested_by__full_name', 'notes')
    raw_id_fields = ('record', 'requested_by', 'response_by')
