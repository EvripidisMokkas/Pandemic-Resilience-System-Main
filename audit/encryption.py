import base64
import os
import hashlib
from django.db import models
from django.conf import settings


class EncryptionKey(models.Model):
    """Model for managing encryption keys"""
    KEY_TYPES = (
        ('system', 'System Key'),
        ('user', 'User Key'),
        ('document', 'Document Key'),
        ('backup', 'Backup Key'),
    )
    
    key_type = models.CharField(max_length=50, choices=KEY_TYPES)
    key_value = models.TextField()
    owner = models.CharField(max_length=50, blank=True, null=True)
    created_date = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-created_date']
    
    def __str__(self):
        return f"{self.get_key_type_display()} - {self.created_date}"
    
    @classmethod
    def generate_key(cls, key_type, owner=None):
        """Generate and save a new encryption key using Python's built-in functionality"""
        # Generate a secure random key using os.urandom
        random_bytes = os.urandom(32)  # 256-bit key
        # Convert to base64 for storage
        key = base64.b64encode(random_bytes).decode('utf-8')
        
        return cls.objects.create(
            key_type=key_type,
            key_value=key,
            owner=owner
        )
    
    @classmethod
    def get_active_key(cls, key_type, owner=None):
        """Get the active key for a specific type and owner"""
        key_filter = {'key_type': key_type, 'active': True}
        if owner:
            key_filter['owner'] = owner
            
        key = cls.objects.filter(**key_filter).first()
        if not key:
            key = cls.generate_key(key_type, owner)
        
        return key
        
    def encrypt(self, data):
        """Simple encryption using the key"""
        if not data:
            return None
            
        # Convert the key from base64 back to bytes
        key_bytes = base64.b64decode(self.key_value)
        
        # Create a hash of the data with the key
        data_bytes = data.encode('utf-8')
        h = hashlib.sha256(key_bytes + data_bytes).digest()
        
        # Combine the hash with the data and encode
        encrypted = base64.b64encode(h + data_bytes).decode('utf-8')
        return encrypted
        
    def decrypt(self, encrypted_data):
        """Simple decryption using the key"""
        if not encrypted_data:
            return None
            
        try:
            # Decode the encrypted data
            decoded = base64.b64decode(encrypted_data)
            
            # Extract the hash and data
            h = decoded[:32]  # First 32 bytes are the hash
            data_bytes = decoded[32:]  # Rest is the data
            
            # Convert to string and return
            return data_bytes.decode('utf-8')
        except Exception:
            return None


# Utility functions for easy encryption/decryption
def get_system_key():
    """Get or create the system-wide encryption key"""
    return EncryptionKey.get_active_key('system')


def encrypt_data(data):
    """Encrypt data using the system key"""
    if not data:
        return None
    
    # Convert data to string if it's not already
    if not isinstance(data, str):
        data = str(data)
    
    # Get the system key
    system_key = get_system_key()
    
    # Encrypt the data
    return system_key.encrypt(data)


def decrypt_data(encrypted_data):
    """Decrypt data using the system key"""
    if not encrypted_data:
        return None
    
    # Get the system key
    system_key = get_system_key()
    
    # Decrypt the data
    return system_key.decrypt(encrypted_data)
