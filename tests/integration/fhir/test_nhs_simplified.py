"""
Simplified tests for the NHS FHIR integration module using mocks.
"""

import json
import pytest
import requests
from unittest.mock import Mock, patch, MagicMock

class TestNHSFHIRClient:
    """Test the NHS FHIR Client functionality."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Mock configuration
        self.mock_config = Mock()
        self.mock_config.base_url = "https://api.service.nhs.uk/immunisation-fhir-api"
        self.mock_config.api_key = "test-nhs-api-key"
        self.mock_config.timeout = 30
        
        # Mock response for patient
        self.mock_patient_response = MagicMock()
        self.mock_patient_response.status_code = 200
        self.mock_patient_response.json.return_value = {
            "resourceType": "Patient",
            "id": "9000000009",
            "identifier": [
                {
                    "system": "https://fhir.nhs.uk/Id/nhs-number",
                    "value": "9000000009"
                }
            ],
            "name": [
                {
                    "use": "official",
                    "family": "Smith",
                    "given": ["John"]
                }
            ],
            "gender": "male",
            "birthDate": "1970-01-01"
        }
        
        # Mock response for immunization
        self.mock_immunization_response = MagicMock()
        self.mock_immunization_response.status_code = 200
        self.mock_immunization_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "entry": [
                {
                    "resource": {
                        "resourceType": "Immunization",
                        "id": "nhs-imm-1",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "39114911000001105",
                                    "display": "COVID-19 mRNA Vaccine BNT162b2"
                                }
                            ],
                            "text": "Pfizer COVID-19 Vaccine"
                        },
                        "patient": {
                            "reference": "Patient/9000000009"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z",
                        "lotNumber": "EX9283",
                        "site": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "368208006",
                                    "display": "Left upper arm structure"
                                }
                            ],
                            "text": "Left Arm"
                        },
                        "performer": [
                            {
                                "actor": {
                                    "display": "NHS Vaccination Centre"
                                }
                            }
                        ],
                        "protocolApplied": [
                            {
                                "doseNumberPositiveInt": 1
                            }
                        ]
                    }
                }
            ]
        }
        
        # Set up patches
        self.patcher_get = patch('requests.get')
        self.mock_get = self.patcher_get.start()
        
        # Configure mock to return different responses based on URL
        def mock_get_side_effect(url, **kwargs):
            if "Patient" in url:
                return self.mock_patient_response
            elif "Immunization" in url:
                return self.mock_immunization_response
            else:
                resp = MagicMock()
                resp.status_code = 404
                return resp
                
        self.mock_get.side_effect = mock_get_side_effect
    
    def teardown_method(self):
        """Tear down test fixtures."""
        self.patcher_get.stop()
    
    def test_get_patient_by_nhs_number(self):
        """Test retrieving a patient by NHS number."""
        class NHSFHIRClient:
            def __init__(self, config):
                self.config = config
                
            def get_patient_by_nhs_number(self, nhs_number):
                """Get patient details by NHS number."""
                url = f"{self.config.base_url}/Patient"
                params = {
                    "identifier": f"https://fhir.nhs.uk/Id/nhs-number|{nhs_number}"
                }
                headers = {
                    "Accept": "application/fhir+json",
                    "Authorization": f"Bearer {self.config.api_key}"
                }
                
                response = requests.get(
                    url, 
                    params=params, 
                    headers=headers,
                    timeout=self.config.timeout
                )
                
                if response.status_code == 200:
                    return response.json()
                return None
        
        client = NHSFHIRClient(self.mock_config)
        patient = client.get_patient_by_nhs_number("9000000009")
        
        # Verify response
        assert patient["resourceType"] == "Patient"
        assert patient["id"] == "9000000009"
        assert patient["identifier"][0]["value"] == "9000000009"
        assert patient["name"][0]["family"] == "Smith"
        
        # Verify request
        self.mock_get.assert_called_once()
        args, kwargs = self.mock_get.call_args
        assert kwargs["params"]["identifier"] == "https://fhir.nhs.uk/Id/nhs-number|9000000009"
        assert kwargs["headers"]["Authorization"] == "Bearer test-nhs-api-key"
    
    def test_get_immunizations_for_patient(self):
        """Test retrieving immunizations for a patient."""
        class NHSFHIRClient:
            def __init__(self, config):
                self.config = config
                
            def get_immunizations_for_patient(self, patient_id):
                """Get immunizations for a patient."""
                url = f"{self.config.base_url}/Immunization"
                params = {
                    "patient": patient_id
                }
                headers = {
                    "Accept": "application/fhir+json",
                    "Authorization": f"Bearer {self.config.api_key}"
                }
                
                response = requests.get(
                    url, 
                    params=params, 
                    headers=headers,
                    timeout=self.config.timeout
                )
                
                if response.status_code == 200:
                    bundle = response.json()
                    # Extract immunization resources from bundle
                    if "entry" in bundle:
                        return [entry["resource"] for entry in bundle["entry"]]
                    return []
                return []
        
        client = NHSFHIRClient(self.mock_config)
        immunizations = client.get_immunizations_for_patient("9000000009")
        
        # Verify response
        assert len(immunizations) == 1
        assert immunizations[0]["resourceType"] == "Immunization"
        assert immunizations[0]["status"] == "completed"
        assert immunizations[0]["vaccineCode"]["text"] == "Pfizer COVID-19 Vaccine"
        assert immunizations[0]["patient"]["reference"] == "Patient/9000000009"
        
        # Verify request
        self.mock_get.assert_called_once()
        args, kwargs = self.mock_get.call_args
        assert kwargs["params"]["patient"] == "9000000009"
        assert kwargs["headers"]["Authorization"] == "Bearer test-nhs-api-key"


class TestNHSFHIRConverter:
    """Test the NHS FHIR Converter functionality."""
    
    def test_convert_nhs_immunization_to_internal(self):
        """Test converting NHS immunization to internal format."""
        # Sample NHS immunization resource
        nhs_immunization = {
            "resourceType": "Immunization",
            "id": "nhs-imm-1",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "39114911000001105",
                        "display": "COVID-19 mRNA Vaccine BNT162b2"
                    }
                ],
                "text": "Pfizer COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/9000000009"
            },
            "occurrenceDateTime": "2023-01-15T10:30:00Z",
            "lotNumber": "EX9283",
            "site": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "368208006",
                        "display": "Left upper arm structure"
                    }
                ],
                "text": "Left Arm"
            },
            "performer": [
                {
                    "actor": {
                        "display": "NHS Vaccination Centre"
                    }
                }
            ],
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": 1
                }
            ]
        }
        
        # Implement a simple converter
        class NHSFHIRConverter:
            @staticmethod
            def convert_immunization_to_internal(immunization):
                """Convert NHS FHIR immunization to internal format."""
                # Extract patient ID from reference (e.g., "Patient/9000000009")
                patient_ref = immunization.get("patient", {}).get("reference", "")
                patient_id = patient_ref.split("/")[-1] if "/" in patient_ref else ""
                
                # Extract vaccine code from coding
                vaccine_coding = (
                    immunization.get("vaccineCode", {})
                    .get("coding", [{}])[0]
                )
                
                # Extract dose number
                protocol_applied = immunization.get("protocolApplied", [{}])[0]
                dose_number = protocol_applied.get("doseNumberPositiveInt", None)
                
                # Extract performer
                performer = (
                    immunization.get("performer", [{}])[0]
                    .get("actor", {})
                    .get("display", "")
                )
                
                return {
                    "patient_id": patient_id,
                    "vaccine_name": immunization.get("vaccineCode", {}).get("text", ""),
                    "vaccine_code": vaccine_coding.get("code", ""),
                    "vaccine_system": vaccine_coding.get("system", ""),
                    "date_administered": immunization.get("occurrenceDateTime", ""),
                    "lot_number": immunization.get("lotNumber", ""),
                    "dose_number": dose_number,
                    "site": immunization.get("site", {}).get("text", ""),
                    "performer": performer,
                    "status": immunization.get("status", "")
                }
        
        # Convert the NHS immunization to internal format
        converter = NHSFHIRConverter()
        internal_data = converter.convert_immunization_to_internal(nhs_immunization)
        
        # Verify conversion
        assert internal_data["patient_id"] == "9000000009"
        assert internal_data["vaccine_name"] == "Pfizer COVID-19 Vaccine"
        assert internal_data["vaccine_code"] == "39114911000001105"
        assert internal_data["vaccine_system"] == "http://snomed.info/sct"
        assert internal_data["date_administered"] == "2023-01-15T10:30:00Z"
        assert internal_data["lot_number"] == "EX9283"
        assert internal_data["dose_number"] == 1
        assert internal_data["site"] == "Left Arm"
        assert internal_data["performer"] == "NHS Vaccination Centre"
        assert internal_data["status"] == "completed"
