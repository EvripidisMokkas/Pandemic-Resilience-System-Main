"""
Setup script for Pandemic Resilience System (PRS)
This script helps in setting up the Django project with initial data
"""
import os
import sys
import subprocess
import webbrowser

def run_command(command):
    """Run a command and return its output"""
    process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout, stderr = process.communicate()
    if process.returncode != 0:
        print(f"Error executing command: {command}")
        print(stderr.decode())
        return False
    return stdout.decode()

def setup_database():
    """Set up the database with migrations and initial data"""
    print("Setting up database...")
    
    # Remove existing database if it exists
    if os.path.exists('db.sqlite3'):
        os.remove('db.sqlite3')
        print("Removed existing database.")
    
    # Ensure each app has a migrations directory with __init__.py
    for app in ['users', 'vaccination', 'documents', 'dashboard', 'api', 'audit']:
        migrations_dir = os.path.join(app, 'migrations')
        if not os.path.exists(migrations_dir):
            os.makedirs(migrations_dir)
            print(f"Created migrations directory for {app}")
        
        init_file = os.path.join(migrations_dir, '__init__.py')
        if not os.path.exists(init_file):
            with open(init_file, 'w') as f:
                pass  # Create empty file
            print(f"Created __init__.py in {migrations_dir}")
    
    # Create initial migrations for the users app first (since other apps may depend on it)
    print("Creating initial users migrations...")
    if not run_command("python manage.py makemigrations users"):
        print("Failed to create users migrations.")
        return False
    
    # Apply just the users migrations first
    print("Applying users migrations...")
    if not run_command("python manage.py migrate users"):
        print("Failed to apply users migrations.")
        return False
    
    # Create and apply migrations for the built-in Django apps
    print("Applying Django built-in migrations...")
    if not run_command("python manage.py migrate auth") or not run_command("python manage.py migrate admin") or not run_command("python manage.py migrate contenttypes") or not run_command("python manage.py migrate sessions"):
        print("Failed to apply Django built-in migrations.")
        return False
    
    # Now create migrations for the remaining apps
    print("Creating migrations for remaining apps...")
    for app in ['vaccination', 'documents', 'dashboard', 'api', 'audit']:
        cmd = f"python manage.py makemigrations {app}"
        print(f"Creating migrations for {app}...")
        if not run_command(cmd):
            print(f"Failed to create migrations for {app}, but continuing...")
    
    # Apply all remaining migrations
    print("Applying remaining migrations...")
    if not run_command("python manage.py migrate"):
        print("Warning: Some migrations may not have been applied.")
    
    # Load fixtures
    print("Loading initial data...")
    if not run_command("python manage.py loaddata fixtures/initial_data.json"):
        print("Failed to load initial data.")
        return False
    
    print("Database setup complete!")
    return True

def run_development_server():
    """Run the Django development server"""
    print("Starting development server...")
    server_url = "http://127.0.0.1:8000"
    print(f"Server will be available at: {server_url}")
    
    # Open browser
    webbrowser.open(server_url)
    
    # Run server
    run_command("python manage.py runserver")

def main():
    """Main setup function"""
    print("=" * 50)
    print("Pandemic Resilience System (PRS) - Setup")
    print("=" * 50)
    
    # Check if Django is installed
    print("Checking dependencies...")
    try:
        import django
        print(f"Django version: {django.get_version()}")
    except ImportError:
        print("Django is not installed. Installing dependencies...")
        if not run_command("pip install -r requirements.txt"):
            print("Failed to install dependencies. Please run 'pip install -r requirements.txt' manually.")
            return
    
    # Setup database
    if not setup_database():
        print("Database setup failed. Please check the error messages.")
        return
    
    # Print credentials
    print("\nSetup complete! You can now log in with the following credentials:")
    print("Email: alice@gov.org")
    print("Password: Admin@123")
    print("\nAlternatively, you can create a new account by registering.")
    
    # Ask user if they want to run the server
    response = input("\nDo you want to start the development server now? (y/n): ")
    if response.lower() == 'y':
        run_development_server()
    else:
        print("\nTo start the server later, run: python manage.py runserver")
        print("Then access the application at: http://127.0.0.1:8000")

if __name__ == "__main__":
    main()
