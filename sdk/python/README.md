# Pandemic Resilience System Python SDK

A Python SDK for integrating with the Pandemic Resilience System API, with full support for NHS FHIR and other international vaccination record standards.

## Installation

```bash
pip install prs-client
```

## Features

- Full FHIR standard support (R4)
- Authentication and authorization
- Vaccination record management
- Support for various country-specific formats:
  - NHS (UK)
  - US CDC
  - EU Digital COVID Certificate
  - Australian My Health Record
- Offline capabilities with synchronization
- Comprehensive error handling and logging

## Quick Start

```python
from prs_client import PRSClient

# Initialize client with your API key
client = PRSClient(api_key="your_api_key_here", base_url="https://api.pandemicresilience.example.com")

# Authenticate a user
client.authenticate(username="johndoe", password="secure_password")

# Get vaccination records
vaccination_records = client.get_vaccination_records()

# Create a new vaccination record
new_record = client.create_vaccination_record({
    "vaccine_name": "COVID-19 Vaccine",
    "date_administered": "2023-01-15T10:30:00Z",
    "lot_number": "ABC123",
    "site": "Left Arm",
    "administered_by": "Dr. Smith"
})

# Convert to FHIR format
fhir_record = client.to_fhir(new_record)

# Validate a FHIR resource
validation_result = client.validate_fhir(fhir_record)
```

## FHIR Integration

The SDK provides comprehensive support for FHIR resources, particularly focusing on vaccination and immunization records:

```python
# Import FHIR specific modules
from prs_client.fhir import FHIRClient

# Initialize FHIR client
fhir_client = client.fhir

# Get immunization resources in FHIR format
immunizations = fhir_client.get_immunizations()

# Create a new immunization in FHIR format
new_immunization = fhir_client.create_immunization({
    "resourceType": "Immunization",
    "status": "completed",
    "vaccineCode": {
        "text": "COVID-19 Vaccine"
    },
    "patient": {
        "reference": "Patient/123"
    },
    "occurrenceDateTime": "2023-01-15T10:30:00Z",
    "lotNumber": "ABC123"
})
```

## Country-Specific Formats

The SDK supports conversion between different country-specific vaccination record formats:

```python
# Convert NHS record to FHIR
nhs_record = client.nhs.parse_record(nhs_data)
fhir_record = client.nhs.to_fhir(nhs_record)

# Convert FHIR to EU Digital COVID Certificate
eu_dcc = client.eu_dcc.from_fhir(fhir_record)

# Convert US CDC record to FHIR
cdc_record = client.us_cdc.parse_record(cdc_data)
fhir_record = client.us_cdc.to_fhir(cdc_record)
```

## Error Handling

```python
from prs_client.exceptions import PRSApiError, PRSAuthError, PRSValidationError

try:
    client.create_vaccination_record({})
except PRSValidationError as e:
    print(f"Validation error: {e}")
except PRSAuthError as e:
    print(f"Authentication error: {e}")
except PRSApiError as e:
    print(f"API error: {e}")
```

## Documentation

For complete documentation, visit [https://docs.pandemicresilience.example.com/sdk/python](https://docs.pandemicresilience.example.com/sdk/python)

## License

MIT License
