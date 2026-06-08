from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404

from users.models import User, Role
from vaccination.models import VaccinationRecord
from documents.models import Document
from audit.models import AuditLog
from audit.utils import log_action
from .serializers import (
    UserSerializer, RoleSerializer, VaccinationRecordSerializer,
    DocumentSerializer, AuditLogSerializer
)


class IsAdminOrGovernmentOfficial(permissions.BasePermission):
    """
    Permission to only allow admins or government officials to access
    """
    def has_permission(self, request, view):
        return request.user.is_staff or (
            hasattr(request.user, 'role') and 
            request.user.role.name == 'Government Official'
        )


class UserViewSet(viewsets.ModelViewSet):
    """
    API endpoint for users
    """
    queryset = User.objects.all()
    serializer_class = UserSerializer
    
    def get_permissions(self):
        if self.action == 'create':
            return [permissions.AllowAny()]
        elif self.action in ['update', 'partial_update', 'destroy']:
            return [permissions.IsAuthenticated()]
        else:
            return [IsAdminOrGovernmentOfficial()]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
            return User.objects.all()
        else:
            return User.objects.filter(id=user.id)
    
    def perform_create(self, serializer):
        user = serializer.save()
        if self.request.user.is_authenticated:
            log_action(
                request=self.request,
                action='create',
                entity_affected='User',
                record_id=user.id,
                details=f"Created user: {user.email}"
            )
    
    def perform_update(self, serializer):
        user = serializer.save()
        log_action(
            request=self.request,
            action='update',
            entity_affected='User',
            record_id=user.id,
            details=f"Updated user: {user.email}"
        )
    
    def perform_destroy(self, instance):
        log_action(
            request=self.request,
            action='delete',
            entity_affected='User',
            record_id=instance.id,
            details=f"Deleted user: {instance.email}"
        )
        instance.delete()


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for roles
    """
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAdminOrGovernmentOfficial]


class VaccinationRecordViewSet(viewsets.ModelViewSet):
    """
    API endpoint for vaccination records
    """
    serializer_class = VaccinationRecordSerializer
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        else:
            return [IsAdminOrGovernmentOfficial()]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
            return VaccinationRecord.objects.all()
        elif hasattr(user, 'role') and user.role.name == 'Merchant':
            # Merchants can see limited information
            return VaccinationRecord.objects.all()
        else:
            # Public members can only see their own records
            return VaccinationRecord.objects.filter(user=user)
    
    def perform_create(self, serializer):
        record = serializer.save()
        log_action(
            request=self.request,
            action='create',
            entity_affected='VaccinationRecord',
            record_id=record.id,
            details=f"Created vaccination record for user ID: {record.user.id}"
        )
    
    def perform_update(self, serializer):
        record = serializer.save()
        log_action(
            request=self.request,
            action='update',
            entity_affected='VaccinationRecord',
            record_id=record.id,
            details=f"Updated vaccination record for user ID: {record.user.id}"
        )
    
    def perform_destroy(self, instance):
        log_action(
            request=self.request,
            action='delete',
            entity_affected='VaccinationRecord',
            record_id=instance.id,
            details=f"Deleted vaccination record for user ID: {instance.user.id}"
        )
        instance.delete()


class DocumentViewSet(viewsets.ModelViewSet):
    """
    API endpoint for documents
    """
    serializer_class = DocumentSerializer
    
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.IsAuthenticated()]
        else:
            return [IsAdminOrGovernmentOfficial()]
    
    def get_queryset(self):
        user = self.request.user
        if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
            return Document.objects.all()
        else:
            # Other users can only see their own documents
            return Document.objects.filter(uploaded_by=user)
    
    def perform_create(self, serializer):
        serializer.save(uploaded_by=self.request.user)
        log_action(
            request=self.request,
            action='create',
            entity_affected='Document',
            record_id=serializer.instance.id,
            details=f"Uploaded document: {serializer.instance.file.name}"
        )
    
    def perform_destroy(self, instance):
        log_action(
            request=self.request,
            action='delete',
            entity_affected='Document',
            record_id=instance.id,
            details=f"Deleted document: {instance.file.name}"
        )
        instance.delete()


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for audit logs
    """
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminOrGovernmentOfficial]
    
    def get_queryset(self):
        return AuditLog.objects.all().select_related('user')
