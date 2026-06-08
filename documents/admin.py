from django.contrib import admin
from .models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('file_type', 'uploaded_by', 'related_record', 'upload_date')
    list_filter = ('file_type', 'upload_date')
    search_fields = ('uploaded_by__full_name', 'uploaded_by__email', 'file')
    date_hierarchy = 'upload_date'
