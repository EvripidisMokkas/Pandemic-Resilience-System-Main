"""
FHIR API Views Module
------------------
API endpoints for FHIR resource access and management, supporting:
- Vaccination record retrieval and manipulation
- FHIR validation and parsing
- Multi-country format support
"""

import json
import logging
from datetime import datetime

from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404

from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response

from users.models import User
from vaccination.models import VaccinationRecord
from public.fhir_parser import FHIRParser

from integration.fhir.core import FHIRConfig, FHIRResource
from integration.fhir.nhs import NHSFHIRParser, NHSFHIRExporter
from integration.fhir.us_cdc import USCDCFHIRParser, USCDCFHIRExporter
from integration.fhir.eu_dcc import EUDCCParser, EUDCCExporter
from integration.fhir.aus_mhr import AusMHRFHIRParser, AusMHRFHIRExporter
from integration.fhir.validator import AdvancedFHIRValidator, ProfileValidator
from integration.fhir.exporter import AdvancedFHIRExporter
from integration.fhir.resources import ResourceFactory

from .core import api_view as custom_api_view, ValidationError, AuthorizationError
from .serializers import VaccinationRecordSerializer

# Setup logging
logger = logging.getLogger(__name__)

class FHIRPermission(permissions.BasePermission):
    """Permission for FHIR API access."""
    
    def has_permission(self, request, view):
        # Staff and government officials have full access
        if request.user.is_staff or (
            hasattr(request.user, 'role') and 
            request.user.role.name == 'Government Official'
        ):
            return True
            
        # For other roles, check specific permissions based on action
        if view.action in ['list', 'retrieve']:
            # Medical providers can view FHIR resources
            if hasattr(request.user, 'role') and request.user.role.name == 'Medical Provider':
                return True
                
            # Users can view their own records
            return request.user.is_authenticated
            
        elif view.action in ['create', 'update', 'partial_update']:
            # Medical providers can create and update FHIR resources
            if hasattr(request.user, 'role') and request.user.role.name == 'Medical Provider':
                return True
                
            # Users can upload their own records
            return request.user.is_authenticated
            
        elif view.action == 'destroy':
            # Only staff and government officials can delete FHIR resources
            return False
            
        # Default deny for other actions
        return False

class FHIRViewSet(viewsets.ViewSet):
    """
    API viewset for FHIR resources.
    
    Supports all major FHIR resource types with a focus on vaccination records.
    """
    
    permission_classes = [FHIRPermission]
    
    def list(self, request):
        """List available FHIR resources."""
        # Get user's vaccination records
        user = request.user
        
        if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
            # Admins and government officials can see all records
            vaccination_records = VaccinationRecord.objects.all()
        else:
            # Other users can only see their own records
            vaccination_records = VaccinationRecord.objects.filter(user=user)
            
        # Convert to FHIR resources
        resources = []
        
        for record in vaccination_records:
            resources.append({
                "resourceType": "Immunization",
                "id": str(record.id),
                "status": "completed",
                "vaccineCode": {
                    "text": record.vaccine_name
                },
                "patient": {
                    "reference": f"Patient/{record.user.id}"
                },
                "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
                "recorded": record.created_at.isoformat(),
                "lotNumber": record.lot_number,
                "site": {
                    "text": record.site
                },
                "performer": [
                    {
                        "actor": {
                            "display": record.administered_by
                        }
                    }
                ],
                "note": [
                    {
                        "text": record.notes
                    }
                ]
            })
            
        # Return resources
        return Response({
            "resourceType": "Bundle",
            "type": "searchset",
            "total": len(resources),
            "entry": [{"resource": resource} for resource in resources]
        })
        
    def retrieve(self, request, pk=None):
        """Retrieve a specific FHIR resource."""
        # Get vaccination record
        user = request.user
        
        try:
            if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
                # Admins and government officials can see all records
                record = VaccinationRecord.objects.get(id=pk)
            else:
                # Other users can only see their own records
                record = VaccinationRecord.objects.get(id=pk, user=user)
                
        except VaccinationRecord.DoesNotExist:
            return Response({"error": "Resource not found"}, status=status.HTTP_404_NOT_FOUND)
            
        # Convert to FHIR resource
        resource = {
            "resourceType": "Immunization",
            "id": str(record.id),
            "status": "completed",
            "vaccineCode": {
                "text": record.vaccine_name
            },
            "patient": {
                "reference": f"Patient/{record.user.id}"
            },
            "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
            "recorded": record.created_at.isoformat(),
            "lotNumber": record.lot_number,
            "site": {
                "text": record.site
            },
            "performer": [
                {
                    "actor": {
                        "display": record.administered_by
                    }
                }
            ],
            "note": [
                {
                    "text": record.notes
                }
            ]
        }
            
        # Return resource
        return Response(resource)
        
    def create(self, request):
        """Create a new FHIR resource."""
        # Validate FHIR resource
        try:
            resource_data = request.data
            
            # Check resource type
            if 'resourceType' not in resource_data:
                return Response({"error": "Missing resourceType"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Currently only support Immunization resources
            if resource_data['resourceType'] != 'Immunization':
                return Response(
                    {"error": f"Unsupported resourceType: {resource_data['resourceType']}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            # Validate resource
            validator = AdvancedFHIRValidator()
            result = validator.validate_resource(resource_data)
            
            if not result.valid:
                return Response(
                    {"error": "Invalid FHIR resource", "details": result.errors},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            # Extract data from resource
            vaccine_name = ""
            vaccine_code = resource_data.get('vaccineCode', {})
            
            if 'text' in vaccine_code:
                vaccine_name = vaccine_code['text']
            elif 'coding' in vaccine_code and vaccine_code['coding']:
                vaccine_name = vaccine_code['coding'][0].get('display', '')
                
            date_administered = None
            occurrence = resource_data.get('occurrenceDateTime')
            
            if occurrence:
                try:
                    date_administered = datetime.fromisoformat(
                        occurrence.replace('Z', '+00:00')
                    )
                except ValueError:
                    pass
                    
            lot_number = resource_data.get('lotNumber', '')
            
            site = ""
            site_data = resource_data.get('site', {})
            
            if 'text' in site_data:
                site = site_data['text']
            elif 'coding' in site_data and site_data['coding']:
                site = site_data['coding'][0].get('display', '')
                
            administered_by = ""
            
            for performer in resource_data.get('performer', []):
                actor = performer.get('actor', {})
                
                if 'display' in actor:
                    administered_by = actor['display']
                    break
                    
            notes = ""
            
            for note in resource_data.get('note', []):
                if 'text' in note:
                    notes = note['text']
                    break
                    
            # Create vaccination record
            record = VaccinationRecord(
                user=request.user,
                vaccine_name=vaccine_name,
                date_administered=date_administered,
                lot_number=lot_number,
                site=site,
                administered_by=administered_by,
                notes=notes
            )
            
            record.save()
            
            # Return created resource
            return Response(
                {
                    "resourceType": "Immunization",
                    "id": str(record.id),
                    "status": "completed",
                    "vaccineCode": {
                        "text": record.vaccine_name
                    },
                    "patient": {
                        "reference": f"Patient/{record.user.id}"
                    },
                    "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
                    "recorded": record.created_at.isoformat(),
                    "lotNumber": record.lot_number,
                    "site": {
                        "text": record.site
                    },
                    "performer": [
                        {
                            "actor": {
                                "display": record.administered_by
                            }
                        }
                    ],
                    "note": [
                        {
                            "text": record.notes
                        }
                    ]
                },
                status=status.HTTP_201_CREATED
            )
            
        except Exception as e:
            logger.exception("Error creating FHIR resource")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            
    def update(self, request, pk=None):
        """Update an existing FHIR resource."""
        # Get vaccination record
        user = request.user
        
        try:
            if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
                # Admins and government officials can update all records
                record = VaccinationRecord.objects.get(id=pk)
            else:
                # Other users can only update their own records
                record = VaccinationRecord.objects.get(id=pk, user=user)
                
        except VaccinationRecord.DoesNotExist:
            return Response({"error": "Resource not found"}, status=status.HTTP_404_NOT_FOUND)
            
        # Validate FHIR resource
        try:
            resource_data = request.data
            
            # Check resource type
            if 'resourceType' not in resource_data:
                return Response({"error": "Missing resourceType"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Currently only support Immunization resources
            if resource_data['resourceType'] != 'Immunization':
                return Response(
                    {"error": f"Unsupported resourceType: {resource_data['resourceType']}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            # Validate resource
            validator = AdvancedFHIRValidator()
            result = validator.validate_resource(resource_data)
            
            if not result.valid:
                return Response(
                    {"error": "Invalid FHIR resource", "details": result.errors},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            # Extract data from resource
            vaccine_name = ""
            vaccine_code = resource_data.get('vaccineCode', {})
            
            if 'text' in vaccine_code:
                vaccine_name = vaccine_code['text']
            elif 'coding' in vaccine_code and vaccine_code['coding']:
                vaccine_name = vaccine_code['coding'][0].get('display', '')
                
            date_administered = None
            occurrence = resource_data.get('occurrenceDateTime')
            
            if occurrence:
                try:
                    date_administered = datetime.fromisoformat(
                        occurrence.replace('Z', '+00:00')
                    )
                except ValueError:
                    pass
                    
            lot_number = resource_data.get('lotNumber', '')
            
            site = ""
            site_data = resource_data.get('site', {})
            
            if 'text' in site_data:
                site = site_data['text']
            elif 'coding' in site_data and site_data['coding']:
                site = site_data['coding'][0].get('display', '')
                
            administered_by = ""
            
            for performer in resource_data.get('performer', []):
                actor = performer.get('actor', {})
                
                if 'display' in actor:
                    administered_by = actor['display']
                    break
                    
            notes = ""
            
            for note in resource_data.get('note', []):
                if 'text' in note:
                    notes = note['text']
                    break
                    
            # Update vaccination record
            record.vaccine_name = vaccine_name
            record.date_administered = date_administered
            record.lot_number = lot_number
            record.site = site
            record.administered_by = administered_by
            record.notes = notes
            
            record.save()
            
            # Return updated resource
            return Response(
                {
                    "resourceType": "Immunization",
                    "id": str(record.id),
                    "status": "completed",
                    "vaccineCode": {
                        "text": record.vaccine_name
                    },
                    "patient": {
                        "reference": f"Patient/{record.user.id}"
                    },
                    "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
                    "recorded": record.created_at.isoformat(),
                    "lotNumber": record.lot_number,
                    "site": {
                        "text": record.site
                    },
                    "performer": [
                        {
                            "actor": {
                                "display": record.administered_by
                            }
                        }
                    ],
                    "note": [
                        {
                            "text": record.notes
                        }
                    ]
                }
            )
            
        except Exception as e:
            logger.exception("Error updating FHIR resource")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            
    @action(detail=False, methods=['post'])
    def validate(self, request):
        """Validate a FHIR resource."""
        try:
            resource_data = request.data
            
            # Check resource type
            if 'resourceType' not in resource_data:
                return Response({"error": "Missing resourceType"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Validate resource
            validator = AdvancedFHIRValidator()
            result = validator.validate_resource(resource_data)
            
            return Response({
                "valid": result.valid,
                "errors": result.errors,
                "warnings": result.warnings
            })
            
        except Exception as e:
            logger.exception("Error validating FHIR resource")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            
    @action(detail=False, methods=['post'])
    def parse(self, request):
        """Parse a FHIR resource from various formats."""
        try:
            # Get content and format
            content = request.data.get('content')
            format_type = request.data.get('format', 'UK')
            
            if not content:
                return Response({"error": "Missing content"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Parse content based on format
            if format_type == 'UK':
                parser = NHSFHIRParser()
                result = parser.parse_nhs_vaccination_record(content)
            elif format_type == 'US':
                parser = USCDCFHIRParser()
                result = parser.parse_cdc_vaccination_record(content)
            elif format_type == 'EU':
                parser = EUDCCParser()
                if content.startswith('HC1:'):
                    # Parse QR code
                    dcc_data = parser.parse_qr_code(content)
                    result = parser.parse_dcc_json(dcc_data)
                else:
                    # Parse JSON directly
                    result = parser.parse_dcc_json(content)
            elif format_type == 'AU':
                parser = AusMHRFHIRParser()
                result = parser.parse_mhr_immunization_record(content)
            else:
                return Response(
                    {"error": f"Unsupported format: {format_type}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
            return Response({"result": result})
            
        except Exception as e:
            logger.exception("Error parsing FHIR resource")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
            
    @action(detail=False, methods=['post'])
    def convert(self, request):
        """Convert a FHIR resource to a different format."""
        try:
            # Get resource and target format
            resource_data = request.data.get('resource')
            source_format = request.data.get('sourceFormat')
            target_format = request.data.get('targetFormat')
            output_format = request.data.get('outputFormat', 'json')
            
            if not resource_data:
                return Response({"error": "Missing resource"}, status=status.HTTP_400_BAD_REQUEST)
                
            if not source_format or not target_format:
                return Response({"error": "Missing source or target format"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Create resource
            resource = ResourceFactory.create(resource_data.get('resourceType', 'Bundle'), resource_data)
            
            # Convert resource
            if source_format == 'UK' and target_format == 'EU':
                # Convert NHS to EU DCC
                exporter = EUDCCExporter()
                result = exporter.convert_from_fhir([resource])
                
            elif source_format == 'US' and target_format == 'UK':
                # Convert US CDC to NHS
                exporter = NHSFHIRExporter()
                result = exporter.export_vaccination_record(
                    resource_data.get('patient', {}),
                    [resource_data],
                    format_type=output_format
                )
                
            elif source_format == 'AU' and target_format == 'UK':
                # Convert Australian MHR to NHS
                exporter = NHSFHIRExporter()
                result = exporter.export_vaccination_record(
                    resource_data.get('patient', {}),
                    [resource_data],
                    format_type=output_format
                )
                
            else:
                # Use generic exporter
                exporter = AdvancedFHIRExporter()
                result = exporter.export_resource(
                    resource,
                    format_type=output_format,
                    country_format=target_format
                )
                
            return Response({"result": result})
            
        except Exception as e:
            logger.exception("Error converting FHIR resource")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    def export(self, request):
        """Export a vaccination record as a FHIR resource."""
        try:
            # Get vaccination record ID
            record_id = request.data.get('recordId')
            format_type = request.data.get('format', 'UK')
            output_format = request.data.get('outputFormat', 'json')
            
            if not record_id:
                return Response({"error": "Missing recordId"}, status=status.HTTP_400_BAD_REQUEST)
                
            # Get vaccination record
            user = request.user
            
            try:
                if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
                    # Admins and government officials can see all records
                    record = VaccinationRecord.objects.get(id=record_id)
                else:
                    # Other users can only see their own records
                    record = VaccinationRecord.objects.get(id=record_id, user=user)
                    
            except VaccinationRecord.DoesNotExist:
                return Response({"error": "Resource not found"}, status=status.HTTP_404_NOT_FOUND)
                
            # Create patient resource
            patient_data = {
                "resourceType": "Patient",
                "id": str(record.user.id),
                "name": [
                    {
                        "use": "official",
                        "family": record.user.last_name,
                        "given": [record.user.first_name]
                    }
                ]
            }
            
            if hasattr(record.user, 'date_of_birth'):
                patient_data["birthDate"] = record.user.date_of_birth.isoformat() if record.user.date_of_birth else None
                
            # Create immunization resource
            immunization_data = {
                "resourceType": "Immunization",
                "id": str(record.id),
                "status": "completed",
                "vaccineCode": {
                    "text": record.vaccine_name
                },
                "patient": {
                    "reference": f"Patient/{record.user.id}"
                },
                "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
                "recorded": record.created_at.isoformat(),
                "lotNumber": record.lot_number,
                "site": {
                    "text": record.site
                },
                "performer": [
                    {
                        "actor": {
                            "display": record.administered_by
                        }
                    }
                ],
                "note": [
                    {
                        "text": record.notes
                    }
                ]
            }
            
            # Export based on format
            if format_type == 'UK':
                exporter = NHSFHIRExporter()
                result = exporter.export_vaccination_record(patient_data, [immunization_data], output_format)
            elif format_type == 'US':
                exporter = USCDCFHIRExporter()
                result = exporter.export_vaccination_record(patient_data, [immunization_data], output_format)
            elif format_type == 'EU':
                # For EU, we need to convert to EU DCC format
                exporter = EUDCCExporter()
                resources = [
                    ResourceFactory.create("Patient", patient_data),
                    ResourceFactory.create("Immunization", immunization_data)
                ]
                result = exporter.convert_from_fhir(resources)
                
                # Convert to JSON if not already
                if isinstance(result, dict):
                    result = json.dumps(result)
            elif format_type == 'AU':
                exporter = AusMHRFHIRExporter()
                result = exporter.export_vaccination_record(patient_data, [immunization_data], output_format)
            else:
                # Use generic exporter
                exporter = AdvancedFHIRExporter()
                result = exporter.export_vaccination_record(
                    patient_data,
                    [immunization_data],
                    format_type=output_format,
                    country_format=format_type
                )
                
            return Response({"result": result})
            
        except Exception as e:
            logger.exception("Error exporting FHIR resource")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

# Django view functions for non-REST API endpoints
@csrf_exempt
@require_http_methods(["POST"])
@custom_api_view(permissions=['vaccination.view_vaccinationrecord'])
def validate_fhir(request):
    """Custom API endpoint for validating FHIR resources."""
    try:
        # Get resource data
        resource_data = request.json_data
        
        # Validate resource
        validator = AdvancedFHIRValidator()
        result = validator.validate_resource(resource_data)
        
        return {
            "valid": result.valid,
            "errors": [{"message": e["message"], "path": e.get("path")} for e in result.errors],
            "warnings": [{"message": w["message"], "path": w.get("path")} for w in result.warnings]
        }
        
    except Exception as e:
        logger.exception("Error validating FHIR resource")
        raise ValidationError(str(e))

@csrf_exempt
@require_http_methods(["POST"])
@custom_api_view(permissions=['vaccination.add_vaccinationrecord'])
def import_fhir(request):
    """Custom API endpoint for importing FHIR resources."""
    try:
        # Get resource data and user ID
        resource_data = request.json_data.get('resource')
        user_id = request.json_data.get('userId')
        
        if not resource_data:
            raise ValidationError("Missing resource data")
            
        # Get user
        if user_id:
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                raise ValidationError(f"User with ID {user_id} not found")
        else:
            user = request.user
            
        # Check permission to add records for other users
        if user_id and user != request.user:
            if not (request.user.is_staff or (
                hasattr(request.user, 'role') and 
                request.user.role.name == 'Government Official'
            )):
                raise AuthorizationError("Not authorized to add records for other users")
                
        # Parse FHIR resource
        if resource_data.get('resourceType') == 'Bundle':
            # Extract resources from Bundle
            resources = []
            
            for entry in resource_data.get('entry', []):
                resource = entry.get('resource')
                
                if resource and resource.get('resourceType') == 'Immunization':
                    resources.append(resource)
        else:
            # Single resource
            if resource_data.get('resourceType') != 'Immunization':
                raise ValidationError(f"Unsupported resource type: {resource_data.get('resourceType')}")
                
            resources = [resource_data]
            
        # Create vaccination records
        created_records = []
        
        for resource in resources:
            # Extract data from resource
            vaccine_name = ""
            vaccine_code = resource.get('vaccineCode', {})
            
            if 'text' in vaccine_code:
                vaccine_name = vaccine_code['text']
            elif 'coding' in vaccine_code and vaccine_code['coding']:
                vaccine_name = vaccine_code['coding'][0].get('display', '')
                
            date_administered = None
            occurrence = resource.get('occurrenceDateTime')
            
            if occurrence:
                try:
                    date_administered = datetime.fromisoformat(
                        occurrence.replace('Z', '+00:00')
                    )
                except ValueError:
                    pass
                    
            lot_number = resource.get('lotNumber', '')
            
            site = ""
            site_data = resource.get('site', {})
            
            if 'text' in site_data:
                site = site_data['text']
            elif 'coding' in site_data and site_data['coding']:
                site = site_data['coding'][0].get('display', '')
                
            administered_by = ""
            
            for performer in resource.get('performer', []):
                actor = performer.get('actor', {})
                
                if 'display' in actor:
                    administered_by = actor['display']
                    break
                    
            notes = ""
            
            for note in resource.get('note', []):
                if 'text' in note:
                    notes = note['text']
                    break
                    
            # Create vaccination record
            record = VaccinationRecord(
                user=user,
                vaccine_name=vaccine_name,
                date_administered=date_administered,
                lot_number=lot_number,
                site=site,
                administered_by=administered_by,
                notes=notes
            )
            
            record.save()
            created_records.append(record)
            
        # Serialize and return created records
        serializer = VaccinationRecordSerializer(created_records, many=True)
        
        return {
            "message": f"Successfully imported {len(created_records)} vaccination records",
            "records": serializer.data
        }
        
    except Exception as e:
        logger.exception("Error importing FHIR resource")
        if isinstance(e, (ValidationError, AuthorizationError)):
            raise e
        else:
            raise ValidationError(str(e))


@csrf_exempt
@require_http_methods(["GET"])
@custom_api_view(permissions=['vaccination.view_vaccinationrecord'])
def immunization_list(request):
    """List all immunization resources."""
    try:
        # Get user's vaccination records
        user = request.user
        
        if user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official'):
            # Admins and government officials can see all records
            vaccination_records = VaccinationRecord.objects.all()
        else:
            # Other users can only see their own records
            vaccination_records = VaccinationRecord.objects.filter(user=user)
            
        # Convert to FHIR resources
        exporter = AdvancedFHIRExporter()
        resources = []
        
        for record in vaccination_records:
            # Create a FHIR Immunization resource
            data = {
                "resourceType": "Immunization",
                "id": str(record.id),
                "status": "completed",
                "vaccineCode": {
                    "text": record.vaccine_name
                },
                "patient": {
                    "reference": f"Patient/{record.user.id}",
                    "display": record.user.get_full_name() or record.user.username
                },
                "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
                "lotNumber": record.lot_number,
                "performer": [
                    {
                        "actor": {
                            "display": record.administered_by
                        }
                    }
                ],
                "note": [
                    {
                        "text": record.notes
                    }
                ] if record.notes else []
            }
            
            # Add site information if available
            if record.site:
                data["site"] = {
                    "text": record.site
                }
                
            resources.append(data)
            
        # Create a FHIR Bundle
        bundle = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": len(resources),
            "entry": [
                {
                    "resource": resource
                } for resource in resources
            ]
        }
        
        return bundle
        
    except Exception as e:
        logger.exception("Error listing immunization resources")
        if isinstance(e, (ValidationError, AuthorizationError)):
            raise e
        else:
            raise ValidationError(str(e))


@csrf_exempt
@require_http_methods(["GET", "PUT", "DELETE"])
@custom_api_view(permissions=['vaccination.view_vaccinationrecord'])
def immunization_detail(request, id):
    """Get, update or delete an immunization resource."""
    try:
        # Get vaccination record
        try:
            record = VaccinationRecord.objects.get(id=id)
        except VaccinationRecord.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
            
        # Check permissions
        user = request.user
        if not (user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official') or record.user == user):
            raise AuthorizationError("Not authorized to access this record")
            
        # Handle GET request
        if request.method == "GET":
            # Create a FHIR Immunization resource
            data = {
                "resourceType": "Immunization",
                "id": str(record.id),
                "status": "completed",
                "vaccineCode": {
                    "text": record.vaccine_name
                },
                "patient": {
                    "reference": f"Patient/{record.user.id}",
                    "display": record.user.get_full_name() or record.user.username
                },
                "occurrenceDateTime": record.date_administered.isoformat() if record.date_administered else None,
                "lotNumber": record.lot_number,
                "performer": [
                    {
                        "actor": {
                            "display": record.administered_by
                        }
                    }
                ],
                "note": [
                    {
                        "text": record.notes
                    }
                ] if record.notes else []
            }
            
            # Add site information if available
            if record.site:
                data["site"] = {
                    "text": record.site
                }
                
            return data
            
        # Handle PUT request
        elif request.method == "PUT":
            # Check permission to update records
            if not (user.is_staff or (hasattr(user, 'role') and user.role.name in ['Government Official', 'Medical Provider'])):
                raise AuthorizationError("Not authorized to update this record")
                
            # Get resource data
            resource_data = request.json_data
            
            # Update vaccination record
            vaccine_name = ""
            vaccine_code = resource_data.get('vaccineCode', {})
            
            if 'text' in vaccine_code:
                vaccine_name = vaccine_code['text']
            elif 'coding' in vaccine_code and vaccine_code['coding']:
                vaccine_name = vaccine_code['coding'][0].get('display', '')
                
            date_administered = None
            occurrence = resource_data.get('occurrenceDateTime')
            
            if occurrence:
                try:
                    date_administered = datetime.fromisoformat(
                        occurrence.replace('Z', '+00:00')
                    )
                except ValueError:
                    pass
                    
            lot_number = resource_data.get('lotNumber', '')
            
            site = ""
            site_data = resource_data.get('site', {})
            
            if 'text' in site_data:
                site = site_data['text']
            elif 'coding' in site_data and site_data['coding']:
                site = site_data['coding'][0].get('display', '')
                
            administered_by = ""
            
            for performer in resource_data.get('performer', []):
                actor = performer.get('actor', {})
                
                if 'display' in actor:
                    administered_by = actor['display']
                    break
                    
            notes = ""
            
            for note in resource_data.get('note', []):
                if 'text' in note:
                    notes = note['text']
                    break
                    
            # Update record
            record.vaccine_name = vaccine_name
            record.date_administered = date_administered
            record.lot_number = lot_number
            record.site = site
            record.administered_by = administered_by
            record.notes = notes
            
            record.save()
            
            # Return updated resource
            return Response(status=status.HTTP_204_NO_CONTENT)
            
        # Handle DELETE request
        elif request.method == "DELETE":
            # Check permission to delete records
            if not (user.is_staff or (hasattr(user, 'role') and user.role.name == 'Government Official')):
                raise AuthorizationError("Not authorized to delete this record")
                
            # Delete record
            record.delete()
            
            return Response(status=status.HTTP_204_NO_CONTENT)
            
    except Exception as e:
        logger.exception("Error handling immunization resource")
        if isinstance(e, (ValidationError, AuthorizationError)):
            raise e
        else:
            raise ValidationError(str(e))


@csrf_exempt
@require_http_methods(["GET"])
@custom_api_view(permissions=['users.view_user'])
def patient_list(request):
    """List all patient resources."""
    try:
        # Get users
        user = request.user
        
        if user.is_staff or (hasattr(user, 'role') and user.role.name in ['Government Official', 'Medical Provider']):
            # Admins, government officials, and medical providers can see all users
            users = User.objects.all()
        else:
            # Other users can only see themselves and their family members
            users = [user]
            
            # Add family members if available
            if hasattr(user, 'family_members'):
                users.extend(user.family_members.all())
            
        # Convert to FHIR resources
        resources = []
        
        for user_obj in users:
            # Create a FHIR Patient resource
            data = {
                "resourceType": "Patient",
                "id": str(user_obj.id),
                "identifier": [
                    {
                        "system": "urn:oid:2.16.840.1.113883.2.4.6.3",
                        "value": user_obj.username
                    }
                ],
                "name": [
                    {
                        "family": user_obj.last_name,
                        "given": [user_obj.first_name]
                    }
                ],
                "telecom": [
                    {
                        "system": "email",
                        "value": user_obj.email
                    }
                ]
            }
            
            # Add birthdate if available
            if hasattr(user_obj, 'date_of_birth') and user_obj.date_of_birth:
                data["birthDate"] = user_obj.date_of_birth.isoformat()
                
            # Add gender if available
            if hasattr(user_obj, 'gender') and user_obj.gender:
                data["gender"] = user_obj.gender.lower()
                
            resources.append(data)
            
        # Create a FHIR Bundle
        bundle = {
            "resourceType": "Bundle",
            "type": "searchset",
            "total": len(resources),
            "entry": [
                {
                    "resource": resource
                } for resource in resources
            ]
        }
        
        return bundle
        
    except Exception as e:
        logger.exception("Error listing patient resources")
        if isinstance(e, (ValidationError, AuthorizationError)):
            raise e
        else:
            raise ValidationError(str(e))


@csrf_exempt
@require_http_methods(["GET"])
@custom_api_view(permissions=['users.view_user'])
def patient_detail(request, id):
    """Get a patient resource."""
    try:
        # Get user
        try:
            user_obj = User.objects.get(id=id)
        except User.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
            
        # Check permissions
        user = request.user
        is_self = user.id == user_obj.id
        is_family = hasattr(user, 'family_members') and user_obj in user.family_members.all()
        is_authorized = user.is_staff or (hasattr(user, 'role') and user.role.name in ['Government Official', 'Medical Provider'])
        
        if not (is_self or is_family or is_authorized):
            raise AuthorizationError("Not authorized to access this user")
            
        # Create a FHIR Patient resource
        data = {
            "resourceType": "Patient",
            "id": str(user_obj.id),
            "identifier": [
                {
                    "system": "urn:oid:2.16.840.1.113883.2.4.6.3",
                    "value": user_obj.username
                }
            ],
            "name": [
                {
                    "family": user_obj.last_name,
                    "given": [user_obj.first_name]
                }
            ],
            "telecom": [
                {
                    "system": "email",
                    "value": user_obj.email
                }
            ]
        }
        
        # Add birthdate if available
        if hasattr(user_obj, 'date_of_birth') and user_obj.date_of_birth:
            data["birthDate"] = user_obj.date_of_birth.isoformat()
            
        # Add gender if available
        if hasattr(user_obj, 'gender') and user_obj.gender:
            data["gender"] = user_obj.gender.lower()
            
        # Add address if available
        if hasattr(user_obj, 'address') and user_obj.address:
            data["address"] = [
                {
                    "line": [user_obj.address],
                    "city": getattr(user_obj, 'city', ''),
                    "postalCode": getattr(user_obj, 'postal_code', ''),
                    "country": getattr(user_obj, 'country', '')
                }
            ]
            
        return data
        
    except Exception as e:
        logger.exception("Error getting patient resource")
        if isinstance(e, (ValidationError, AuthorizationError)):
            raise e
        else:
            raise ValidationError(str(e))
