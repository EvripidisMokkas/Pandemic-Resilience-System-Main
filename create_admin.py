import os
import sys
import django
from datetime import datetime

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'prs_project.settings')
django.setup()

# Import models after Django is set up
from users.models import User, Role
from django.utils import timezone
import uuid

def create_admin_user():
    print("Creating admin user...")
    
    # Check if admin role exists, create if it doesn't
    try:
        admin_role = Role.objects.get(name='Administrator')
        print("Found existing Administrator role")
    except Role.DoesNotExist:
        print("Creating Administrator role...")
        admin_role = Role.objects.create(
            name='Administrator',
            description='Full system access',
            can_view_dashboard=True,
            can_manage_users=True,
            can_manage_critical_items=True,
            can_verify_vaccination=True,
            can_update_stock=True,
            can_access_reports=True
        )
        print("Administrator role created")
    
    # Check if admin user exists
    admin_email = 'admin@prs.gov'
    if User.objects.filter(email=admin_email).exists():
        print(f"Admin user with email {admin_email} already exists")
        return
    
    # Create admin user
    admin_user = User.objects.create_user(
        email=admin_email,
        password='Admin123!',
        full_name='System Administrator',
        national_id='ADMIN-ID-1234',
        date_of_birth=datetime(1980, 1, 1).date(),
        prs_id='ADMIN-' + str(uuid.uuid4())[:8].upper(),
        role=admin_role,
        is_staff=True,
        is_superuser=True
    )
    
    print(f"Admin user created successfully with email: {admin_email} and password: Admin123!")
    print("Please change this password after first login.")

if __name__ == "__main__":
    create_admin_user()
