from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.http import HttpResponseRedirect
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import (FamilyMember, NotificationPreference, PublicProfile, FamilyVaccinationRecord,
                  VaccinationCertificate, VaccinationSchedule, VaccinationReminder, VaccinationVerification,
                  ItemSearch, ItemReservation, StockAlert)
from .forms import (FamilyMemberForm, NotificationPreferenceForm, PublicProfileForm,
                  ItemSearchForm, ItemReservationForm, StockAlertForm,
                  FamilyVaccinationRecordForm, VaccinationCertificateVerificationForm,
                  VaccinationScheduleForm, VaccinationReminderForm, GenerateVaccinationCertificateForm)

User = get_user_model()

def public_home(request):
    """Home page for the public portal"""
    context = {
        'title': 'Public Portal - PRS',
    }
    return render(request, 'public/home.html', context)

def public_registration(request):
    """Public portal registration page"""
    if request.method == 'POST':
        # Handle user registration
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')
        
        # Validate input
        if not all([username, email, password, password_confirm]):
            messages.error(request, 'All fields are required.')
            return redirect('public:registration')
            
        if password != password_confirm:
            messages.error(request, 'Passwords do not match.')
            return redirect('public:registration')
            
        # Check if user already exists
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already taken.')
            return redirect('public:registration')
            
        if User.objects.filter(email=email).exists():
            messages.error(request, 'Email already registered.')
            return redirect('public:registration')
        
        # Create the user
        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                is_public=True,  # Flag as public portal user
            )
            
            # Create public profile
            PublicProfile.objects.create(user=user)
            
            # Create default notification preferences
            for notification_type, _ in NotificationPreference.NOTIFICATION_TYPES:
                NotificationPreference.objects.create(
                    user=user,
                    notification_type=notification_type,
                    notification_method='email',
                    enabled=True
                )
        
        messages.success(request, 'Registration successful! Please log in.')
        return redirect('users:login')
    
    context = {
        'title': 'Register - Public Portal',
    }
    return render(request, 'public/registration.html', context)

@login_required
def profile_management(request):
    """Manage user profile for public portal"""
    # Get or create profile
    profile, created = PublicProfile.objects.get_or_create(user=request.user)
    
    if request.method == 'POST':
        form = PublicProfileForm(request.POST, instance=profile)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.has_completed_profile = True
            profile.save()
            messages.success(request, 'Profile updated successfully!')
            return redirect('public:profile')
    else:
        form = PublicProfileForm(instance=profile)
    
    context = {
        'title': 'Manage Profile',
        'form': form,
        'profile': profile,
    }
    return render(request, 'public/profile.html', context)

@login_required
def family_management(request):
    """Manage family members"""
    family_members = FamilyMember.objects.filter(user=request.user).order_by('last_name', 'first_name')
    
    context = {
        'title': 'Family Management',
        'family_members': family_members,
    }
    return render(request, 'public/family.html', context)

@login_required
def add_family_member(request):
    """Add a new family member"""
    if request.method == 'POST':
        form = FamilyMemberForm(request.POST)
        if form.is_valid():
            family_member = form.save(commit=False)
            family_member.user = request.user
            family_member.save()
            messages.success(request, f'{family_member.first_name} {family_member.last_name} added to your family!')
            return redirect('public:family')
    else:
        form = FamilyMemberForm()
    
    context = {
        'title': 'Add Family Member',
        'form': form,
    }
    return render(request, 'public/family_form.html', context)

@login_required
def edit_family_member(request, member_id):
    """Edit a family member"""
    family_member = get_object_or_404(FamilyMember, id=member_id, user=request.user)
    
    if request.method == 'POST':
        form = FamilyMemberForm(request.POST, instance=family_member)
        if form.is_valid():
            form.save()
            messages.success(request, f'Details for {family_member.first_name} {family_member.last_name} updated!')
            return redirect('public:family')
    else:
        form = FamilyMemberForm(instance=family_member)
    
    context = {
        'title': 'Edit Family Member',
        'form': form,
        'family_member': family_member,
    }
    return render(request, 'public/family_form.html', context)

@login_required
def remove_family_member(request, member_id):
    """Remove a family member"""
    family_member = get_object_or_404(FamilyMember, id=member_id, user=request.user)
    
    if request.method == 'POST':
        name = f"{family_member.first_name} {family_member.last_name}"
        family_member.delete()
        messages.success(request, f'{name} has been removed from your family.')
        return redirect('public:family')
    
    context = {
        'title': 'Remove Family Member',
        'family_member': family_member,
    }
    return render(request, 'public/family_confirm_delete.html', context)

@login_required
def notification_preferences(request):
    """Manage notification preferences"""
    preferences = NotificationPreference.objects.filter(user=request.user)
    
    if request.method == 'POST':
        for preference in preferences:
            notification_type = preference.notification_type
            method_key = f"method_{notification_type}"
            enabled_key = f"enabled_{notification_type}"
            
            # Update notification method
            if method_key in request.POST:
                preference.notification_method = request.POST[method_key]
            
            # Update enabled status
            preference.enabled = enabled_key in request.POST
            
            preference.save()
        
        messages.success(request, 'Notification preferences updated!')
        return redirect('public:notifications')
    
    # Group preferences by type for easier display
    grouped_preferences = {}
    for pref in preferences:
        grouped_preferences[pref.notification_type] = pref
    
    context = {
        'title': 'Notification Preferences',
        'preferences': grouped_preferences,
        'notification_types': NotificationPreference.NOTIFICATION_TYPES,
        'notification_methods': NotificationPreference.NOTIFICATION_METHODS,
    }
    return render(request, 'public/notifications.html', context)


# Critical Item Locator Views
@login_required
def item_locator(request):
    """Main page for the critical item locator"""
    form = ItemSearchForm()
    context = {
        'title': 'Critical Item Locator',
        'form': form,
    }
    return render(request, 'public/item_locator.html', context)

@login_required
def item_search(request):
    """Search for critical items based on location and type"""
    if request.method == 'POST':
        form = ItemSearchForm(request.POST)
        if form.is_valid():
            search = form.save(commit=False)
            search.user = request.user
            
            # Get IP and user agent for analytics
            search.ip_address = request.META.get('REMOTE_ADDR')
            search.user_agent = request.META.get('HTTP_USER_AGENT')
            
            # TODO: In a real implementation, we would use a geocoding service to convert
            # the search_location to latitude and longitude
            # For now, we'll simulate this by hardcoding values
            search.latitude = 40.7128  # Example: New York
            search.longitude = -74.0060
            
            # Save the search record
            search.save()
            
            # Get inventory items that match the search criteria
            # In a real implementation, we would use a spatial query to find items within the radius
            # For now, we'll simulate this by querying all items of the specified type
            from merchant.models import InventoryItem, MerchantLocation
            
            locations = MerchantLocation.objects.all()
            items = InventoryItem.objects.filter(item_type=search.item_type, 
                                               location__in=locations,
                                               current_stock__gt=0)
            
            # Update the search with the number of results
            search.results_count = items.count()
            search.save()
            
            # Group items by location for better display
            items_by_location = {}
            for item in items:
                if item.location not in items_by_location:
                    items_by_location[item.location] = []
                items_by_location[item.location].append(item)
            
            context = {
                'title': f'Search Results - {search.item_type}',
                'search': search,
                'items_by_location': items_by_location,
                'form': form,
            }
            return render(request, 'public/item_search_results.html', context)
    else:
        form = ItemSearchForm()
    
    context = {
        'title': 'Search Critical Items',
        'form': form,
    }
    return render(request, 'public/item_search.html', context)

@login_required
def item_detail(request, item_id):
    """View details of a specific inventory item"""
    from merchant.models import InventoryItem
    
    item = get_object_or_404(InventoryItem, id=item_id)
    
    # Check if the user can reserve this item based on pandemic restrictions
    # This would typically involve checking the user's profile, family members,
    # previous purchases, etc.
    user_can_reserve = True
    max_reservable_quantity = 5  # Default limit
    reason = ""
    
    # Check if user has already reserved this item recently
    existing_reservations = ItemReservation.objects.filter(
        user=request.user,
        inventory_item__item_type=item.item_type,
        status__in=['pending', 'confirmed'],
        reservation_date__gte=timezone.now() - timezone.timedelta(days=7)
    ).count()
    
    if existing_reservations > 0:
        user_can_reserve = False
        reason = "You already have a pending or confirmed reservation for this item type within the last 7 days."
    
    # Create reservation form if user can reserve
    if user_can_reserve:
        form = ItemReservationForm(user=request.user, max_quantity=max_reservable_quantity)
    else:
        form = None
    
    context = {
        'title': f'Item Details - {item.name}',
        'item': item,
        'user_can_reserve': user_can_reserve,
        'reason': reason,
        'form': form,
    }
    return render(request, 'public/item_detail.html', context)

@login_required
def reserve_item(request, item_id, location_id):
    """Reserve a critical item at a specific merchant location"""
    from merchant.models import InventoryItem, MerchantLocation
    
    item = get_object_or_404(InventoryItem, id=item_id)
    location = get_object_or_404(MerchantLocation, id=location_id)
    
    # Check if item is available at this location
    if item.location != location or item.current_stock <= 0:
        messages.error(request, 'This item is no longer available at the selected location.')
        return redirect('public:item_locator')
    
    # Determine maximum reservable quantity
    max_reservable_quantity = min(item.current_stock, 5)  # Default limit is 5 or stock level
    
    if request.method == 'POST':
        form = ItemReservationForm(request.POST, user=request.user, max_quantity=max_reservable_quantity)
        if form.is_valid():
            # Create the reservation
            reservation = form.save(commit=False)
            reservation.user = request.user
            reservation.inventory_item = item
            reservation.merchant_location = location
            
            # Apply validation logic again server-side
            if reservation.quantity > max_reservable_quantity:
                messages.error(request, f'You can only reserve up to {max_reservable_quantity} of this item.')
                return redirect('public:item_detail', item_id=item.id)
            
            # Save the reservation
            reservation.save()
            
            # Update inventory stock level (reduce by reserved amount)
            item.current_stock -= reservation.quantity
            item.save()
            
            messages.success(request, f'Your reservation has been created! Confirmation code: {reservation.confirmation_code}')
            return redirect('public:reservation_detail', confirmation_code=reservation.confirmation_code)
    else:
        form = ItemReservationForm(user=request.user, max_quantity=max_reservable_quantity)
    
    context = {
        'title': f'Reserve {item.name}',
        'item': item,
        'location': location,
        'form': form,
        'max_quantity': max_reservable_quantity,
    }
    return render(request, 'public/reserve_item.html', context)

@login_required
def my_reservations(request):
    """View all reservations for the current user"""
    reservations = ItemReservation.objects.filter(user=request.user).order_by('-reservation_date')
    
    # Group reservations by status for easier display
    active_reservations = reservations.filter(status__in=['pending', 'confirmed'])
    past_reservations = reservations.filter(status__in=['completed', 'canceled', 'expired'])
    
    context = {
        'title': 'My Reservations',
        'active_reservations': active_reservations,
        'past_reservations': past_reservations,
    }
    return render(request, 'public/my_reservations.html', context)

@login_required
def reservation_detail(request, confirmation_code):
    """View details of a specific reservation"""
    reservation = get_object_or_404(ItemReservation, confirmation_code=confirmation_code, user=request.user)
    
    context = {
        'title': f'Reservation Details - {reservation.confirmation_code}',
        'reservation': reservation,
    }
    return render(request, 'public/reservation_detail.html', context)

@login_required
def cancel_reservation(request, confirmation_code):
    """Cancel a reservation"""
    reservation = get_object_or_404(ItemReservation, confirmation_code=confirmation_code, user=request.user)
    
    # Only allow cancellation of pending or confirmed reservations
    if reservation.status not in ['pending', 'confirmed']:
        messages.error(request, f'This reservation cannot be canceled because it is already {reservation.status}.')
        return redirect('public:reservation_detail', confirmation_code=reservation.confirmation_code)
    
    if request.method == 'POST':
        # Update reservation status
        reservation.status = 'canceled'
        reservation.save()
        
        # Return the reserved quantity to inventory
        item = reservation.inventory_item
        item.current_stock += reservation.quantity
        item.save()
        
        messages.success(request, 'Your reservation has been canceled.')
        return redirect('public:my_reservations')
    
    context = {
        'title': 'Cancel Reservation',
        'reservation': reservation,
    }
    return render(request, 'public/cancel_reservation.html', context)

@login_required
def stock_alerts(request):
    """View and manage stock alerts"""
    alerts = StockAlert.objects.filter(user=request.user).order_by('-created_at')
    
    # Group alerts by status for easier display
    active_alerts = alerts.filter(status='active')
    other_alerts = alerts.exclude(status='active')
    
    context = {
        'title': 'My Stock Alerts',
        'active_alerts': active_alerts,
        'other_alerts': other_alerts,
    }
    return render(request, 'public/stock_alerts.html', context)

@login_required
def create_stock_alert(request):
    """Create a new stock alert"""
    if request.method == 'POST':
        form = StockAlertForm(request.POST, user=request.user)
        if form.is_valid():
            alert = form.save(commit=False)
            alert.user = request.user
            
            # TODO: In a real implementation, we would use a geocoding service to convert
            # the preferred_location to latitude and longitude
            # For now, we'll simulate this by hardcoding values
            alert.latitude = 40.7128  # Example: New York
            alert.longitude = -74.0060
            
            # Save the alert
            alert.save()
            
            messages.success(request, f'Your stock alert for {alert.get_item_type_display()} has been created.')
            return redirect('public:stock_alerts')
    else:
        form = StockAlertForm(user=request.user)
    
    context = {
        'title': 'Create Stock Alert',
        'form': form,
    }
    return render(request, 'public/create_stock_alert.html', context)

@login_required
def delete_stock_alert(request, alert_id):
    """Delete a stock alert"""
    alert = get_object_or_404(StockAlert, id=alert_id, user=request.user)
    
    if request.method == 'POST':
        alert.delete()
        messages.success(request, 'Stock alert deleted successfully.')
        return redirect('public:stock_alerts')
    
    context = {
        'title': 'Delete Stock Alert',
        'alert': alert,
    }
    return render(request, 'public/delete_stock_alert.html', context)


# Personal Vaccination Management Views
@login_required
def vaccination_management(request):
    """Main page for vaccination management"""
    # Get all family members for the current user
    family_members = FamilyMember.objects.filter(user=request.user)
    
    # Get vaccination records for each family member
    family_records = {}
    for member in family_members:
        records = FamilyVaccinationRecord.objects.filter(family_member=member).order_by('-date_administered')
        family_records[member] = records
    
    # Get upcoming vaccination schedules
    upcoming_schedules = VaccinationSchedule.objects.filter(
        family_member__user=request.user,
        completed=False,
        scheduled_date__gte=timezone.now().date()
    ).order_by('scheduled_date')
    
    # Get pending reminders
    pending_reminders = VaccinationReminder.objects.filter(
        user=request.user,
        status='scheduled',
        reminder_date__gte=timezone.now()
    ).order_by('reminder_date')
    
    context = {
        'title': 'Vaccination Management',
        'family_members': family_members,
        'family_records': family_records,
        'upcoming_schedules': upcoming_schedules,
        'pending_reminders': pending_reminders,
    }
    return render(request, 'public/vaccination_management.html', context)

@login_required
def vaccination_records(request, member_id=None):
    """View vaccination records for a specific family member or all family members"""
    if member_id:
        # View records for a specific family member
        family_member = get_object_or_404(FamilyMember, id=member_id, user=request.user)
        records = FamilyVaccinationRecord.objects.filter(family_member=family_member).order_by('-date_administered')
        
        context = {
            'title': f'Vaccination Records - {family_member}',
            'family_member': family_member,
            'records': records,
        }
        return render(request, 'public/vaccination_records_member.html', context)
    else:
        # View records for all family members
        family_members = FamilyMember.objects.filter(user=request.user)
        
        # Get vaccination records for each family member
        family_records = {}
        for member in family_members:
            records = FamilyVaccinationRecord.objects.filter(family_member=member).order_by('-date_administered')
            family_records[member] = records
        
        context = {
            'title': 'All Vaccination Records',
            'family_members': family_members,
            'family_records': family_records,
        }
        return render(request, 'public/vaccination_records.html', context)

@login_required
def add_vaccination_record(request, member_id=None):
    """Add a new vaccination record for a family member"""
    if member_id:
        family_member = get_object_or_404(FamilyMember, id=member_id, user=request.user)
        initial_data = {'family_member': family_member}
    else:
        initial_data = {}
    
    if request.method == 'POST':
        form = FamilyVaccinationRecordForm(request.POST, request.FILES, user=request.user, initial=initial_data)
        if form.is_valid():
            record = form.save()
            
            # Check if there's a matching schedule and mark it as completed
            family_member = record.family_member
            try:
                schedule = VaccinationSchedule.objects.get(
                    family_member=family_member,
                    vaccine_name=record.vaccine_name,
                    dose_number=record.dose_number,
                    completed=False
                )
                schedule.mark_completed(record, record.date_administered)
                messages.success(request, f'Vaccination record added and scheduled vaccination marked as completed.')
            except VaccinationSchedule.DoesNotExist:
                messages.success(request, f'Vaccination record added for {family_member}.')
            
            return redirect('public:vaccination_records', member_id=family_member.id)
    else:
        form = FamilyVaccinationRecordForm(user=request.user, initial=initial_data)
    
    context = {
        'title': 'Add Vaccination Record',
        'form': form,
        'family_member': family_member if member_id else None,
    }
    return render(request, 'public/add_vaccination_record.html', context)

@login_required
def edit_vaccination_record(request, record_id):
    """Edit an existing vaccination record"""
    record = get_object_or_404(
        FamilyVaccinationRecord,
        id=record_id,
        family_member__user=request.user
    )
    
    if request.method == 'POST':
        form = FamilyVaccinationRecordForm(request.POST, request.FILES, instance=record, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Vaccination record updated successfully.')
            return redirect('public:vaccination_records', member_id=record.family_member.id)
    else:
        form = FamilyVaccinationRecordForm(instance=record, user=request.user)
    
    context = {
        'title': 'Edit Vaccination Record',
        'form': form,
        'record': record,
    }
    return render(request, 'public/edit_vaccination_record.html', context)


@login_required
def delete_vaccination_record(request, record_id):
    """Delete a vaccination record"""
    # Ensure the record belongs to a family member of the current user
    record = get_object_or_404(FamilyVaccinationRecord, id=record_id, family_member__user=request.user)
    
    if request.method == 'POST':
        # Check if there's a certificate and delete it first
        try:
            certificate = record.certificate
            certificate.delete()
        except VaccinationCertificate.DoesNotExist:
            pass  # No certificate to delete
        
        family_member = record.family_member
        record.delete()
        messages.success(request, 'Vaccination record deleted successfully.')
        return redirect('public:vaccination_records', member_id=family_member.id)
    
    context = {
        'title': 'Delete Vaccination Record',
        'record': record,
    }
    return render(request, 'public/delete_vaccination_record.html', context)

@login_required
def vaccination_schedules(request):
    """View and manage vaccination schedules"""
    # Get all family members
    family_members = FamilyMember.objects.filter(user=request.user)
    
    # Get all schedules grouped by family member
    schedules_by_member = {}
    for member in family_members:
        schedules = VaccinationSchedule.objects.filter(family_member=member).order_by('scheduled_date')
        schedules_by_member[member] = schedules
    
    context = {
        'title': 'Vaccination Schedules',
        'schedules_by_member': schedules_by_member,
    }
    return render(request, 'public/vaccination_schedules.html', context)

@login_required
def add_vaccination_schedule(request, member_id=None):
    """Add a new vaccination schedule"""
    if member_id:
        family_member = get_object_or_404(FamilyMember, id=member_id, user=request.user)
        initial_data = {'family_member': family_member}
    else:
        initial_data = {}
    
    if request.method == 'POST':
        form = VaccinationScheduleForm(request.POST, user=request.user, initial=initial_data)
        if form.is_valid():
            schedule = form.save()
            
            # Ask if the user wants to create a reminder
            if 'create_reminder' in request.POST and request.POST.get('create_reminder') == 'on':
                # Create a reminder 2 days before the scheduled date
                reminder_date = timezone.make_aware(
                    timezone.datetime.combine(schedule.scheduled_date - timezone.timedelta(days=2), 
                                            timezone.datetime.min.time())
                ) + timezone.timedelta(hours=9)  # 9 AM
                
                reminder = VaccinationReminder.objects.create(
                    user=request.user,
                    family_member=schedule.family_member,
                    vaccination_schedule=schedule,
                    reminder_date=reminder_date,
                    notification_method='email'  # Default to email
                )
                
                messages.success(request, f'Vaccination schedule created with a reminder.')
            else:
                messages.success(request, f'Vaccination schedule created.')
            
            return redirect('public:vaccination_schedules')
    else:
        form = VaccinationScheduleForm(user=request.user, initial=initial_data)
    
    context = {
        'title': 'Add Vaccination Schedule',
        'form': form,
        'family_member': family_member if member_id else None,
    }
    return render(request, 'public/add_vaccination_schedule.html', context)

@login_required
def edit_vaccination_schedule(request, schedule_id):
    """Edit an existing vaccination schedule"""
    schedule = get_object_or_404(
        VaccinationSchedule,
        id=schedule_id,
        family_member__user=request.user
    )
    
    if request.method == 'POST':
        form = VaccinationScheduleForm(request.POST, instance=schedule, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Vaccination schedule updated successfully.')
            return redirect('public:vaccination_schedules')
    else:
        form = VaccinationScheduleForm(instance=schedule, user=request.user)
    
    context = {
        'title': 'Edit Vaccination Schedule',
        'form': form,
        'schedule': schedule,
    }
    return render(request, 'public/edit_vaccination_schedule.html', context)

@login_required
def delete_vaccination_schedule(request, schedule_id):
    """Delete a vaccination schedule"""
    schedule = get_object_or_404(
        VaccinationSchedule,
        id=schedule_id,
        family_member__user=request.user
    )
    
    if request.method == 'POST':
        # Delete associated reminders
        VaccinationReminder.objects.filter(vaccination_schedule=schedule).delete()
        
        schedule.delete()
        messages.success(request, f'Vaccination schedule deleted successfully.')
        return redirect('public:vaccination_schedules')
    
    context = {
        'title': 'Delete Vaccination Schedule',
        'schedule': schedule,
    }
    return render(request, 'public/delete_vaccination_schedule.html', context)

@login_required
def mark_schedule_completed(request, schedule_id):
    """Mark a vaccination schedule as completed"""
    schedule = get_object_or_404(
        VaccinationSchedule,
        id=schedule_id,
        family_member__user=request.user
    )
    
    if request.method == 'POST':
        # Check if there's an associated record
        if 'record_id' in request.POST and request.POST.get('record_id'):
            record_id = request.POST.get('record_id')
            try:
                record = FamilyVaccinationRecord.objects.get(id=record_id, family_member=schedule.family_member)
                schedule.mark_completed(record, record.date_administered)
            except FamilyVaccinationRecord.DoesNotExist:
                # If no record found, just mark as completed with today's date
                schedule.mark_completed(completed_date=timezone.now().date())
        else:
            # Mark as completed with today's date
            schedule.mark_completed(completed_date=timezone.now().date())
        
        messages.success(request, f'Vaccination schedule marked as completed.')
        return redirect('public:vaccination_schedules')
    
    # Get available vaccination records for this family member and vaccine
    available_records = FamilyVaccinationRecord.objects.filter(
        family_member=schedule.family_member,
        vaccine_name=schedule.vaccine_name,
        dose_number=schedule.dose_number
    )
    
    context = {
        'title': 'Mark Schedule Completed',
        'schedule': schedule,
        'available_records': available_records,
    }
    return render(request, 'public/mark_schedule_completed.html', context)

@login_required
def vaccination_reminders(request):
    """View and manage vaccination reminders"""
    reminders = VaccinationReminder.objects.filter(user=request.user).order_by('reminder_date')
    
    # Group by status
    scheduled_reminders = reminders.filter(status='scheduled')
    sent_reminders = reminders.filter(status='sent')
    cancelled_reminders = reminders.filter(status='cancelled')
    
    context = {
        'title': 'Vaccination Reminders',
        'scheduled_reminders': scheduled_reminders,
        'sent_reminders': sent_reminders,
        'cancelled_reminders': cancelled_reminders,
    }
    return render(request, 'public/vaccination_reminders.html', context)

@login_required
def add_vaccination_reminder(request, schedule_id=None):
    """Add a new vaccination reminder"""
    if schedule_id:
        # If adding a reminder for a specific schedule
        schedule = get_object_or_404(
            VaccinationSchedule,
            id=schedule_id,
            family_member__user=request.user
        )
        initial_data = {
            'family_member': schedule.family_member,
            'vaccination_schedule': schedule,
        }
    else:
        initial_data = {}
        schedule = None
    
    if request.method == 'POST':
        form = VaccinationReminderForm(request.POST, user=request.user, initial=initial_data)
        if form.is_valid():
            reminder = form.save(commit=False)
            reminder.user = request.user
            reminder.save()
            
            messages.success(request, f'Vaccination reminder created successfully.')
            return redirect('public:vaccination_reminders')
    else:
        form = VaccinationReminderForm(user=request.user, initial=initial_data)
    
    context = {
        'title': 'Add Vaccination Reminder',
        'form': form,
        'schedule': schedule,
    }
    return render(request, 'public/add_vaccination_reminder.html', context)

@login_required
def edit_vaccination_reminder(request, reminder_id):
    """Edit an existing vaccination reminder"""
    reminder = get_object_or_404(
        VaccinationReminder,
        id=reminder_id,
        user=request.user
    )
    
    if request.method == 'POST':
        form = VaccinationReminderForm(request.POST, instance=reminder, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Vaccination reminder updated successfully.')
            return redirect('public:vaccination_reminders')
    else:
        form = VaccinationReminderForm(instance=reminder, user=request.user)
    
    context = {
        'title': 'Edit Vaccination Reminder',
        'form': form,
        'reminder': reminder,
    }
    return render(request, 'public/edit_vaccination_reminder.html', context)

@login_required
def delete_vaccination_reminder(request, reminder_id):
    """Delete a vaccination reminder"""
    reminder = get_object_or_404(
        VaccinationReminder,
        id=reminder_id,
        user=request.user
    )
    
    if request.method == 'POST':
        reminder.delete()
        messages.success(request, f'Vaccination reminder deleted successfully.')
        return redirect('public:vaccination_reminders')
    
    context = {
        'title': 'Delete Vaccination Reminder',
        'reminder': reminder,
    }
    return render(request, 'public/delete_vaccination_reminder.html', context)

@login_required
def cancel_vaccination_reminder(request, reminder_id):
    """Cancel a scheduled vaccination reminder"""
    reminder = get_object_or_404(
        VaccinationReminder,
        id=reminder_id,
        user=request.user,
        status='scheduled'
    )
    
    if request.method == 'POST':
        reminder.cancel_reminder()
        messages.success(request, f'Vaccination reminder cancelled successfully.')
        return redirect('public:vaccination_reminders')
    
    context = {
        'title': 'Cancel Vaccination Reminder',
        'reminder': reminder,
    }
    return render(request, 'public/cancel_vaccination_reminder.html', context)

@login_required
def vaccination_certificates(request):
    """View all vaccination certificates"""
    # Get certificates for family members
    certificates = VaccinationCertificate.objects.filter(
        vaccination_record__family_member__user=request.user
    ).select_related('vaccination_record', 'vaccination_record__family_member').order_by('-issue_date')
    
    # Group by status
    active_certificates = certificates.filter(status='active')
    expired_certificates = certificates.filter(status='expired')
    revoked_certificates = certificates.filter(status='revoked')
    
    context = {
        'title': 'Vaccination Certificates',
        'active_certificates': active_certificates,
        'expired_certificates': expired_certificates,
        'revoked_certificates': revoked_certificates,
    }
    return render(request, 'public/vaccination_certificates.html', context)

@login_required
def certificate_detail(request, certificate_number):
    """View details of a specific vaccination certificate"""
    certificate = get_object_or_404(
        VaccinationCertificate,
        certificate_number=certificate_number,
        vaccination_record__family_member__user=request.user
    )
    
    context = {
        'title': f'Certificate {certificate.certificate_number}',
        'certificate': certificate,
    }
    return render(request, 'public/certificate_detail.html', context)

@login_required
def generate_certificate(request):
    """Generate a new vaccination certificate"""
    if request.method == 'POST':
        form = GenerateVaccinationCertificateForm(request.POST, user=request.user)
        if form.is_valid():
            record = form.cleaned_data['vaccination_record']
            
            # Check if certificate already exists
            try:
                certificate = VaccinationCertificate.objects.get(vaccination_record=record)
                messages.warning(request, f'A certificate already exists for this vaccination record.')
                return redirect('public:certificate_detail', certificate_number=certificate.certificate_number)
            except VaccinationCertificate.DoesNotExist:
                # Generate a new certificate
                certificate = record.generate_certificate()
                if certificate:
                    messages.success(request, f'Vaccination certificate generated successfully.')
                    return redirect('public:certificate_detail', certificate_number=certificate.certificate_number)
                else:
                    messages.error(request, f'Unable to generate certificate. The vaccination record must be verified first.')
                    return redirect('public:vaccination_records', member_id=record.family_member.id)
    else:
        form = GenerateVaccinationCertificateForm(user=request.user)
    
    context = {
        'title': 'Generate Vaccination Certificate',
        'form': form,
    }
    return render(request, 'public/generate_certificate.html', context)

def verify_certificate(request):
    """Verify a vaccination certificate"""
    verification_result = None
    certificate = None
    
    if request.method == 'POST':
        form = VaccinationCertificateVerificationForm(request.POST)
        if form.is_valid():
            certificate_number = form.cleaned_data['certificate_number']
            name = form.cleaned_data['name']
            verification_method = form.cleaned_data['verification_method']
            
            # Try to find the certificate
            try:
                certificate = VaccinationCertificate.objects.get(certificate_number=certificate_number)
                
                # Verify the certificate
                verification_data = {
                    'certificate_number': certificate_number,
                    'name': name,
                }
                
                is_valid, reason = certificate.verify_certificate(verification_data)
                
                # Record the verification attempt
                result = 'valid' if is_valid else 'invalid'
                if not is_valid and certificate.status == 'expired':
                    result = 'expired'
                elif not is_valid and certificate.status == 'revoked':
                    result = 'revoked'
                
                verification = VaccinationVerification.objects.create(
                    certificate=certificate,
                    result=result,
                    verified_by=request.user if request.user.is_authenticated else None,
                    verification_method=verification_method,
                    ip_address=request.META.get('REMOTE_ADDR'),
                    user_agent=request.META.get('HTTP_USER_AGENT'),
                )
                
                verification_result = {
                    'is_valid': is_valid,
                    'reason': reason,
                    'certificate': certificate if is_valid else None,
                    'verification': verification,
                }
                
            except VaccinationCertificate.DoesNotExist:
                verification_result = {
                    'is_valid': False,
                    'reason': 'Certificate not found',
                    'certificate': None,
                    'verification': None,
                }
    else:
        form = VaccinationCertificateVerificationForm()
    
    context = {
        'title': 'Verify Vaccination Certificate',
        'form': form,
        'verification_result': verification_result,
        'certificate': certificate,
    }
    return render(request, 'public/verify_certificate.html', context)


@login_required
def upload_vaccination_record(request):
    """Upload and process vaccination records"""
    from .forms import VaccinationRecordUploadForm
    from .fhir_parser import FHIRParser, FHIRParsingError
    import os
    import uuid
    import datetime
    
    if request.method == 'POST':
        form = VaccinationRecordUploadForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            family_member = form.cleaned_data['family_member']
            record_type = form.cleaned_data['record_type']
            record_file = form.cleaned_data['record_file']
            
            # Generate a unique filename
            ext = os.path.splitext(record_file.name)[1]
            unique_filename = f"{family_member.id}_{uuid.uuid4().hex}{ext}"
            
            # Save the file to a vaccination records directory
            file_path = os.path.join('media', 'vaccination_records', unique_filename)
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            with open(file_path, 'wb+') as destination:
                for chunk in record_file.chunks():
                    destination.write(chunk)
            
            # Process the file based on the record type
            if record_type == 'fhir':
                try:
                    # Read the file content
                    with open(file_path, 'r', encoding='utf-8') as f:
                        file_content = f.read()
                    
                    # Parse the FHIR record
                    parser = FHIRParser(file_content)
                    records = parser.parse()
                    
                    # Create vaccination records from the parsed data
                    created_records = []
                    for record_data in records:
                        if not isinstance(record_data, dict):
                            continue
                        
                        # Extract data from parsed record
                        vaccine_name = record_data.get('vaccine_name', 'Unknown Vaccine')
                        vaccine_type = record_data.get('vaccine_type', 'Unknown')
                        date_administered = record_data.get('date_administered')
                        if isinstance(date_administered, datetime.datetime):
                            date_administered = date_administered.date()
                        elif isinstance(date_administered, str):
                            try:
                                date_administered = datetime.datetime.strptime(date_administered, '%Y-%m-%d').date()
                            except ValueError:
                                date_administered = datetime.date.today()  # Fallback
                        else:
                            date_administered = datetime.date.today()  # Fallback
                            
                        dose_number = record_data.get('dose_number', 1)
                        administered_by = record_data.get('administered_by', 'Unknown')
                        healthcare_provider = record_data.get('healthcare_provider', 'Unknown')
                        batch_number = record_data.get('lot_number', '')
                        
                        # Create the vaccination record
                        vax_record = FamilyVaccinationRecord.objects.create(
                            family_member=family_member,
                            vaccine_name=vaccine_name,
                            vaccine_type=vaccine_type,
                            date_administered=date_administered,
                            dose_number=dose_number,
                            administered_by=administered_by,
                            healthcare_provider=healthcare_provider,
                            batch_number=batch_number,
                            document=file_path,
                            notes=f"Extracted from FHIR record. Source: {record_data.get('source_type', 'unknown')}"
                        )
                        created_records.append(vax_record)
                    
                    if created_records:
                        messages.success(
                            request, 
                            f'Successfully extracted {len(created_records)} vaccination records from the FHIR document.'
                        )
                        return redirect('public:vaccination_records')
                    else:
                        messages.warning(
                            request, 
                            'No vaccination records were found in the FHIR document. Please check the file and try again.'
                        )
                
                except FHIRParsingError as e:
                    messages.error(request, f'Error parsing FHIR document: {str(e)}')
                except Exception as e:
                    messages.error(request, f'An unexpected error occurred: {str(e)}')
            
            else:  # Other record types (vaccination card, covid certificate, medical record)
                # Create a single record with the uploaded document for manual verification
                FamilyVaccinationRecord.objects.create(
                    family_member=family_member,
                    vaccine_name=f"Pending verification ({record_type})",
                    vaccine_type="Pending verification",
                    date_administered=datetime.date.today(),  # Will be updated during verification
                    dose_number=1,  # Will be updated during verification
                    document=file_path,
                    notes=f"Uploaded {record_type} document pending verification."
                )
                
                messages.success(
                    request, 
                    'Your vaccination document has been uploaded and is awaiting verification. '
                    'You will be notified once it has been processed.'
                )
                return redirect('public:vaccination_records')
    else:
        form = VaccinationRecordUploadForm(user=request.user)
    
    context = {
        'title': 'Upload Vaccination Record',
        'form': form,
    }
    return render(request, 'public/upload_vaccination_record.html', context)
