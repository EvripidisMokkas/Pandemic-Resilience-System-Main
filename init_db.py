"""
Database initialization script for Pandemic Resilience System
Run this script after migrating the database to set up initial roles and admin user
"""
import os
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'prs_project.settings')
django.setup()

from users.models import Role, User
from django.utils import timezone


def setup_roles():
    """Create default roles if they don't exist"""
    role_data = [
        {
            'name': 'Government Official',
            'description': 'Can monitor vaccination and supply chain data'
        },
        {
            'name': 'Merchant',
            'description': 'Can manage pandemic-related supplies'
        },
        {
            'name': 'Public Member',
            'description': 'Can track vaccination records'
        }
    ]
    
    roles_created = 0
    for role in role_data:
        role_obj, created = Role.objects.get_or_create(
            name=role['name'],
            defaults={'description': role['description']}
        )
        if created:
            roles_created += 1
            print(f"Created role: {role['name']}")
    
    return roles_created


def setup_admin_user():
    """Create admin user if it doesn't exist"""
    # Get the Government Official role
    gov_role = Role.objects.get(name='Government Official')
    
    # Create admin user
    admin_data = {
        'full_name': 'Admin User',
        'email': 'admin@example.com',
        'national_id': 'ADMIN123',
        'prs_id': 'PRS001',
        'role': gov_role,
        'is_staff': True,
        'is_superuser': True
    }
    
    try:
        User.objects.get(email=admin_data['email'])
        print("Admin user already exists")
        return False
    except User.DoesNotExist:
        user = User.objects.create_user(
            email=admin_data['email'],
            password='Admin@123',  # Change this in production
            **{k: v for k, v in admin_data.items() if k != 'email'}
        )
        print(f"Created admin user: {admin_data['email']} with password: Admin@123")
        return True


if __name__ == '__main__':
    print("Initializing Pandemic Resilience System database...")
    
    # Setup roles
    roles_created = setup_roles()
    print(f"Created {roles_created} roles")
    
    # Setup admin user
    admin_created = setup_admin_user()
    
    print("Database initialization complete!")
