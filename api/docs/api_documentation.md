# Pandemic Resilience System API Documentation

## Overview

The Pandemic Resilience System (PRS) API provides a comprehensive set of endpoints for integrating with the PRS platform. This documentation covers all available endpoints, authentication methods, and example requests and responses.

## Base URL

All API requests should be made to the following base URL:

```
https://api.pandemicresilience.org/v1
```

## Authentication

The PRS API uses API keys and HMAC signatures for authentication. To authenticate your requests, you need to include the following headers:

- `X-API-Key`: Your API key
- `X-API-Timestamp`: Current Unix timestamp
- `X-API-Signature`: HMAC-SHA256 signature of the request

### Generating the Signature

To generate the signature, concatenate your API key, the timestamp, and the request body (if any), and then create an HMAC-SHA256 hash using your API secret as the key.

```
message = api_key + "." + timestamp + "." + request_body
signature = hmac_sha256(message, api_secret)
```

### Example (Python)

```python
import hmac
import hashlib
import time

def generate_signature(api_key, api_secret, body=""):
    timestamp = str(int(time.time()))
    message = f"{api_key}.{timestamp}.{body}"
    signature = hmac.new(
        api_secret.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return {
        "X-API-Key": api_key,
        "X-API-Timestamp": timestamp,
        "X-API-Signature": signature
    }
```

## Rate Limiting

The API is subject to rate limits based on your subscription plan:

- Free: 100 requests per hour
- Basic: 1,000 requests per hour
- Premium: 10,000 requests per hour
- Enterprise: Custom rate limits

If you exceed your rate limit, the API will return a `429 Too Many Requests` response.

## Response Format

All API responses are in JSON format. Successful responses include a `data` field with the requested information. Error responses include an `error` field with an error code and message.

### Success Response Example

```json
{
  "data": {
    "id": "123",
    "name": "Example Resource"
  }
}
```

### Error Response Example

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Invalid request parameters",
    "details": {
      "name": "This field is required"
    }
  }
}
```

## Endpoints

### User Management

#### GET /users

Get a list of users.

**Parameters:**

- `page` (optional): Page number (default: 1)
- `page_size` (optional): Page size (default: 20)

**Response:**

```json
{
  "data": [
    {
      "id": "123",
      "username": "johndoe",
      "email": "john@example.com",
      "role": "Public"
    }
  ],
  "pagination": {
    "page": 1,
    "pageSize": 20,
    "totalCount": 100,
    "totalPages": 5,
    "hasNextPage": true,
    "hasPreviousPage": false
  }
}
```

#### GET /users/{id}

Get a specific user.

**Response:**

```json
{
  "data": {
    "id": "123",
    "username": "johndoe",
    "email": "john@example.com",
    "role": "Public"
  }
}
```

### Vaccination Records

#### GET /vaccination-records

Get a list of vaccination records.

**Parameters:**

- `user_id` (optional): Filter by user ID
- `page` (optional): Page number (default: 1)
- `page_size` (optional): Page size (default: 20)

**Response:**

```json
{
  "data": [
    {
      "id": "123",
      "user_id": "456",
      "vaccine_name": "COVID-19 Vaccine",
      "date_administered": "2023-01-15T10:30:00Z",
      "lot_number": "ABC123",
      "site": "Left Arm",
      "administered_by": "Dr. Smith",
      "notes": "First dose"
    }
  ],
  "pagination": {
    "page": 1,
    "pageSize": 20,
    "totalCount": 50,
    "totalPages": 3,
    "hasNextPage": true,
    "hasPreviousPage": false
  }
}
```

#### GET /vaccination-records/{id}

Get a specific vaccination record.

**Response:**

```json
{
  "data": {
    "id": "123",
    "user_id": "456",
    "vaccine_name": "COVID-19 Vaccine",
    "date_administered": "2023-01-15T10:30:00Z",
    "lot_number": "ABC123",
    "site": "Left Arm",
    "administered_by": "Dr. Smith",
    "notes": "First dose"
  }
}
```

#### POST /vaccination-records

Create a new vaccination record.

**Request:**

```json
{
  "user_id": "456",
  "vaccine_name": "COVID-19 Vaccine",
  "date_administered": "2023-01-15T10:30:00Z",
  "lot_number": "ABC123",
  "site": "Left Arm",
  "administered_by": "Dr. Smith",
  "notes": "First dose"
}
```

**Response:**

```json
{
  "data": {
    "id": "123",
    "user_id": "456",
    "vaccine_name": "COVID-19 Vaccine",
    "date_administered": "2023-01-15T10:30:00Z",
    "lot_number": "ABC123",
    "site": "Left Arm",
    "administered_by": "Dr. Smith",
    "notes": "First dose"
  }
}
```

### FHIR Integration

#### GET /fhir/Immunization

Get a list of immunization resources in FHIR format.

**Response:**

```json
{
  "resourceType": "Bundle",
  "type": "searchset",
  "total": 1,
  "entry": [
    {
      "resource": {
        "resourceType": "Immunization",
        "id": "123",
        "status": "completed",
        "vaccineCode": {
          "text": "COVID-19 Vaccine"
        },
        "patient": {
          "reference": "Patient/456"
        },
        "occurrenceDateTime": "2023-01-15T10:30:00Z",
        "recorded": "2023-01-15T10:35:00Z",
        "lotNumber": "ABC123",
        "site": {
          "text": "Left Arm"
        },
        "performer": [
          {
            "actor": {
              "display": "Dr. Smith"
            }
          }
        ],
        "note": [
          {
            "text": "First dose"
          }
        ]
      }
    }
  ]
}
```

#### GET /fhir/Immunization/{id}

Get a specific immunization resource in FHIR format.

**Response:**

```json
{
  "resourceType": "Immunization",
  "id": "123",
  "status": "completed",
  "vaccineCode": {
    "text": "COVID-19 Vaccine"
  },
  "patient": {
    "reference": "Patient/456"
  },
  "occurrenceDateTime": "2023-01-15T10:30:00Z",
  "recorded": "2023-01-15T10:35:00Z",
  "lotNumber": "ABC123",
  "site": {
    "text": "Left Arm"
  },
  "performer": [
    {
      "actor": {
        "display": "Dr. Smith"
      }
    }
  ],
  "note": [
    {
      "text": "First dose"
    }
  ]
}
```

#### POST /fhir/Immunization

Create a new immunization resource in FHIR format.

**Request:**

```json
{
  "resourceType": "Immunization",
  "status": "completed",
  "vaccineCode": {
    "text": "COVID-19 Vaccine"
  },
  "patient": {
    "reference": "Patient/456"
  },
  "occurrenceDateTime": "2023-01-15T10:30:00Z",
  "lotNumber": "ABC123",
  "site": {
    "text": "Left Arm"
  },
  "performer": [
    {
      "actor": {
        "display": "Dr. Smith"
      }
    }
  ],
  "note": [
    {
      "text": "First dose"
    }
  ]
}
```

**Response:**

```json
{
  "resourceType": "Immunization",
  "id": "123",
  "status": "completed",
  "vaccineCode": {
    "text": "COVID-19 Vaccine"
  },
  "patient": {
    "reference": "Patient/456"
  },
  "occurrenceDateTime": "2023-01-15T10:30:00Z",
  "recorded": "2023-01-15T10:35:00Z",
  "lotNumber": "ABC123",
  "site": {
    "text": "Left Arm"
  },
  "performer": [
    {
      "actor": {
        "display": "Dr. Smith"
      }
    }
  ],
  "note": [
    {
      "text": "First dose"
    }
  ]
}
```

### Mobile API

The Mobile API provides optimized endpoints specifically designed for mobile applications, with support for offline data synchronization and push notifications.

#### GET /api/mobile

Get a list of available mobile API endpoints.

**Response:**

```json
{
  "endpoints": [
    {
      "name": "vaccination-records",
      "description": "Access vaccination records",
      "url": "/api/mobile/vaccination-records/"
    },
    {
      "name": "notifications",
      "description": "Manage push notifications",
      "url": "/api/mobile/notifications/"
    },
    {
      "name": "sync",
      "description": "Synchronize offline data",
      "url": "/api/mobile/sync/"
    },
    {
      "name": "profile",
      "description": "Access user profile",
      "url": "/api/mobile/profile/"
    }
  ]
}
```

#### GET /api/mobile/profile

Get user profile data optimized for mobile.

**Response:**

```json
{
  "id": "123",
  "username": "johndoe",
  "email": "john@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "role": "Public",
  "phone": "123-456-7890",
  "address": "123 Main St",
  "date_of_birth": "1980-01-01",
  "national_id": "ABC123456789"
}
```

#### GET /api/mobile/vaccination-records

Get vaccination records optimized for mobile with minimal data.

**Parameters:**

- `family_member_id` (optional): Filter by family member ID
- `vaccine_type` (optional): Filter by vaccine type
- `date_from` (optional): Filter by date administered (from)
- `date_to` (optional): Filter by date administered (to)

**Response:**

```json
{
  "records": [
    {
      "id": "123",
      "vaccine_name": "COVID-19 Vaccine",
      "date_administered": "2023-01-15T10:30:00Z",
      "dose_number": 1,
      "administered_by": "Dr. Smith",
      "last_updated": "2023-01-15T10:35:00Z"
    }
  ],
  "timestamp": "2023-01-16T14:22:30Z"
}
```

#### POST /api/mobile/vaccination-records

Create a new vaccination record from a mobile device.

**Request:**

```json
{
  "vaccine_name": "COVID-19 Vaccine",
  "date_administered": "2023-01-15T10:30:00Z",
  "lot_number": "ABC123",
  "site": "Left Arm",
  "administered_by": "Dr. Smith",
  "notes": "First dose",
  "dose_number": 1
}
```

**Response:**

```json
{
  "id": "123",
  "vaccine_name": "COVID-19 Vaccine",
  "date_administered": "2023-01-15T10:30:00Z",
  "message": "Vaccination record created successfully"
}
```

#### GET /api/mobile/notifications

Get recent notifications for the user.

**Response:**

```json
{
  "notifications": [
    {
      "id": "123",
      "title": "Vaccination Reminder",
      "message": "Your second dose is due in 3 days",
      "created_at": "2023-01-12T09:30:00Z",
      "read": false,
      "type": "reminder",
      "data": {
        "vaccination_id": "456",
        "due_date": "2023-01-15"
      }
    }
  ],
  "unread_count": 1
}
```

#### POST /api/mobile/notifications

Register or update push notification subscription.

**Request:**

```json
{
  "subscription": {
    "endpoint": "https://fcm.googleapis.com/fcm/send/...",
    "keys": {
      "p256dh": "BNS_A...",
      "auth": "tB_H..."
    }
  }
}
```

**Response:**

```json
{
  "message": "Push subscription created successfully",
  "id": "123"
}
```

#### POST /api/mobile/sync

Synchronize offline data.

**Request:**

```json
{
  "last_sync": "2023-01-15T10:30:00Z",
  "changes": {
    "vaccination_records": [
      {
        "id": "123",
        "vaccine_name": "COVID-19 Vaccine",
        "date_administered": "2023-01-15T10:30:00Z",
        "lot_number": "ABC123",
        "site": "Left Arm",
        "administered_by": "Dr. Smith",
        "notes": "First dose"
      },
      {
        "vaccine_name": "Influenza Vaccine",
        "date_administered": "2023-01-14T11:30:00Z",
        "lot_number": "FLU456",
        "site": "Right Arm",
        "administered_by": "Dr. Johnson",
        "notes": "Annual flu shot"
      }
    ]
  }
}
```

**Response:**

```json
{
  "updates": {
    "vaccination_records": [
      {
        "id": "789",
        "vaccine_name": "Tdap Vaccine",
        "date_administered": "2023-01-16T09:15:00Z",
        "lot_number": "TDAP789",
        "site": "Left Arm",
        "administered_by": "Dr. Williams",
        "notes": "Booster",
        "last_updated": "2023-01-16T09:20:00Z"
      }
    ]
  },
  "timestamp": "2023-01-16T14:22:30Z"
}
```

#### GET /api/mobile/offline-resources

Get resources needed for offline mode.

**Response:**

```json
{
  "resources": [
    {
      "type": "css",
      "url": "/static/css/mobile.css"
    },
    {
      "type": "js",
      "url": "/static/js/mobile.js"
    },
    {
      "type": "image",
      "url": "/static/images/logo.png"
    },
    {
      "type": "html",
      "url": "/offline.html"
    }
  ]
}
```

#### POST /fhir/validate

Validate a FHIR resource.

**Request:**

```json
{
  "resourceType": "Immunization",
  "status": "completed",
  "vaccineCode": {
    "text": "COVID-19 Vaccine"
  },
  "patient": {
    "reference": "Patient/456"
  },
  "occurrenceDateTime": "2023-01-15T10:30:00Z"
}
```

**Response:**

```json
{
  "valid": true,
  "errors": [],
  "warnings": []
}
```

#### POST /fhir/parse

Parse a FHIR resource from various formats.

**Request:**

```json
{
  "content": "...(FHIR content)...",
  "format": "UK"
}
```

**Response:**

```json
{
  "result": [
    {
      "source": "NHS",
      "source_type": "FHIR",
      "vaccine_name": "COVID-19 Vaccine",
      "date_administered": "2023-01-15T10:30:00Z",
      "lot_number": "ABC123",
      "site": "Left Arm",
      "administered_by": "Dr. Smith"
    }
  ]
}
```

#### POST /fhir/convert

Convert a FHIR resource to a different format.

**Request:**

```json
{
  "resource": {
    "resourceType": "Immunization",
    "status": "completed",
    "vaccineCode": {
      "text": "COVID-19 Vaccine"
    },
    "patient": {
      "reference": "Patient/456"
    },
    "occurrenceDateTime": "2023-01-15T10:30:00Z"
  },
  "sourceFormat": "UK",
  "targetFormat": "EU",
  "outputFormat": "json"
}
```

**Response:**

```json
{
  "result": "...(Converted FHIR content)..."
}
```

#### POST /fhir/export

Export a vaccination record as a FHIR resource.

**Request:**

```json
{
  "recordId": "123",
  "format": "UK",
  "outputFormat": "json"
}
```

**Response:**

```json
{
  "result": "...(FHIR content)..."
}
```

## Error Codes

- `AUTH_FAILED`: Authentication failed
- `NOT_AUTHORIZED`: Not authorized to access the requested resource
- `VALIDATION_FAILED`: Request validation failed
- `RATE_LIMIT`: Rate limit exceeded
- `RESOURCE_NOT_FOUND`: Requested resource not found
- `SERVER_ERROR`: Internal server error

## SDK

SDKs are available for the following platforms:

- [Python SDK](https://github.com/pandemic-resilience/prs-sdk-python)
- [JavaScript SDK](https://github.com/pandemic-resilience/prs-sdk-js)
- [Java SDK](https://github.com/pandemic-resilience/prs-sdk-java)
- [C# SDK](https://github.com/pandemic-resilience/prs-sdk-csharp)

## Support

If you need assistance with the API, please contact our support team at api-support@pandemicresilience.org.
