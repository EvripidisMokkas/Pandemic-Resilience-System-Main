from django.db import models
from users.models import User
from vaccination.models import VaccinationRecord


def document_upload_path(instance, filename):
    """Define the upload path for documents"""
    return f'documents/{instance.file_type}/{filename}'


class Document(models.Model):
    """Model for handling document uploads"""
    FILE_TYPES = (
        ('vaccination_proof', 'Vaccination Proof'),
        ('identity', 'Identity Document'),
        ('medical_report', 'Medical Report'),
        ('other', 'Other'),
    )
    
    file_type = models.CharField(max_length=50, choices=FILE_TYPES)
    file = models.FileField(upload_to=document_upload_path)
    uploaded_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='uploaded_documents')
    related_record = models.ForeignKey(
        VaccinationRecord, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='documents'
    )
    upload_date = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.get_file_type_display()} - {self.file.name.split('/')[-1]}"
