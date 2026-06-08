"""
Mobile API Views Module
------------------
API endpoints specifically designed for mobile applications:
- Optimized responses for mobile devices
- Push notification management
- Offline data synchronization
"""

import json
import logging
from datetime import datetime, timedelta
import uuid

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User
from django.db.models import Q

from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from users.models import User
from vaccination.models import VaccinationRecord
from public.fhir_parser import FHIRParser

from .core import api_view as custom_api_view, ValidationError, AuthorizationError

# Setup logging
logger = logging.getLogger(__name__)

class MobileAPIPermission(permissions.BasePermission):
    """Permission for mobile API access."""
    
    def has_permission(self, request, view):
        # Require authentication for all mobile API endpoints
        if not request.user.is_authenticated:
            return False
            
        # Allow all authenticated users to access mobile API
        return True

class MobileAPIViewSet(viewsets.ViewSet):
    """
    Mobile-optimized API viewset.
    
    Provides endpoints specifically designed for mobile applications
    with optimized payload sizes and support for offline synchronization.
    """
    
    permission_classes = [MobileAPIPermission]
    
    def list(self, request):
        """Get available mobile API endpoints."""
        return Response({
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
        })
        
    @action(detail=False, methods=['get'])
    def profile(self, request):
        """Get user profile data optimized for mobile."""
        user = request.user
        
        # Get basic user info
        profile_data = {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
        
        # Add role if available
        if hasattr(user, 'role'):
            profile_data["role"] = user.role.name
            
        # Add extra profile data if available
        if hasattr(user, 'profile'):
            profile = user.profile
            profile_data.update({
                "phone": getattr(profile, 'phone', ''),
                "address": getattr(profile, 'address', ''),
                "date_of_birth": getattr(profile, 'date_of_birth', ''),
                "national_id": getattr(profile, 'national_id', '')
            })
            
        return Response(profile_data)
        
    @action(detail=False, methods=['get', 'post'])
    def vaccination_records(self, request):
        """
        Get or create vaccination records optimized for mobile.
        
        GET: Retrieve vaccination records with minimal data
        POST: Create a new vaccination record
        """
        if request.method == 'GET':
            # Get user's vaccination records
            user = request.user
            
            # Support for family members if applicable
            family_member_id = request.query_params.get('family_member_id')
            
            if family_member_id and hasattr(user, 'family_members'):
                # Check if user has permission to access this family member
                try:
                    family_member = user.family_members.get(id=family_member_id)
                    records = VaccinationRecord.objects.filter(user=family_member)
                except Exception:
                    return Response(
                        {"error": "Family member not found or access denied"},
                        status=status.HTTP_403_FORBIDDEN
                    )
            else:
                # Get user's own records
                records = VaccinationRecord.objects.filter(user=user)
                
            # Apply filters if provided
            vaccine_type = request.query_params.get('vaccine_type')
            if vaccine_type:
                records = records.filter(vaccine_name__icontains=vaccine_type)
                
            date_from = request.query_params.get('date_from')
            if date_from:
                try:
                    date_from = datetime.fromisoformat(date_from.replace('Z', '+00:00'))
                    records = records.filter(date_administered__gte=date_from)
                except ValueError:
                    pass
                    
            date_to = request.query_params.get('date_to')
            if date_to:
                try:
                    date_to = datetime.fromisoformat(date_to.replace('Z', '+00:00'))
                    records = records.filter(date_administered__lte=date_to)
                except ValueError:
                    pass
                
            # Format records for mobile (minimal data)
            formatted_records = []
            
            for record in records:
                formatted_records.append({
                    "id": str(record.id),
                    "vaccine_name": record.vaccine_name,
                    "date_administered": record.date_administered.isoformat() if record.date_administered else None,
                    "dose_number": record.dose_number if hasattr(record, 'dose_number') else None,
                    "administered_by": record.administered_by,
                    "last_updated": record.updated_at.isoformat() if hasattr(record, 'updated_at') else record.created_at.isoformat()
                })
                
            # Add last sync timestamp
            response_data = {
                "records": formatted_records,
                "timestamp": datetime.utcnow().isoformat() + 'Z'
            }
            
            return Response(response_data)
            
        elif request.method == 'POST':
            # Create a new vaccination record
            try:
                data = request.data
                
                # Validate required fields
                required_fields = ['vaccine_name', 'date_administered']
                for field in required_fields:
                    if field not in data:
                        return Response(
                            {"error": f"Missing required field: {field}"},
                            status=status.HTTP_400_BAD_REQUEST
                        )
                        
                # Parse date
                try:
                    date_administered = datetime.fromisoformat(
                        data['date_administered'].replace('Z', '+00:00')
                    )
                except ValueError:
                    return Response(
                        {"error": "Invalid date format for date_administered"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                    
                # Create vaccination record
                record = VaccinationRecord(
                    user=request.user,
                    vaccine_name=data['vaccine_name'],
                    date_administered=date_administered,
                    lot_number=data.get('lot_number', ''),
                    site=data.get('site', ''),
                    administered_by=data.get('administered_by', ''),
                    notes=data.get('notes', '')
                )
                
                # Add dose number if provided
                if 'dose_number' in data:
                    record.dose_number = data['dose_number']
                    
                record.save()
                
                # Return created record
                return Response({
                    "id": str(record.id),
                    "vaccine_name": record.vaccine_name,
                    "date_administered": record.date_administered.isoformat(),
                    "message": "Vaccination record created successfully"
                }, status=status.HTTP_201_CREATED)
                
            except Exception as e:
                logger.exception("Error creating vaccination record")
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
    @action(detail=False, methods=['get', 'post'])
    def notifications(self, request):
        """
        Manage push notifications.
        
        GET: Retrieve recent notifications
        POST: Register or update push notification subscription
        """
        if request.method == 'GET':
            # Get recent notifications for the user
            try:
                # Check if Notification model exists
                try:
                    from notifications.models import Notification
                    
                    # Get notifications for the user
                    notifications = Notification.objects.filter(
                        user=request.user
                    ).order_by('-created_at')[:20]
                    
                    # Format notifications for mobile
                    formatted_notifications = []
                    
                    for notification in notifications:
                        formatted_notifications.append({
                            "id": str(notification.id),
                            "title": notification.title,
                            "message": notification.message,
                            "created_at": notification.created_at.isoformat(),
                            "read": notification.read,
                            "type": notification.notification_type,
                            "data": notification.data
                        })
                        
                    return Response({
                        "notifications": formatted_notifications,
                        "unread_count": Notification.objects.filter(
                            user=request.user, 
                            read=False
                        ).count()
                    })
                    
                except ImportError:
                    # Fallback if notification model doesn't exist
                    logger.warning("Notification model not found, returning empty list")
                    return Response({
                        "notifications": [],
                        "unread_count": 0
                    })
                    
            except Exception as e:
                logger.exception("Error getting notifications")
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        elif request.method == 'POST':
            # Register or update push notification subscription
            try:
                data = request.data
                
                # Validate subscription data
                if 'subscription' not in data:
                    return Response(
                        {"error": "Missing subscription data"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                    
                subscription = data['subscription']
                
                # Check if PushSubscription model exists
                try:
                    from notifications.models import PushSubscription
                    
                    # Check if subscription already exists
                    existing_subscription = PushSubscription.objects.filter(
                        user=request.user,
                        endpoint=subscription.get('endpoint', '')
                    ).first()
                    
                    if existing_subscription:
                        # Update existing subscription
                        existing_subscription.p256dh = subscription.get('keys', {}).get('p256dh', '')
                        existing_subscription.auth = subscription.get('keys', {}).get('auth', '')
                        existing_subscription.updated_at = datetime.utcnow()
                        existing_subscription.save()
                        
                        return Response({
                            "message": "Push subscription updated successfully",
                            "id": str(existing_subscription.id)
                        })
                    else:
                        # Create new subscription
                        new_subscription = PushSubscription(
                            user=request.user,
                            endpoint=subscription.get('endpoint', ''),
                            p256dh=subscription.get('keys', {}).get('p256dh', ''),
                            auth=subscription.get('keys', {}).get('auth', '')
                        )
                        new_subscription.save()
                        
                        return Response({
                            "message": "Push subscription created successfully",
                            "id": str(new_subscription.id)
                        }, status=status.HTTP_201_CREATED)
                        
                except ImportError:
                    # Fallback if model doesn't exist
                    logger.warning("PushSubscription model not found")
                    return Response({
                        "message": "Push notifications not supported",
                        "error": "Feature not available"
                    }, status=status.HTTP_501_NOT_IMPLEMENTED)
                    
            except Exception as e:
                logger.exception("Error registering push subscription")
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )
                
    @action(detail=False, methods=['post'])
    def sync(self, request):
        """
        Synchronize offline data.
        
        POST: Receive and process offline data, and return updates
        """
        try:
            data = request.data
            
            # Get last sync timestamp
            last_sync = data.get('last_sync')
            last_sync_date = None
            
            if last_sync:
                try:
                    last_sync_date = datetime.fromisoformat(
                        last_sync.replace('Z', '+00:00')
                    )
                except ValueError:
                    pass
                    
            # Process offline changes
            if 'changes' in data:
                changes = data['changes']
                
                # Process vaccination record changes
                if 'vaccination_records' in changes:
                    vaccination_changes = changes['vaccination_records']
                    
                    # Process each vaccination record
                    for record_data in vaccination_changes:
                        record_id = record_data.get('id')
                        
                        if record_id:
                            # Update existing record
                            try:
                                record = VaccinationRecord.objects.get(
                                    id=record_id,
                                    user=request.user
                                )
                                
                                # Update fields
                                if 'vaccine_name' in record_data:
                                    record.vaccine_name = record_data['vaccine_name']
                                    
                                if 'date_administered' in record_data:
                                    try:
                                        record.date_administered = datetime.fromisoformat(
                                            record_data['date_administered'].replace('Z', '+00:00')
                                        )
                                    except ValueError:
                                        pass
                                        
                                if 'lot_number' in record_data:
                                    record.lot_number = record_data['lot_number']
                                    
                                if 'site' in record_data:
                                    record.site = record_data['site']
                                    
                                if 'administered_by' in record_data:
                                    record.administered_by = record_data['administered_by']
                                    
                                if 'notes' in record_data:
                                    record.notes = record_data['notes']
                                    
                                record.save()
                                
                            except VaccinationRecord.DoesNotExist:
                                # Record not found, ignore
                                pass
                                
                        else:
                            # Create new record
                            try:
                                # Validate required fields
                                if 'vaccine_name' not in record_data or 'date_administered' not in record_data:
                                    continue
                                    
                                # Parse date
                                try:
                                    date_administered = datetime.fromisoformat(
                                        record_data['date_administered'].replace('Z', '+00:00')
                                    )
                                except ValueError:
                                    continue
                                    
                                # Create record
                                record = VaccinationRecord(
                                    user=request.user,
                                    vaccine_name=record_data['vaccine_name'],
                                    date_administered=date_administered,
                                    lot_number=record_data.get('lot_number', ''),
                                    site=record_data.get('site', ''),
                                    administered_by=record_data.get('administered_by', ''),
                                    notes=record_data.get('notes', '')
                                )
                                
                                record.save()
                                
                            except Exception as e:
                                logger.exception("Error creating vaccination record during sync")
                                
            # Get updates since last sync
            updates = {}
            
            # Get vaccination records updated since last sync
            if last_sync_date:
                updated_records = VaccinationRecord.objects.filter(
                    user=request.user
                )
                
                if hasattr(VaccinationRecord, 'updated_at'):
                    updated_records = updated_records.filter(
                        updated_at__gte=last_sync_date
                    )
                else:
                    # Fallback to created_at
                    updated_records = updated_records.filter(
                        created_at__gte=last_sync_date
                    )
                    
                # Format records for mobile
                formatted_records = []
                
                for record in updated_records:
                    formatted_records.append({
                        "id": str(record.id),
                        "vaccine_name": record.vaccine_name,
                        "date_administered": record.date_administered.isoformat() if record.date_administered else None,
                        "lot_number": record.lot_number,
                        "site": record.site,
                        "administered_by": record.administered_by,
                        "notes": record.notes,
                        "last_updated": record.updated_at.isoformat() if hasattr(record, 'updated_at') else record.created_at.isoformat()
                    })
                    
                updates['vaccination_records'] = formatted_records
                
            # Return updates
            return Response({
                "updates": updates,
                "timestamp": datetime.utcnow().isoformat() + 'Z'
            })
            
        except Exception as e:
            logger.exception("Error syncing data")
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['get'])
    def offline_resources(self, request):
        """Get resources needed for offline mode."""
        return Response({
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
        })

# API for push notification management
@csrf_exempt
@require_http_methods(["POST"])
@custom_api_view(permissions=['users.change_user'])
def vapid_public_key(request):
    """Get VAPID public key for push notifications."""
    try:
        # Get VAPID public key from settings
        from django.conf import settings
        
        public_key = getattr(settings, 'VAPID_PUBLIC_KEY', None)
        
        if not public_key:
            raise ValidationError("VAPID public key not configured")
            
        return {
            "publicKey": public_key
        }
        
    except Exception as e:
        logger.exception("Error getting VAPID public key")
        raise ValidationError(str(e))

@csrf_exempt
@require_http_methods(["POST"])
@custom_api_view(permissions=['users.change_user'])
def subscribe_push(request):
    """Subscribe to push notifications."""
    try:
        # Get subscription data
        subscription = request.json_data
        
        if not subscription or 'endpoint' not in subscription:
            raise ValidationError("Invalid subscription data")
            
        # Check if PushSubscription model exists
        try:
            from notifications.models import PushSubscription
            
            # Check if subscription already exists
            existing_subscription = PushSubscription.objects.filter(
                user=request.user,
                endpoint=subscription.get('endpoint', '')
            ).first()
            
            if existing_subscription:
                # Update existing subscription
                existing_subscription.p256dh = subscription.get('keys', {}).get('p256dh', '')
                existing_subscription.auth = subscription.get('keys', {}).get('auth', '')
                existing_subscription.updated_at = datetime.utcnow()
                existing_subscription.save()
                
                return {
                    "success": True,
                    "message": "Push subscription updated successfully",
                    "id": str(existing_subscription.id)
                }
            else:
                # Create new subscription
                new_subscription = PushSubscription(
                    user=request.user,
                    endpoint=subscription.get('endpoint', ''),
                    p256dh=subscription.get('keys', {}).get('p256dh', ''),
                    auth=subscription.get('keys', {}).get('auth', '')
                )
                new_subscription.save()
                
                return {
                    "success": True,
                    "message": "Push subscription created successfully",
                    "id": str(new_subscription.id)
                }
                
        except ImportError:
            # Fallback if model doesn't exist
            logger.warning("PushSubscription model not found")
            raise ValidationError("Push notifications not supported")
            
    except Exception as e:
        logger.exception("Error subscribing to push notifications")
        raise ValidationError(str(e))

@csrf_exempt
@require_http_methods(["POST"])
@custom_api_view(permissions=['users.change_user'])
def unsubscribe_push(request):
    """Unsubscribe from push notifications."""
    try:
        # Get subscription data
        subscription = request.json_data
        
        if not subscription or 'endpoint' not in subscription:
            raise ValidationError("Invalid subscription data")
            
        # Check if PushSubscription model exists
        try:
            from notifications.models import PushSubscription
            
            # Delete subscription
            PushSubscription.objects.filter(
                user=request.user,
                endpoint=subscription.get('endpoint', '')
            ).delete()
            
            return {
                "success": True,
                "message": "Push subscription deleted successfully"
            }
                
        except ImportError:
            # Fallback if model doesn't exist
            logger.warning("PushSubscription model not found")
            raise ValidationError("Push notifications not supported")
            
    except Exception as e:
        logger.exception("Error unsubscribing from push notifications")
        raise ValidationError(str(e))
