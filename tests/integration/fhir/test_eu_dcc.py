"""
Unit tests for the EU Digital COVID Certificate FHIR integration module.
"""

import unittest
from unittest import mock
import json
import base64
import zlib
from django.test import TestCase

from integration.fhir.eu_dcc import EUDCCFHIRClient, EUDCCVaccinationConverter, UVCIValidator
from integration.fhir.core import FHIRResource, FHIRConfiguration


class UVCIValidatorTests(TestCase):
    """Test the UVCIValidator class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.validator = UVCIValidator()
        
    def test_valid_uvci_codes(self):
        """Test valid UVCI codes."""
        # Test cases with valid UVCI codes
        valid_codes = [
            "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B",
            "URN:UVCI:01:FR:W7V2BE46QSBJ3MKHBVXVVSTWSR",
            "URN:UVCI:01:IT:01IT1B47AE8E4F4FB19D4348B76D581FB1A6#5",
            "URN:UVCI:01:DE:187141436738333633333331313632383731#L",
            "URN:UVCI:01:NL:DADFCC47C7334E45A906DB12FD859FB7#1"
        ]
        
        for code in valid_codes:
            self.assertTrue(
                self.validator.is_valid(code), 
                f"Should validate UVCI code: {code}"
            )
            
    def test_invalid_uvci_codes(self):
        """Test invalid UVCI codes."""
        # Test cases with invalid UVCI codes
        invalid_codes = [
            "UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B",  # Missing URN prefix
            "URN:UVCI:AT:10807843F94AEE0EE5093FBC254BD813#B", # Missing version
            "URN:UVCI:01:XX:10807843F94AEE0EE5093FBC254BD813#B", # Invalid country code
            "URN:UVCI:01:AT:", # Missing identifier
            "URN:UVCI:01:AT:ABC!@#",  # Invalid characters
            "INVALID-CODE",  # Completely invalid
            ""               # Empty
        ]
        
        for code in invalid_codes:
            self.assertFalse(
                self.validator.is_valid(code), 
                f"Should reject invalid UVCI code: {code}"
            )
            
    def test_extract_country_code(self):
        """Test extracting country code from UVCI."""
        uvci = "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B"
        country_code = self.validator.extract_country_code(uvci)
        self.assertEqual(country_code, "AT")
        
        uvci = "URN:UVCI:01:FR:W7V2BE46QSBJ3MKHBVXVVSTWSR"
        country_code = self.validator.extract_country_code(uvci)
        self.assertEqual(country_code, "FR")
        
        # Invalid UVCI
        country_code = self.validator.extract_country_code("INVALID-CODE")
        self.assertIsNone(country_code)
        
    def test_normalize_uvci(self):
        """Test normalizing UVCI codes."""
        # Test removing spaces
        normalized = self.validator.normalize(" URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B ")
        self.assertEqual(normalized, "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")
        
        # Test converting to uppercase
        normalized = self.validator.normalize("urn:uvci:01:at:10807843f94aee0ee5093fbc254bd813#b")
        self.assertEqual(normalized, "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")
        
        # Test already normalized
        normalized = self.validator.normalize("URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")
        self.assertEqual(normalized, "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")


class EUDCCFHIRClientTests(TestCase):
    """Test the EUDCCFHIRClient class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration(
            fhir_version="4.0.1",
            base_url="https://api.ehealth.eu/fhir/r4"
        )
        self.api_key = "test-eu-api-key-123"
        self.client = EUDCCFHIRClient(self.config, self.api_key)
        
    def test_initialization(self):
        """Test client initialization."""
        self.assertEqual(self.client.config.base_url, "https://api.ehealth.eu/fhir/r4")
        self.assertEqual(self.client.api_key, self.api_key)
        self.assertIn("EU DCC FHIR Client", self.client.headers["User-Agent"])
        self.assertEqual(self.client.headers["Authorization"], f"Bearer {self.api_key}")
        
    @mock.patch('integration.fhir.eu_dcc.requests.get')
    def test_get_immunization_by_uvci(self, mock_get):
        """Test retrieving an immunization by UVCI."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": 1,
            "entry": [
                {
                    "resource": {
                        "resourceType": "Immunization",
                        "id": "eu-imm-123",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "1119349007",
                                    "display": "COVID-19 mRNA Vaccine"
                                }
                            ]
                        },
                        "patient": {
                            "reference": "Patient/eu-p-123456"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z",
                        "identifier": [
                            {
                                "system": "https://ec.europa.eu/uvci",
                                "value": "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B"
                            }
                        ]
                    }
                }
            ]
        }
        mock_get.return_value = mock_response
        
        # Test
        uvci = "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B"
        immunization = self.client.get_immunization_by_uvci(uvci)
        
        # Verify result
        self.assertEqual(immunization.resource_type, "Immunization")
        self.assertEqual(immunization.id, "eu-imm-123")
        self.assertEqual(
            immunization.get_value("identifier.0.value"), 
            uvci
        )
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.ehealth.eu/fhir/r4/Immunization",
            headers=mock.ANY,
            params={"identifier": f"https://ec.europa.eu/uvci|{uvci}"},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.eu_dcc.requests.get')
    def test_verify_eu_dcc(self, mock_get):
        """Test verifying EU Digital COVID Certificate."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "verified": True,
            "dccType": "v",  # Vaccination
            "uvci": "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B",
            "issuer": "AT",
            "issuedAt": "2023-01-15T12:00:00Z",
            "expiresAt": "2024-01-15T12:00:00Z"
        }
        mock_get.return_value = mock_response
        
        # Test data
        qr_data = "HC1:6BFOXN*TS0BI$ZD4N9:9S6RCVH+PK.+Q/P3EYJF0VMG9K+K4LECZDA67BS$ECZDAN$P+Q8.LV9LLLX7*DJMHU:ZH/JU$NCMID*NI*ZJ83BFLB98R*B3VR3IRJ0JR.M9FPH QUVF-MBJBJMBJZ2BB56R*TE2TT%.B03X0DITT4L4WJCT3EX0CX03+9K.GLL3RU-V93MBJX7RRR.I93IAXVE:MI4J0FYT5*L5R1N*8RZMEEM$JRV0AHDW04+CBE7JH2K.GNI149M3JFVJQ9+9J$L9E%JR*0:/EL.Q0AP6LCTIQ9HPCYURQO/ESTK0AKGGCXKL$0UR6/TLQ%FP"
        
        # Test
        result = self.client.verify_eu_dcc(qr_data)
        
        # Verify result
        self.assertTrue(result["verified"])
        self.assertEqual(result["uvci"], "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")
        self.assertEqual(result["issuer"], "AT")
        
        # Verify request
        mock_get.assert_called_once_with(
            "https://api.ehealth.eu/dcc/v1/verify",
            headers=mock.ANY,
            params={"qrCode": qr_data},
            timeout=mock.ANY
        )
        
    @mock.patch('integration.fhir.eu_dcc.requests.post')
    def test_convert_dcc_to_fhir(self, mock_post):
        """Test converting DCC to FHIR."""
        # Mock response
        mock_response = mock.Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "resourceType": "Bundle",
            "type": "collection",
            "entry": [
                {
                    "resource": {
                        "resourceType": "Immunization",
                        "id": "eu-imm-123",
                        "status": "completed",
                        "vaccineCode": {
                            "coding": [
                                {
                                    "system": "http://snomed.info/sct",
                                    "code": "1119349007",
                                    "display": "COVID-19 mRNA Vaccine"
                                }
                            ]
                        },
                        "patient": {
                            "reference": "Patient/eu-p-123456"
                        },
                        "occurrenceDateTime": "2023-01-15T10:30:00Z",
                        "identifier": [
                            {
                                "system": "https://ec.europa.eu/uvci",
                                "value": "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B"
                            }
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_response
        
        # Test data
        qr_data = "HC1:6BFOXN*TS0BI$ZD4N9:9S6RCVH+PK.+Q/P3EYJF0VMG9K+K4LECZDA67BS$ECZDAN$P+Q8.LV9LLLX7*DJMHU:ZH/JU$NCMID*NI*ZJ83BFLB98R*B3VR3IRJ0JR.M9FPH QUVF-MBJBJMBJZ2BB56R*TE2TT%.B03X0DITT4L4WJCT3EX0CX03+9K.GLL3RU-V93MBJX7RRR.I93IAXVE:MI4J0FYT5*L5R1N*8RZMEEM$JRV0AHDW04+CBE7JH2K.GNI149M3JFVJQ9+9J$L9E%JR*0:/EL.Q0AP6LCTIQ9HPCYURQO/ESTK0AKGGCXKL$0UR6/TLQ%FP"
        
        # Test
        bundle = self.client.convert_dcc_to_fhir(qr_data)
        
        # Verify result
        self.assertEqual(bundle.resource_type, "Bundle")
        self.assertEqual(bundle.get_value("type"), "collection")
        immunization = FHIRResource(bundle.get_value("entry.0.resource"))
        self.assertEqual(immunization.resource_type, "Immunization")
        self.assertEqual(immunization.id, "eu-imm-123")
        
        # Verify request
        mock_post.assert_called_once_with(
            "https://api.ehealth.eu/dcc/v1/convert",
            headers=mock.ANY,
            json={"qrCode": qr_data, "format": "fhir-r4"},
            timeout=mock.ANY
        )


class EUDCCVaccinationConverterTests(TestCase):
    """Test the EUDCCVaccinationConverter class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.config = FHIRConfiguration()
        self.converter = EUDCCVaccinationConverter(self.config)
        
        # EU DCC-specific immunization resource
        self.eu_immunization = {
            "resourceType": "Immunization",
            "id": "eu-imm-123",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "1119349007",
                        "display": "COVID-19 mRNA Vaccine"
                    },
                    {
                        "system": "https://ec.europa.eu/vaccine-types",
                        "code": "1119349007",
                        "display": "COMIRNATY"
                    }
                ],
                "text": "Pfizer-BioNTech COVID-19 Vaccine"
            },
            "patient": {
                "reference": "Patient/eu-p-123456"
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
                        "display": "EU Vaccination Centre"
                    }
                }
            ],
            "protocolApplied": [
                {
                    "doseNumberPositiveInt": 1,
                    "seriesDosesPositiveInt": 2
                }
            ],
            "identifier": [
                {
                    "system": "https://ec.europa.eu/uvci",
                    "value": "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B"
                }
            ],
            "extension": [
                {
                    "url": "https://ec.europa.eu/issuer",
                    "valueString": "AT"
                },
                {
                    "url": "https://ec.europa.eu/expiry",
                    "valueDateTime": "2024-01-15T12:00:00Z"
                }
            ]
        }
        
        # EU DCC-specific vaccination data
        self.eu_vaccination_data = {
            "patient_id": "eu-p-123456",
            "vaccine_name": "Pfizer-BioNTech COVID-19 Vaccine",
            "vaccine_code": "1119349007",
            "vaccine_system": "http://snomed.info/sct",
            "eu_vaccine_code": "1119349007",
            "eu_vaccine_name": "COMIRNATY",
            "date_administered": "2023-01-15T10:30:00Z",
            "lot_number": "EX9283",
            "dose_number": 1,
            "series_doses": 2,
            "site": "Left Arm",
            "performer": "EU Vaccination Centre",
            "status": "completed",
            "uvci": "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B",
            "issuer": "AT",
            "expiry_date": "2024-01-15T12:00:00Z"
        }
        
    def test_to_fhir(self):
        """Test converting EU DCC vaccination data to FHIR."""
        # Convert to FHIR
        resource = self.converter.to_fhir(self.eu_vaccination_data)
        
        # Validate result
        self.assertEqual(resource.resource_type, "Immunization")
        self.assertEqual(resource.get_value("status"), "completed")
        self.assertEqual(resource.get_value("patient.reference"), f"Patient/{self.eu_vaccination_data['patient_id']}")
        self.assertEqual(resource.get_value("occurrenceDateTime"), self.eu_vaccination_data["date_administered"])
        self.assertEqual(resource.get_value("lotNumber"), self.eu_vaccination_data["lot_number"])
        
        # Check EU DCC-specific fields
        self.assertEqual(resource.get_value("identifier.0.system"), "https://ec.europa.eu/uvci")
        self.assertEqual(resource.get_value("identifier.0.value"), self.eu_vaccination_data["uvci"])
        
        # Check EU DCC-specific extensions
        issuer_ext = resource.get_value("extension.0")
        self.assertEqual(issuer_ext["url"], "https://ec.europa.eu/issuer")
        self.assertEqual(issuer_ext["valueString"], "AT")
        
        expiry_ext = resource.get_value("extension.1")
        self.assertEqual(expiry_ext["url"], "https://ec.europa.eu/expiry")
        self.assertEqual(expiry_ext["valueDateTime"], "2024-01-15T12:00:00Z")
        
        # Check EU vaccine coding
        eu_coding = resource.get_value("vaccineCode.coding.1")
        self.assertEqual(eu_coding["system"], "https://ec.europa.eu/vaccine-types")
        self.assertEqual(eu_coding["code"], "1119349007")
        self.assertEqual(eu_coding["display"], "COMIRNATY")
        
    def test_from_fhir(self):
        """Test converting FHIR to EU DCC vaccination data."""
        # Convert from FHIR
        resource = FHIRResource(self.eu_immunization)
        data = self.converter.from_fhir(resource)
        
        # Validate result
        self.assertEqual(data["patient_id"], "eu-p-123456")
        self.assertEqual(data["vaccine_name"], "Pfizer-BioNTech COVID-19 Vaccine")
        self.assertEqual(data["vaccine_code"], "1119349007")
        self.assertEqual(data["vaccine_system"], "http://snomed.info/sct")
        self.assertEqual(data["eu_vaccine_code"], "1119349007")
        self.assertEqual(data["eu_vaccine_name"], "COMIRNATY")
        self.assertEqual(data["date_administered"], "2023-01-15T10:30:00Z")
        self.assertEqual(data["lot_number"], "EX9283")
        self.assertEqual(data["dose_number"], 1)
        self.assertEqual(data["series_doses"], 2)
        self.assertEqual(data["site"], "Left Arm")
        self.assertEqual(data["performer"], "EU Vaccination Centre")
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["uvci"], "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")
        self.assertEqual(data["issuer"], "AT")
        self.assertEqual(data["expiry_date"], "2024-01-15T12:00:00Z")
        
    def test_extract_eu_vaccine_info(self):
        """Test extracting EU vaccine information."""
        resource = FHIRResource(self.eu_immunization)
        vaccine_code, vaccine_name = self.converter._extract_eu_vaccine_info(resource)
        self.assertEqual(vaccine_code, "1119349007")
        self.assertEqual(vaccine_name, "COMIRNATY")
        
        # Test with no EU coding
        resource_no_eu = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {
                "coding": [
                    {
                        "system": "http://snomed.info/sct",
                        "code": "1119349007",
                        "display": "COVID-19 mRNA Vaccine"
                    }
                ],
                "text": "COVID-19 Vaccine"
            },
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        vaccine_code, vaccine_name = self.converter._extract_eu_vaccine_info(resource_no_eu)
        self.assertIsNone(vaccine_code)
        self.assertIsNone(vaccine_name)
        
    def test_extract_uvci(self):
        """Test extracting UVCI."""
        resource = FHIRResource(self.eu_immunization)
        uvci = self.converter._extract_uvci(resource)
        self.assertEqual(uvci, "URN:UVCI:01:AT:10807843F94AEE0EE5093FBC254BD813#B")
        
        # Test with no identifier
        resource_no_id = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        uvci = self.converter._extract_uvci(resource_no_id)
        self.assertIsNone(uvci)
        
    def test_extract_extension_values(self):
        """Test extracting extension values."""
        resource = FHIRResource(self.eu_immunization)
        issuer, expiry = self.converter._extract_extension_values(resource)
        self.assertEqual(issuer, "AT")
        self.assertEqual(expiry, "2024-01-15T12:00:00Z")
        
        # Test with no extensions
        resource_no_ext = FHIRResource({
            "resourceType": "Immunization",
            "id": "imm-456",
            "status": "completed",
            "vaccineCode": {"text": "COVID-19 Vaccine"},
            "patient": {"reference": "Patient/p-123456"},
            "occurrenceDateTime": "2023-01-15T10:30:00Z"
        })
        issuer, expiry = self.converter._extract_extension_values(resource_no_ext)
        self.assertIsNone(issuer)
        self.assertIsNone(expiry)


if __name__ == '__main__':
    unittest.main()
