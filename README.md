# Pandemic Resilience System

Pandemic Resilience System (PRS) is a Django web platform for coordinating
public-health operations during a pandemic. It brings together vaccination
records, critical-supply inventory, merchant compliance, public services,
government reporting, document management, and auditable role-based access in
one system.

> **Project status:** Active prototype. The core web portals and integrations
> are implemented, while production hardening, broader automated testing,
> mobile/offline support, and deployment automation remain in progress.

## What PRS Does

PRS serves three main groups:

- **Government officials** monitor health and supply-chain data, manage
  policies, verify records, review reports, and oversee system activity.
- **Merchants** enroll businesses, manage locations and stock, record sales of
  critical goods, and check customer purchase eligibility.
- **Public members** manage profiles and family members, track vaccination
  records, find available critical items, check eligibility, and make
  reservations.

The platform also provides:

- Custom users, PRS IDs, roles, and granular role permissions
- JWT-authenticated REST APIs
- FHIR validation and Patient/Immunization endpoints
- Vaccination record upload, verification, reporting, and QR-code support
- Critical-item definitions, purchase restrictions, inventory, and stock alerts
- Merchant enrollment, verification, multi-location support, and sales history
- Public critical-item locator and reservation workflows
- Government dashboards, analytics, regional views, and data export
- Document and image management
- Audit logs, activity logging, security headers, and access middleware
- Mobile-oriented API routes and push-notification subscription endpoints
- Responsive server-rendered interfaces

## Technology

- Python and Django 4.2
- Django REST Framework and Simple JWT
- SQLite for the current development database
- HTML, CSS, and JavaScript templates
- WhiteNoise for static-file serving
- Pillow, ReportLab, and QRCode for media and generated documents
- `fhir.resources` for FHIR interoperability
- Leaflet and GeoJSON packages for location features
- Pytest for the test suite

## Project Layout

| Path | Responsibility |
| --- | --- |
| `prs_project/` | Django settings, root URLs, WSGI, and ASGI configuration |
| `users/` | Custom user model, roles, authentication, permissions, and security middleware |
| `dashboard/` | Main landing page and shared dashboards |
| `government/` | Government portal, oversight, analytics, and reporting |
| `merchant/` | Merchant enrollment, locations, inventory, sales, and compliance |
| `public/` | Public portal, family management, locator, and reservations |
| `supply_chain/` | Critical items, stock, limits, eligibility, and supply workflows |
| `vaccination/` | Vaccination records, verification, reporting, and certificates |
| `documents/` | Uploaded document management |
| `audit/` | Security and activity audit records |
| `api/` | REST, JWT, FHIR, and mobile API endpoints |
| `integration/` | Integration-related implementation and support files |
| `sdk/` | Client SDK resources |
| `templates/` | Shared Django templates |
| `static/` | Source static assets |
| `media/` | Development-uploaded media |
| `fixtures/` | Initial data fixtures |
| `tests/` | Unit, integration, API, mobile, and FHIR tests |

## Requirements

- Python 3.8 or newer
- `pip`
- PowerShell for the automated Windows setup script
- Git, if cloning the repository

## Quick Start

### Windows Automated Setup

The PowerShell setup script creates a virtual environment, installs packages,
applies migrations, creates initial roles and an administrator, and collects
static files.

```powershell
Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process
.\setup_prs.ps1
```

After setup, start the application with:

```powershell
.\run_prs.bat
```

Open `http://127.0.0.1:8080/`.

### Manual Setup

Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

On macOS or Linux, activate it with:

```bash
source venv/bin/activate
```

Install dependencies and initialize the database:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python create_admin.py
python manage.py collectstatic --noinput
```

Run the development server:

```bash
python manage.py runserver 8080
```

Then open `http://127.0.0.1:8080/`.

### Development Administrator

`create_admin.py` creates this development-only account:

- Email: `admin@prs.gov`
- Password: `Admin123!`

Change the password immediately. Never use the bundled credentials in a
shared, staging, or production environment.

## Configuration

Create a `.env` file in the project root. The current settings module reads:

```dotenv
DEBUG=True
SECRET_KEY=replace-with-a-long-random-secret
ALLOWED_HOSTS=localhost,127.0.0.1
```

Important current configuration behavior:

- The database is configured directly as `db.sqlite3` in
  `prs_project/settings.py`.
- Uploaded files are stored under `media/`.
- Collected static files are stored under `staticfiles/`.
- REST API authentication uses JWT by default.
- CORS currently allows all origins and must be restricted before deployment.

## Main Routes

| URL | Purpose |
| --- | --- |
| `/` | Main dashboard |
| `/admin/` | Django administration |
| `/accounts/` | Authentication and account management |
| `/government/` | Government portal |
| `/merchant/` | Merchant portal |
| `/public/` | Public portal |
| `/supply-chain/` | Supply-chain workflows |
| `/vaccination/` | Vaccination workflows |
| `/api/` | REST API root |

## API

Obtain and refresh JWTs:

```text
POST /api/token/
POST /api/token/refresh/
```

Core REST resources:

```text
/api/users/
/api/roles/
/api/vaccination-records/
/api/documents/
/api/audit-logs/
```

FHIR endpoints:

```text
/api/fhir/validate
/api/fhir/Patient
/api/fhir/Patient/{id}
/api/fhir/Immunization
/api/fhir/Immunization/{id}
```

Mobile and push-notification endpoints are available below `/api/mobile/`.
Except for token acquisition and explicitly public views, API access requires:

```http
Authorization: Bearer <access-token>
```

## Common Management Commands

```bash
# Create database migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Create an interactive superuser
python manage.py createsuperuser

# Load bundled initial data
python manage.py loaddata fixtures/initial_data.json

# Collect static assets
python manage.py collectstatic --noinput

# Check the Django configuration
python manage.py check
```

Avoid running `setup.py` against a database you need to keep: its database
setup routine removes the existing `db.sqlite3` before rebuilding it.

## Testing

Install the development test tools if they are not already available:

```bash
python -m pip install pytest pytest-django pytest-cov
```

Run all tests:

```bash
python run_tests.py --verbose
```

Run tests with terminal and HTML coverage reports:

```bash
python run_tests.py --coverage --html-report
```

Run a focused test module:

```bash
python run_tests.py --module tests/integration/fhir/test_core.py --verbose
```

Tests are grouped with `unit`, `integration`, `api`, `mobile`, and `fhir`
markers in `pytest.ini`.

## Security and Production Checklist

PRS handles sensitive health, identity, and purchasing data. Before any real
deployment:

- Replace all development credentials and rotate `SECRET_KEY`.
- Set `DEBUG=False` and configure a strict `ALLOWED_HOSTS` list.
- Restrict CORS instead of allowing every origin.
- Move from SQLite to an appropriately secured production database.
- Configure HTTPS, secure cookies, CSRF settings, and a trusted reverse proxy.
- Use private, access-controlled object storage for uploaded documents.
- Review role permissions, JWT lifetime, audit retention, and data encryption.
- Remove test data and verify that no secrets or personal data are committed.
- Run security, privacy, backup/restore, load, and disaster-recovery testing.
- Review applicable health-data and privacy regulations before processing
  real-world data.

This repository is a prototype and is not certified for clinical decisions,
emergency response, or regulatory compliance.

## Roadmap

Implemented work includes the main portals, core supply-chain and vaccination
workflows, FHIR support, secured APIs, responsive interfaces, and audit
features. Remaining priorities include:

- Broader unit, integration, security, and load-test coverage
- Production database and deployment configuration
- CI/CD, monitoring, alerting, backups, and disaster recovery
- Mobile-focused APIs, push notifications, and offline capabilities
- Complete administrator, user, API, and training documentation

See `PRS_PROJECT_PLAN.md` for the detailed implementation plan and
`INSTALLATION.md` for the extended Windows installation guide.

## Contributing

1. Create a focused branch for the change.
2. Follow the existing Django app boundaries and coding style.
3. Add or update tests for changed behavior.
4. Run `python manage.py check` and the relevant test suite.
5. Submit a pull request describing the change and its verification.

Do not commit `.env` files, databases, uploaded media, generated static files,
credentials, or real personal/health information.

## License

This project is available under the MIT License. See [LICENSE](LICENSE).
