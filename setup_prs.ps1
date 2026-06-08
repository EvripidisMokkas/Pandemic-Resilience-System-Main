# ============================================================================
# PRS (Pandemic Resilience System) Automated Setup Script
# ============================================================================
# This script automates the complete setup of the PRS system including:
# - Python installation check
# - Virtual environment creation
# - Dependencies installation
# - Database initialization
# - Default roles & superuser creation
# - Server startup
# ============================================================================

# Ensure we stop on errors
$ErrorActionPreference = "Stop"

# Header function for better readability
function Write-Header {
    param([string]$Title)
    Write-Host "`n===================================================================" -ForegroundColor Cyan
    Write-Host "  $Title" -ForegroundColor Cyan
    Write-Host "===================================================================" -ForegroundColor Cyan
}

# Success message function
function Write-Success {
    param([string]$Message)
    Write-Host "✅ $Message" -ForegroundColor Green
}

# Error message function
function Write-Error {
    param([string]$Message)
    Write-Host "❌ $Message" -ForegroundColor Red
}

# Step 1: Check if Python is installed
Write-Header "Checking Python Installation"

# Define potential Python command names to try
$pythonCommands = @("python", "python3", "py")
$pythonCommand = $null
$pythonVersion = $null

# Try each command until we find one that works
foreach ($cmd in $pythonCommands) {
    try {
        $versionOutput = & $cmd --version 2>&1
        if ($?) {
            $pythonCommand = $cmd
            $pythonVersion = $versionOutput
            break
        }
    } catch {
        # Command not found or error, try next
        continue
    }
}

if ($pythonCommand) {
    Write-Success "Python is installed: $pythonVersion using command '$pythonCommand'"
    # Create an alias so the rest of the script can use 'python'
    Set-Alias -Name python -Value $pythonCommand -Scope Script
} else {
    Write-Error "Python is not installed or not in PATH"
    Write-Host "Checked for commands: $($pythonCommands -join ', ')" -ForegroundColor Yellow
    Write-Host "Please install Python 3.8+ from https://www.python.org/downloads/" -ForegroundColor Yellow
    Write-Host "Make sure to check 'Add Python to PATH' during installation" -ForegroundColor Yellow
    exit 1
}

# Step 2: Create and activate virtual environment
Write-Header "Setting up Virtual Environment"
if (-not (Test-Path "venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    Write-Success "Virtual environment created"
} else {
    Write-Host "Virtual environment already exists" -ForegroundColor Yellow
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& .\venv\Scripts\Activate.ps1
Write-Success "Virtual environment activated"

# Step 3: Install dependencies
Write-Header "Installing Dependencies"
Write-Host "Installing required packages from requirements.txt..." -ForegroundColor Yellow

# Use python -m pip to avoid launcher errors
try {
    # First attempt: use python -m pip
    python -m pip install -r requirements.txt
    Write-Success "All dependencies installed"
} catch {
    Write-Host "Error with pip install, retrying with alternative method..." -ForegroundColor Yellow
    try {
        # Second attempt: use direct module installation
        python -m pip install --no-cache-dir -r requirements.txt
        Write-Success "All dependencies installed using no-cache-dir"
    } catch {
        Write-Error "Failed to install dependencies: $_"
        Write-Host "Please try manually installing packages from requirements.txt" -ForegroundColor Yellow
        Write-Host "Command: python -m pip install -r requirements.txt" -ForegroundColor Yellow
        exit 1
    }
}

# Step 4: Initialize database
Write-Header "Database Initialization"

# Run migrations
Write-Host "Running database migrations..." -ForegroundColor Yellow
python manage.py makemigrations
python manage.py migrate
Write-Success "Database migrations completed"

# Step 5: Create initial roles and superuser
Write-Header "Creating Initial User Roles"

# Create roles
Write-Host "Setting up default roles and superuser..." -ForegroundColor Yellow

# Check if create_admin.py exists, if not create it
if (-not (Test-Path "create_admin.py")) {
    Write-Host "Creating admin setup script..." -ForegroundColor Yellow
    @"
import os
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'prs_project.settings')
django.setup()

from users.models import Role, User

# Create default roles if they don't exist
def create_roles():
    roles = [
        {'name': 'System Administrator', 'description': 'Full system access'},
        {'name': 'Government Official', 'description': 'Access to government portal'},
        {'name': 'Healthcare Provider', 'description': 'Access to healthcare features'},
        {'name': 'Merchant', 'description': 'Access to merchant portal'},
        {'name': 'Public User', 'description': 'Access to public features'}
    ]
    
    for role_data in roles:
        role, created = Role.objects.get_or_create(
            name=role_data['name'],
            defaults={'description': role_data['description']}
        )
        if created:
            print(f"Created role: {role.name}")
        else:
            print(f"Role already exists: {role.name}")
    
    return Role.objects.get(name='System Administrator')

# Create a superuser
def create_superuser(admin_role):
    try:
        if not User.objects.filter(email='admin@example.com').exists():
            User.objects.create_superuser(
                email='admin@example.com',
                password='Admin123!',
                first_name='System',
                last_name='Administrator',
                role=admin_role
            )
            print("Superuser created successfully!")
        else:
            print("Superuser already exists")
    except Exception as e:
        print(f"Error creating superuser: {e}")

if __name__ == '__main__':
    print("Creating default roles and superuser...")
    admin_role = create_roles()
    create_superuser(admin_role)
    print("Setup completed!")
"@ | Out-File -FilePath "create_admin.py" -Encoding utf8
}

# Run the admin creation script
Write-Host "Creating default roles and superuser..." -ForegroundColor Yellow
python create_admin.py

Write-Success "Default roles and superuser created"
Write-Host "Superuser Credentials:" -ForegroundColor Yellow
Write-Host "  Email: admin@example.com" -ForegroundColor Yellow
Write-Host "  Password: Admin123!" -ForegroundColor Yellow
Write-Host "  ⚠️ PLEASE CHANGE THIS PASSWORD AFTER FIRST LOGIN ⚠️" -ForegroundColor Red

# Step 6: Collect static files
Write-Header "Collecting Static Files"
python manage.py collectstatic --noinput
Write-Success "Static files collected"

# Step 7: Create a batch file for running the server if it doesn't exist
if (-not (Test-Path "run_prs.bat")) {
    Write-Header "Creating Server Startup Script"
    @"
@echo off
echo ===================================================================
echo   PANDEMIC RESILIENCE SYSTEM (PRS) SERVER
echo ===================================================================
echo.
echo Starting PRS Server...
call venv\Scripts\activate.bat
python manage.py runserver 8080
"@ | Out-File -FilePath "run_prs.bat" -Encoding ascii
    Write-Success "Server startup script created (run_prs.bat)"
}

# Step 8: Start the server
Write-Header "Setup Complete!"
Write-Host "The PRS system has been successfully set up" -ForegroundColor Green
Write-Host "To start the server, run: " -NoNewline
Write-Host ".\run_prs.bat" -ForegroundColor Yellow
Write-Host "Or execute the following command: " -NoNewline
Write-Host "python manage.py runserver 8080" -ForegroundColor Yellow
Write-Host "`nAccess the application at: " -NoNewline
Write-Host "http://127.0.0.1:8080" -ForegroundColor Cyan

Write-Host "`n===================================================================" -ForegroundColor Green
Write-Host "  SETUP COMPLETED SUCCESSFULLY" -ForegroundColor Green
Write-Host "===================================================================" -ForegroundColor Green

# Offer to start the server now
$startNow = Read-Host "Would you like to start the server now? (y/n)"
if ($startNow -eq "y" -or $startNow -eq "Y") {
    Write-Header "Starting PRS Server"
    python manage.py runserver 8080
}
