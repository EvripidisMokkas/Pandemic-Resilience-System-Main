"""
WSGI config for Pandemic Resilience System project.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'prs_project.settings')

application = get_wsgi_application()
