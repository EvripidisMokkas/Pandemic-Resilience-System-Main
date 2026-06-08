from rest_framework import serializers
from users.models import User, Role
from vaccination.models import VaccinationRecord
from documents.models import Document
from audit.models import AuditLog
from audit.encryption import EncryptionKey


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ['id', 'name', 'description']


class UserSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    role_id = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(),
        source='role',
        write_only=True
    )
    password = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'full_name', 'email', 'phone', 'national_id', 'prs_id', 
                 'role', 'role_id', 'password', 'date_joined']
        read_only_fields = ['id', 'date_joined']
    
    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user
    
    def update(self, instance, validated_data):
        if 'password' in validated_data:
            password = validated_data.pop('password')
            instance.set_password(password)
        return super().update(instance, validated_data)


class VaccinationRecordSerializer(serializers.ModelSerializer):
    user_name = serializers.ReadOnlyField(source='user.full_name')
    
    class Meta:
        model = VaccinationRecord
        fields = ['id', 'user', 'user_name', 'vaccine_name', 'date_administered', 
                 'dose_number', 'provider', 'lot_number', 'expiration_date', 'created_at']
        read_only_fields = ['id', 'created_at']


class DocumentSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.ReadOnlyField(source='uploaded_by.full_name')
    file_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Document
        fields = ['id', 'file_type', 'file', 'file_url', 'uploaded_by', 'uploaded_by_name', 
                 'related_record', 'upload_date']
        read_only_fields = ['id', 'upload_date', 'file_url']
    
    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and hasattr(obj.file, 'url') and request:
            return request.build_absolute_uri(obj.file.url)
        return None


class AuditLogSerializer(serializers.ModelSerializer):
    user_name = serializers.ReadOnlyField(source='user.full_name')
    
    class Meta:
        model = AuditLog
        fields = ['id', 'user', 'user_name', 'action', 'entity_affected', 'record_id', 
                 'ip_address', 'timestamp', 'details']
        read_only_fields = fields
